import argparse
import sys
import time
from pathlib import Path

import numpy as np

from .autostart import LaunchAgentManager
from .engine import BreezeASREngine
from .injector import TextInjector
from .recorder import AudioRecorder
from .vad import VoiceActivityDetector


def cmd_devices(args):
    devices = AudioRecorder.get_input_devices()
    print("\n🎤 可用的音訊輸入裝置 (Available Input Devices):")
    print("-" * 60)
    for dev in devices:
        print(f"[{dev['index']}] {dev['name']} (Channels: {dev['channels']}, Rate: {dev['default_samplerate']}Hz)")
    print("-" * 60)


def cmd_file(args):
    file_path = Path(args.path)
    if not file_path.exists():
        print(f"❌ 檔案不存在: {file_path}")
        sys.exit(1)

    print("⚙️ 載入本機 Breeze-ASR-25 模型 (Apple Silicon GPU)...")
    engine = BreezeASREngine()
    engine.load_model()

    print(f"📝 正在轉寫檔案: {file_path} (模式: {args.mode})...")
    t0 = time.time()
    text = engine.transcribe(str(file_path), mode=args.mode)
    elapsed = time.time() - t0

    print("\n" + "=" * 50)
    print("📝 轉寫結果 (Transcription Result):")
    print("=" * 50)
    print(text)
    print("=" * 50)
    print(f"⏱️ 耗時: {elapsed:.2f} 秒\n")

    if args.copy:
        TextInjector.copy_to_clipboard(text)
        print("📋 已複製到剪貼簿")


def cmd_record(args):
    print("============================================================")
    print("  🎙️ Breeze-ASR-25 即時語音感應轉寫 (Pure Local GPU)")
    print("============================================================")

    # Check microphone permissions
    perm = TextInjector.check_microphone_permission()
    if perm != 3:
        print("\n⚠️ 【macOS 麥克風權限警告】")
        print("------------------------------------------------------------")
        print("偵測到當前終端機尚未取得 macOS 麥克風權限 (狀態: 未授權/已拒絕)。")
        print("macOS 系統會強制將所有麥克風輸入轉為「全零靜音」，導致收不到音。")
        print("\n💡 解決方式：")
        print("  1. 前往「系統設定」->「隱私權與安全性」->「麥克風」")
        print("  2. 將您目前使用的終端機（如 Terminal / iTerm / Cursor / VS Code）勾選【允許】。")
        print("------------------------------------------------------------\n")
        try:
            TextInjector.open_microphone_settings()
            print("已為您自動開啟 macOS「麥克風隱私權設定」面板，請勾選後重新執行。\n")
        except Exception:
            pass

    print("⚙️ 正在本機載入 Breeze-ASR-25 模型至 Apple Silicon GPU...")
    engine = BreezeASREngine()
    engine.load_model()
    print("✅ 模型就緒！")

    state = {
        "status": "listening",
        "last_rms": 0.0,
        "transcribed_count": 0,
        "running": True,
    }

    def render_meter(level: float, speaking: bool):
        bars = int(level * 20)
        meter_bar = "█" * bars + "░" * (20 - bars)
        if speaking:
            status_text = f"\033[91m🔴 偵測到說話中...\033[0m [{meter_bar}]"
        else:
            status_text = f"\033[92m🎙️ 正在聆聽麥克風...\033[0m [{meter_bar}] (請直接說話)"
        sys.stdout.write(f"\r{status_text}   ")
        sys.stdout.flush()

    def on_level(level: float):
        state["last_rms"] = level
        render_meter(level, vad.is_speaking)

    def on_speech_start():
        state["status"] = "speaking"
        TextInjector.play_sound("Tink")

    def on_speech_end(audio_data: np.ndarray):
        sys.stdout.write("\r\033[93m⏳ 停頓偵測！正在由本機 GPU 轉寫中...\033[0m                    \n")
        sys.stdout.flush()

        t0 = time.time()
        text = engine.transcribe(audio_data, sample_rate=16000, mode=args.mode)
        elapsed = time.time() - t0

        if text:
            state["transcribed_count"] += 1
            print("\n" + "=" * 50)
            print(f"📝 辨識結果 #{state['transcribed_count']}:")
            print("=" * 50)
            print(f"\033[1;37m{text}\033[0m")
            print("=" * 50)
            print(f"⏱️ 本機 GPU 推論耗時: {elapsed:.2f} 秒 (音訊長度: {len(audio_data) / 16000:.2f}s)\n")

            if args.copy or args.paste:
                TextInjector.copy_to_clipboard(text)
                print("📋 已複製到剪貼簿")
            if args.paste:
                TextInjector.paste_into_active_app()
                print("⚡ 已自動貼上至當前視窗游標")

            TextInjector.play_sound("Hero")

        if not args.continuous:
            state["running"] = False

    vad = VoiceActivityDetector(
        sample_rate=16000,
        energy_threshold=args.threshold,
        silence_timeout_s=args.silence,
        min_speech_duration_s=0.3,
        on_speech_start=on_speech_start,
        on_speech_end=on_speech_end,
    )

    recorder = AudioRecorder(
        sample_rate=16000,
        device=args.device,
        level_callback=on_level,
        chunk_callback=lambda chunk: vad.process_chunk(chunk),
    )

    print("\n💡 提示：")
    print("  • 直接開口說話，系統會即時感應。")
    print(f"  • 講完話自然停頓 {args.silence} 秒，系統會自動辨識並輸出！")
    print("  • 按 Ctrl+C 隨時結束。\n")

    recorder.start()

    try:
        while state["running"]:
            time.sleep(0.1)
    except KeyboardInterrupt:
        print("\n\n⏹️ 結束錄音監聽。")
    finally:
        recorder.stop()


