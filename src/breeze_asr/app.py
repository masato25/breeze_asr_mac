import argparse
import logging
import sys
import threading

import numpy as np
import uvicorn

from . import server
from .autostart import LaunchAgentManager
from .config import load_config, update_config_key
from .engine import BreezeASREngine
from .hotkey import GlobalHotkeyManager
from .injector import TextInjector
from .menu_bar import BreezeMenuBarApp
from .recorder import AudioRecorder
from .vad import VoiceActivityDetector

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("breeze_asr.main")


class BreezeAppController:
    """Central controller coordinating STT engine, audio recorder, VAD, dual hotkeys, cursor injection, and UI."""

    def __init__(self):
        self.config = load_config()
        self.engine = BreezeASREngine(
            model_id=self.config.get("model_id", "MediaTek-Research/Breeze-ASR-25"),
            device=self.config.get("device", "mps"),
            torch_dtype=self.config.get("torch_dtype", "float16"),
        )

        self.last_transcript = ""
        self.current_action = self.config.get("output_action", "paste_at_cursor")
        self.menubar_app: BreezeMenuBarApp | None = None
        self._is_processing = False
        self._lock = threading.Lock()

        # Initialize VAD
        self.vad = VoiceActivityDetector(
            sample_rate=16000,
            energy_threshold=self.config.get("vad_energy_threshold", 0.012),
            silence_timeout_s=self.config.get("vad_silence_timeout", 1.2),
            min_speech_duration_s=self.config.get("vad_min_speech_duration", 0.4),
            on_speech_start=self._on_vad_speech_start,
            on_speech_end=self._on_vad_speech_end,
        )

        # Initialize Audio Recorder with VAD chunk callback
        self.recorder = AudioRecorder(
            sample_rate=self.config.get("sample_rate", 16000),
            device=self.config.get("selected_device_name"),
            chunk_callback=self._on_audio_chunk,
        )

        # Initialize Dual Hotkeys Manager
        hotkey_mode = self.config.get("hotkey_mode", "toggle")
        hotkeys_dict = {
            "paste": self.config.get("hotkey_paste", "<alt>+<shift>+space"),
            "copy": self.config.get("hotkey_copy", "<alt>+<shift>+c"),
        }
        self.hotkey_manager = GlobalHotkeyManager(
            hotkeys=hotkeys_dict,
            mode=hotkey_mode,
            on_action_toggle=self.on_hotkey_toggle,
            on_action_start=self.on_hotkey_start,
            on_action_stop=self.on_hotkey_stop,
        )

    def on_hotkey_toggle(self, action: str):
        self.current_action = "paste_at_cursor" if action == "paste" else "copy_only"
        logger.info(f"Hotkey triggered for action: {self.current_action}")
        self.toggle_recording()

    def on_hotkey_start(self, action: str):
        self.current_action = "paste_at_cursor" if action == "paste" else "copy_only"
        logger.info(f"Push-to-talk started for action: {self.current_action}")
        self.start_recording()

    def on_hotkey_stop(self, action: str):
        self.stop_recording_and_process()

    def _on_audio_chunk(self, chunk: np.ndarray):
        """Dispatches incoming audio chunks to the VAD processor."""
        cfg = load_config()
        vad_mode = cfg.get("vad_mode", "smart_stop")
        if vad_mode in ("smart_stop", "hands_free"):
            self.vad.process_chunk(chunk)

    def _on_vad_speech_start(self):
        logger.info("VAD: User started speaking.")
        if self.menubar_app:
            self.menubar_app.title = "🔴 說話中…"
        if hasattr(self, "floating_button") and self.floating_button:
            self.floating_button.update_speaking_state()

    def _on_vad_speech_end(self, speech_audio: np.ndarray):
        """Triggered automatically when silence timeout is detected after speech."""
        cfg = load_config()
        vad_mode = cfg.get("vad_mode", "smart_stop")
        logger.info(f"VAD: Silence detected! Auto-processing {len(speech_audio)/16000:.2f}s speech segment.")

        def _worker():
            if vad_mode == "smart_stop":
                self.recorder.stop()
            self._process_audio_async(speech_audio)

        threading.Thread(target=_worker, daemon=True).start()

    def start_background_init(self):
        """Asynchronously loads the Breeze-ASR-25 model so the app starts immediately."""
        def _load():
            try:
                self.engine.load_model()
                logger.info("Breeze-ASR-25 model is ready for inference!")
                if self.menubar_app:
                    self.menubar_app.refresh_menu_states()
            except Exception as e:
                logger.error(f"Failed to load Breeze-ASR-25: {e}", exc_info=True)

        t = threading.Thread(target=_load, daemon=True)
        t.start()

    def start_api_server(self):
        if not self.config.get("enable_api_server", True):
            return

        server.app_controller = self
        port = self.config.get("api_port", 8765)

        def _run_server():
            logger.info(f"Starting local API server on http://127.0.0.1:{port}")
            uvicorn.run(server.app, host="127.0.0.1", port=port, log_level="warning")

        t = threading.Thread(target=_run_server, daemon=True)
        t.start()

    def toggle_recording(self):
        with self._lock:
            if self._is_processing:
                return
            if self.recorder.is_recording:
                self._stop_and_process_async()
            else:
                self._start_recording_internal()

    def start_recording(self):
        with self._lock:
            if self._is_processing or self.recorder.is_recording:
                return
            self._start_recording_internal()

    def stop_recording_and_process(self):
        with self._lock:
            if not self.recorder.is_recording or self._is_processing:
                return
            self._stop_and_process_async()

    def _start_recording_internal(self):
        try:
            self.vad.reset()
            cfg = load_config()
            if cfg.get("play_sound_cues", True):
                TextInjector.play_sound("Tink")

            self.recorder.start()
            if self.menubar_app:
                vad_mode = cfg.get("vad_mode", "smart_stop")
                if vad_mode == "smart_stop":
                    self.menubar_app.title = "👂 聆聽中 (說完自動辨識)"
                    self.menubar_app.item_record.title = "⏹️ 結束錄音"
                else:
                    self.menubar_app.update_recording_state(True)
            if hasattr(self, "floating_button") and self.floating_button:
                self.floating_button.update_recording_state(True)
            logger.info(f"Microphone listening... (Action: {self.current_action})")
        except Exception as e:
            logger.error(f"Failed to start recording: {e}")

    def _stop_and_process_async(self):
        self._is_processing = True
        if self.menubar_app:
            self.menubar_app.update_recording_state(False)
            self.menubar_app.update_transcribing_state()
        if hasattr(self, "floating_button") and self.floating_button:
            self.floating_button.update_recording_state(False)
            self.floating_button.update_transcribing_state()

        def _worker():
            audio_data = self.recorder.stop()
            self._process_audio_async(audio_data)

        threading.Thread(target=_worker, daemon=True).start()

    def _process_audio_async(self, audio_data: np.ndarray | None):
        if audio_data is None or len(audio_data) < 1600:  # < 0.1s
            logger.info("Audio too short, skipping transcription.")
            self._is_processing = False
            if self.menubar_app:
                self.menubar_app.update_recording_state(False)
            if hasattr(self, "floating_button") and self.floating_button:
                self.floating_button.update_recording_state(False)
            return

        self._is_processing = True
        if self.menubar_app:
            self.menubar_app.update_transcribing_state()
        if hasattr(self, "floating_button") and self.floating_button:
            self.floating_button.update_transcribing_state()

        def _worker():
            try:
                logger.info(f"Transcribing {len(audio_data)/16000:.2f}s of audio with Breeze-ASR-25...")
                cfg = load_config()
                mode = cfg.get("output_mode", "clean")

                text = self.engine.transcribe(audio_data, sample_rate=16000, mode=mode)
                logger.info(f"Transcription result: {text}")

                if text:
                    self.last_transcript = text
                    # 1. Copy to clipboard
                    TextInjector.copy_to_clipboard(text)

                    # 2. Determine whether to paste at cursor
                    action = self.current_action or cfg.get("output_action", "paste_at_cursor")
                    if action == "paste_at_cursor":
                        TextInjector.paste_into_active_app()
                        logger.info("Auto-pasted text directly at cursor location.")
                    else:
                        logger.info("Text copied to clipboard only (no paste).")

                    if cfg.get("play_sound_cues", True):
                        TextInjector.play_sound("Hero")

                    if self.menubar_app:
                        self.menubar_app.set_last_text(text)
            except Exception as e:
                logger.error(f"Error during audio processing: {e}", exc_info=True)
                if self.menubar_app:
                    self.menubar_app.set_last_text(f"錯誤：{e}")
            finally:
                self._is_processing = False
                if self.menubar_app:
                    cfg = load_config()
                    if cfg.get("vad_mode") == "hands_free" and self.recorder.is_recording:
                        self.menubar_app.title = "🎙️ 全自動感應中…"
                    else:
                        self.menubar_app.update_recording_state(False)
                if hasattr(self, "floating_button") and self.floating_button:
                    self.floating_button.update_recording_state(self.recorder.is_recording)

        threading.Thread(target=_worker, daemon=True).start()

    def set_vad_mode(self, mode: str):
        update_config_key("vad_mode", mode)
        self.vad.reset()
        if mode == "hands_free":
            if not self.recorder.is_recording:
                self.recorder.start()
            if self.menubar_app:
                self.menubar_app.title = "🎙️ 全自動感應中…"
            if hasattr(self, "floating_button") and self.floating_button:
                self.floating_button.update_recording_state(True)
        else:
            if mode != "hands_free" and self.recorder.is_recording and not self._is_processing:
                self.recorder.stop()
            if self.menubar_app:
                self.menubar_app.update_recording_state(False)
        
        if hasattr(self, "floating_button") and self.floating_button:
            self.floating_button.refresh()

    def set_output_action(self, action: str):
        """Sets default output action: 'paste_at_cursor' or 'copy_only'."""
        self.current_action = action
        update_config_key("output_action", action)
        logger.info(f"Default output action updated to: {action}")

    def select_audio_device(self, device_name: str | None):
        """Dynamically switches the active microphone input device."""
        self.recorder.set_device(device_name)
        logger.info(f"Active microphone switched to: {device_name or 'System Default'}")

    def run(self):
        """Starts background workers and the macOS MenuBar event loop."""
        logger.info("Starting Breeze-ASR-25 macOS Assistant...")
        self.start_background_init()
        self.start_api_server()
        self.hotkey_manager.start()

        cfg = load_config()
        if cfg.get("vad_mode") == "hands_free":
            self.recorder.start()

        # Initialize the floating manual record button
        try:
            from .floating_button import FloatingButtonWindow
            self.floating_button = FloatingButtonWindow(self)
            if not cfg.get("show_floating_button", True):
                self.floating_button.hide()
            elif cfg.get("vad_mode") == "hands_free":
                self.floating_button.update_recording_state(True)
        except Exception as e:
            logger.error(f"Failed to initialize floating button: {e}")
            self.floating_button = None

        # Run MenuBar App on the main thread (required for macOS UI)
        self.menubar_app = BreezeMenuBarApp(self)
        self.menubar_app.run()

    def shutdown(self):
        logger.info("Shutting down Breeze ASR...")
        if self.hotkey_manager:
            self.hotkey_manager.stop()
        if self.recorder and self.recorder.is_recording:
            self.recorder.stop()


