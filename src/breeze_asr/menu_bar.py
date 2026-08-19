import logging

import rumps

from .autostart import LaunchAgentManager
from .config import load_config, update_config_key
from .injector import TextInjector
from .recorder import AudioRecorder

logger = logging.getLogger("breeze_asr.menubar")


class BreezeMenuBarApp(rumps.App):
    """macOS Status Bar / Menu Bar Application for Breeze-ASR-25 with Action & Mic selection."""

    def __init__(self, controller):
        super().__init__("Breeze ASR", title="🎙️ Breeze", quit_button=None)
        self.controller = controller
        self.config = load_config()

        # Build Menu Items
        self.item_record = rumps.MenuItem("🎙️ 開始錄音 (⌥⇧Space)", callback=self.on_record_clicked)
        self.item_last_text = rumps.MenuItem("📋 複製最新逐字稿", callback=self.on_copy_last_clicked)
        self.item_last_text.set_callback(None)  # Disabled until text exists

        # Output Action Submenu (Cursor Input vs Clipboard Only)
        self.menu_action = rumps.MenuItem("📤 轉寫輸出行為")
        self.item_action_paste = rumps.MenuItem(
            "⚡ 直接輸入在游標位置 (Auto-Paste at Cursor)  [⌥⇧Space]",
            callback=lambda _: self.set_output_action("paste_at_cursor"),
        )
        self.item_action_copy = rumps.MenuItem(
            "📋 僅複製到剪貼簿 (Copy Only)  [⌥⇧C]",
            callback=lambda _: self.set_output_action("copy_only"),
        )
        self.menu_action.update([self.item_action_paste, self.item_action_copy])

        # Microphone Devices Submenu
        self.menu_devices = rumps.MenuItem("🎤 麥克風輸入裝置")
        self._populate_device_menu()

        # VAD Mode Submenu
        self.menu_vad = rumps.MenuItem("🎯 語音感應偵測 (VAD)")
        self.item_vad_smart = rumps.MenuItem(
            "💡 智慧停頓偵測 (按鍵開始，講完自動轉寫)", callback=lambda _: self.set_vad_mode("smart_stop")
        )
        self.item_vad_handsfree = rumps.MenuItem(
            "🎙️ 全自動免按鍵 (開口直接感應，說完自動打字)", callback=lambda _: self.set_vad_mode("hands_free")
        )
        self.item_vad_manual = rumps.MenuItem(
            "✋ 手動切換模式 (按一下開始，再按一下結束)", callback=lambda _: self.set_vad_mode("manual")
        )
        self.menu_vad.update([self.item_vad_smart, self.item_vad_handsfree, self.item_vad_manual])

        # Silence Timeout Submenu
        self.menu_silence = rumps.MenuItem("⏱️ 停頓判定時間")
        self.item_silence_08 = rumps.MenuItem("0.8 秒 (俐落快打)", callback=lambda _: self.set_silence_timeout(0.8))
        self.item_silence_12 = rumps.MenuItem("1.2 秒 (標準自然推薦)", callback=lambda _: self.set_silence_timeout(1.2))
        self.item_silence_18 = rumps.MenuItem(
            "1.8 秒 (允許沉思長停頓)", callback=lambda _: self.set_silence_timeout(1.8)
        )
        self.menu_silence.update([self.item_silence_08, self.item_silence_12, self.item_silence_18])

        # Text Formatting Mode Submenu
        self.menu_mode = rumps.MenuItem("📝 文字整理模式")
        self.item_mode_clean = rumps.MenuItem("✨ 整理模式 (繁中修飾與標點)", callback=lambda _: self.set_mode("clean"))
        self.item_mode_raw = rumps.MenuItem("📄 原文模式 (口述逐字稿)", callback=lambda _: self.set_mode("raw"))
        self.menu_mode.update([self.item_mode_clean, self.item_mode_raw])

        # Sound cues item
        self.item_sound = rumps.MenuItem(
            "🔊 錄音提示音效",
            callback=self.on_toggle_sound,
        )

        # Floating button toggle
        self.item_floating_button = rumps.MenuItem(
            "🔴 顯示手動錄音浮動按鈕",
            callback=self.on_toggle_floating_button,
        )

        # Autostart item
        self.item_autostart = rumps.MenuItem(
            "🚀 開機時自動啟動",
            callback=self.on_toggle_autostart,
        )

        # Status info
        self.item_status = rumps.MenuItem("ℹ️ 模型：Breeze-ASR-25 (載入中…)")
        self.item_status.set_callback(None)

        # Quit
        self.item_quit = rumps.MenuItem("❌ 結束 Breeze ASR", callback=self.on_quit_clicked)

        # Assemble main menu
        self.menu = [
            self.item_record,
            self.item_last_text,
            None,  # Separator
            self.menu_action,
            self.menu_devices,
            self.menu_vad,
            self.menu_silence,
            self.menu_mode,
            None,  # Separator
            self.item_sound,
            self.item_floating_button,
            self.item_autostart,
            None,  # Separator
            self.item_status,
            None,  # Separator
            self.item_quit,
        ]

        self.refresh_menu_states()

    def _populate_device_menu(self):
        devices = AudioRecorder.get_input_devices()
        cfg = load_config()
        current_dev = cfg.get("selected_device_name")

        items = []
        item_def = rumps.MenuItem("🌐 系統預設麥克風 (System Default)", callback=lambda _: self.select_device(None))
        item_def.state = current_dev is None or current_dev == ""
        items.append(item_def)
        items.append(None)

        for dev in devices:
            dev_name = dev["name"]
            item = rumps.MenuItem(
                f"🎙️ {dev_name}",
                callback=lambda _, name=dev_name: self.select_device(name),
            )
            item.state = current_dev == dev_name
            items.append(item)

        items.append(None)
        item_refresh = rumps.MenuItem("🔄 重新整理裝置清單", callback=lambda _: self.rebuild_device_menu())
        items.append(item_refresh)

        self.menu_devices.update(items)

    def rebuild_device_menu(self):
        if getattr(self.menu_devices, "_menu", None) is not None:
            try:
                self.menu_devices.clear()
            except Exception:
                pass
        self._populate_device_menu()

    def select_device(self, dev_name: str | None):
        logger.info(f"User selected microphone device: {dev_name}")
        update_config_key("selected_device_name", dev_name)
        if self.controller:
            self.controller.select_audio_device(dev_name)
        self.rebuild_device_menu()

        display_name = dev_name if dev_name else "系統預設"
        rumps.notification("Breeze ASR", "麥克風切換", f"已切換輸入裝置至：{display_name}")

    def refresh_menu_states(self):
        cfg = load_config()

        # Output action
        action = cfg.get("output_action", "paste_at_cursor")
        self.item_action_paste.state = action == "paste_at_cursor"
        self.item_action_copy.state = action == "copy_only"

        # Text format mode
        mode = cfg.get("output_mode", "clean")
        self.item_mode_clean.state = mode == "clean"
        self.item_mode_raw.state = mode == "raw"

        # VAD mode
        vad_mode = cfg.get("vad_mode", "smart_stop")
        self.item_vad_smart.state = vad_mode == "smart_stop"
        self.item_vad_handsfree.state = vad_mode == "hands_free"
        self.item_vad_manual.state = vad_mode == "manual"

        # Silence timeout
        timeout = float(cfg.get("vad_silence_timeout", 1.2))
        self.item_silence_08.state = abs(timeout - 0.8) < 0.1
        self.item_silence_12.state = abs(timeout - 1.2) < 0.1
        self.item_silence_18.state = abs(timeout - 1.8) < 0.1

        self.item_sound.state = cfg.get("play_sound_cues", True)
        self.item_floating_button.state = cfg.get("show_floating_button", True)
        self.item_autostart.state = LaunchAgentManager.is_installed()

        if self.controller and self.controller.engine and self.controller.engine.is_loaded:
            dev = self.controller.engine.device.upper()
            self.item_status.title = f"ℹ️ 模型：Breeze-ASR-25 (就緒 @ {dev})"
        else:
            self.item_status.title = "ℹ️ 模型：Breeze-ASR-25 (載入中…)"

    def update_recording_state(self, is_recording: bool):
        cfg = load_config()
        if is_recording:
            if cfg.get("vad_mode") == "smart_stop":
                self.title = "👂 聆聽中…"
                self.item_record.title = "⏹️ 結束錄音"
            else:
                self.title = "🔴 錄音中…"
                self.item_record.title = "⏹️ 結束錄音並轉寫"
        else:
            if cfg.get("vad_mode") == "hands_free":
                self.title = "🎙️ 全自動感應中…"
                self.item_record.title = "⏸️ 暫停全自動感應"
            else:
                self.title = "🎙️ Breeze"
                self.item_record.title = "🎙️ 開始錄音 (⌥⇧Space)"

    def update_transcribing_state(self):
        self.title = "⏳ 辨識中…"
        self.item_record.title = "⏳ Breeze-ASR 辨識中…"

    def set_last_text(self, text: str):
        if text:
            display_text = text[:30] + "..." if len(text) > 30 else text
            self.item_last_text.title = f"📋 複製：{display_text}"
            self.item_last_text.set_callback(self.on_copy_last_clicked)
        self.refresh_menu_states()

    def on_record_clicked(self, _):
        if self.controller:
            self.controller.toggle_recording()

    def on_copy_last_clicked(self, _):
        if self.controller and self.controller.last_transcript:
            TextInjector.copy_to_clipboard(self.controller.last_transcript)
            rumps.notification(
                title="Breeze ASR",
                subtitle="已複製到剪貼簿",
                message=self.controller.last_transcript,
            )

    def set_output_action(self, action: str):
        if self.controller:
            self.controller.set_output_action(action)
        else:
            update_config_key("output_action", action)
        self.refresh_menu_states()
        action_name = "⚡ 自動輸入在游標位置" if action == "paste_at_cursor" else "📋 僅複製到剪貼簿"
        rumps.notification("Breeze ASR", "輸出模式切換", f"已設定為：{action_name}")

    def set_vad_mode(self, vad_mode: str):
        if self.controller:
            self.controller.set_vad_mode(vad_mode)
        else:
            update_config_key("vad_mode", vad_mode)
        self.refresh_menu_states()

    def set_silence_timeout(self, timeout: float):
        update_config_key("vad_silence_timeout", timeout)
        if self.controller and hasattr(self.controller, "vad"):
            self.controller.vad.silence_timeout_s = timeout
        self.refresh_menu_states()

    def set_mode(self, mode: str):
        update_config_key("output_mode", mode)
        self.refresh_menu_states()

    def on_toggle_sound(self, _):
        cfg = load_config()
        new_val = not cfg.get("play_sound_cues", True)
        update_config_key("play_sound_cues", new_val)
        self.refresh_menu_states()

    def on_toggle_floating_button(self, _):
        cfg = load_config()
        new_val = not cfg.get("show_floating_button", True)
        update_config_key("show_floating_button", new_val)
        if self.controller and hasattr(self.controller, "floating_button") and self.controller.floating_button:
            if new_val:
                self.controller.floating_button.show()
            else:
                self.controller.floating_button.hide()
        self.refresh_menu_states()

    def on_toggle_autostart(self, _):
        is_installed = LaunchAgentManager.is_installed()
        if is_installed:
            success, msg = LaunchAgentManager.uninstall()
            rumps.notification("Breeze ASR", "開機自動啟動", "已關閉開機自動啟動")
        else:
            success, msg = LaunchAgentManager.install()
            rumps.notification("Breeze ASR", "開機自動啟動", "已啟用開機自動啟動！下次開機將自動常駐。")
        self.refresh_menu_states()

    def on_quit_clicked(self, _):
        if self.controller:
            self.controller.shutdown()
        rumps.quit_application()
