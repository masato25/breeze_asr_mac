import json
from pathlib import Path

CONFIG_DIR = Path.home() / ".config" / "breeze_asr"
CONFIG_FILE = CONFIG_DIR / "config.json"

DEFAULT_CONFIG = {
    "model_id": "MediaTek-Research/Breeze-ASR-25",
    "device": "mps",  # mps or cpu
    "torch_dtype": "float16",  # float16 or float32
    "output_mode": "clean",  # raw, clean
    "output_action": "paste_at_cursor",  # paste_at_cursor (游標位置自動輸入) or copy_only (純複製到剪貼簿)
    "automatically_paste": True,
    "play_sound_cues": True,
    "hotkey_paste": "<alt>+<shift>+space",  # 游標處直接輸入快捷鍵
    "hotkey_copy": "<alt>+<shift>+c",  # 純複製到剪貼簿快捷鍵
    "hotkey_mode": "toggle",  # toggle or push_to_talk
    "vad_mode": "smart_stop",  # smart_stop (按鍵開始 + 自動靜音結束), hands_free (全自動感應), manual (手動切換)
    "vad_silence_timeout": 1.2,  # 靜音停頓秒數判定結束
    "vad_energy_threshold": 0.012,  # 說話音量判定門檻
    "vad_min_speech_duration": 0.4,  # 最小有效說話長度
    "selected_device_name": None,  # None = default mic
    "sample_rate": 16000,
    "api_port": 8765,
    "enable_api_server": True,
    "show_floating_button": True,
}


def load_config() -> dict:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    if not CONFIG_FILE.exists():
        save_config(DEFAULT_CONFIG)
        return DEFAULT_CONFIG.copy()
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            config = DEFAULT_CONFIG.copy()
            config.update(data)
            return config
    except Exception:
        return DEFAULT_CONFIG.copy()


def save_config(config: dict) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)


def update_config_key(key: str, value: any) -> dict:
    config = load_config()
    config[key] = value
    save_config(config)
    return config