def main():
    parser = argparse.ArgumentParser(description="Breeze-ASR-25 macOS Voice-to-Text")
    parser.add_argument("--autostart-install", action="store_true", help="Install macOS LaunchAgent for boot startup")
    parser.add_argument("--autostart-uninstall", action="store_true", help="Uninstall macOS LaunchAgent")
    parser.add_argument("--status", action="store_true", help="Check LaunchAgent status")
    parser.add_argument("--device", default=None, help="預設使用的麥克風名稱或 ID (例如: AT2020USB-X)")
    args = parser.parse_args()

    if args.device:
        update_config_key("selected_device_name", args.device)
        print(f"已設定預設麥克風為: {args.device}")

    if args.autostart_install:
        success, msg = LaunchAgentManager.install()
        print(f"[{'SUCCESS' if success else 'FAILED'}] {msg}")
        if not success:
            sys.exit(1)
        return

    if args.autostart_uninstall:
        success, msg = LaunchAgentManager.uninstall()
        print(f"[{'SUCCESS' if success else 'FAILED'}] {msg}")
        return

    if args.status:
        installed = LaunchAgentManager.is_installed()
        running = LaunchAgentManager.is_running()
        print(f"LaunchAgent Installed: {installed}")
        print(f"LaunchAgent Running:   {running}")
        return

    controller = BreezeAppController()
    try:
        controller.run()
    except (KeyboardInterrupt, SystemExit):
        controller.shutdown()


if __name__ == "__main__":
    main()