def main():
    parser = argparse.ArgumentParser(description="Breeze-ASR-25 macOS CLI Tool")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # Subcommand: devices
    subparsers.add_parser("devices", help="列出所有可用的麥克風輸入裝置")

    # Subcommand: file
    p_file = subparsers.add_parser("file", help="轉寫本機音訊檔案")
    p_file.add_argument("path", help="音訊檔案路徑 (.wav, .mp3, .m4a, etc.)")
    p_file.add_argument("--mode", default="clean", choices=["raw", "clean", "prompt"], help="輸出模式")
    p_file.add_argument("--copy", action="store_true", default=True, help="自動複製到剪貼簿")

    # Subcommand: record
    p_rec = subparsers.add_parser("record", help="即時語音感應轉寫 (VAD)")
    p_rec.add_argument("--silence", type=float, default=1.1, help="講完停頓判定秒數 (預設 1.1 秒)")
    p_rec.add_argument("--threshold", type=float, default=0.012, help="音量感應門檻 (預設 0.012)")
    p_rec.add_argument("--mode", default="clean", choices=["raw", "clean", "prompt"], help="輸出模式")
    p_rec.add_argument("--copy", action="store_true", default=True, help="自動複製到剪貼簿")
    p_rec.add_argument("--paste", action="store_true", help="自動貼上至當前游標")
    p_rec.add_argument("-c", "--continuous", action="store_true", help="持續即時監聽模式 (講完一句轉寫一句，不中斷)")
    p_rec.add_argument("--device", default=None, help="指定麥克風裝置 ID 或名稱 (例如: AT2020USB-X)")

    # Subcommand: autostart
    p_auto = subparsers.add_parser("autostart", help="管理開機自動啟動 LaunchAgent")
    p_auto.add_argument("action", choices=["install", "uninstall", "status", "restart"], help="動作")

    args = parser.parse_args()

    if args.command == "devices":
        cmd_devices(args)
    elif args.command == "file":
        cmd_file(args)
    elif args.command == "record":
        cmd_record(args)
    elif args.command == "autostart":
        if args.action == "install":
            ok, msg = LaunchAgentManager.install()
            print(f"[{'SUCCESS' if ok else 'FAILED'}] {msg}")
        elif args.action == "uninstall":
            ok, msg = LaunchAgentManager.uninstall()
            print(f"[{'SUCCESS' if ok else 'FAILED'}] {msg}")
        elif args.action == "status":
            print(f"Installed: {LaunchAgentManager.is_installed()}")
            print(f"Running:   {LaunchAgentManager.is_running()}")
        elif args.action == "restart":
            ok, msg = LaunchAgentManager.restart()
            print(f"[{'SUCCESS' if ok else 'FAILED'}] {msg}")


if __name__ == "__main__":
    main()
