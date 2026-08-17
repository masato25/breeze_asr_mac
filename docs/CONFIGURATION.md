# ⚙️ Breeze-ASR-25 設定指南與參數說明

Breeze ASR 的所有偏好設定統一儲存於使用者的設定目錄：
`~/.config/breeze_asr/config.json`

此檔案會在程式首次啟動時自動生成，您可以直接由右上角選單列調整，也可以手動修改此 JSON 檔以進行進階調優。

---

## 📄 1. 設定檔範例 (`config.json`)

```json
{
  "model_id": "MediaTek-Research/Breeze-ASR-25",
  "device": "mps",
  "torch_dtype": "float16",
  "output_mode": "clean",
  "output_action": "paste_at_cursor",
  "automatically_paste": true,
  "play_sound_cues": true,
  "hotkey_paste": "<alt>+<shift>+space",
  "hotkey_copy": "<alt>+<shift>+c",
  "hotkey_mode": "toggle",
  "vad_mode": "smart_stop",
  "vad_silence_timeout": 1.2,
  "vad_energy_threshold": 0.012,
  "vad_min_speech_duration": 0.4,
  "selected_device_name": "AT2020USB-X",
  "sample_rate": 16000,
  "api_port": 8765,
  "enable_api_server": true
}
```

---

## 📋 2. 參數詳細說明

### 2.1 語音辨識與硬體設定

| 參數鍵名 | 預設值 | 可選值 | 說明 |
|---|---|---|---|
| `model_id` | `"MediaTek-Research/Breeze-ASR-25"` | HuggingFace Repo ID | 使用的 ASR 模型 |
| `device` | `"mps"` | `"mps"`, `"cpu"` | 運算硬體裝置。Apple Silicon 建議保持 `"mps"` |
| `torch_dtype` | `"float16"` | `"float16"`, `"float32"` | 浮點運算精度。`float16` 速度最快且節省顯存 |

---

### 2.2 輸出行為與文字模式

| 參數鍵名 | 預設值 | 可選值 | 說明 |
|---|---|---|---|
| `output_action` | `"paste_at_cursor"` | `"paste_at_cursor"`, `"copy_only"` | 轉寫後主要行為：自動在游標處貼上 或 僅複製到剪貼簿 |
| `output_mode` | `"clean"` | `"clean"`, `"raw"` | 文字整理模式：<br>• `clean`：繁中修飾、標點補齊、移除贅字<br>• `raw`：原始逐字稿 |
| `play_sound_cues` | `true` | `true`, `false` | 開始錄音（Tink）與完成轉寫（Hero）之系統提示音效 |

---

### 2.3 全域快捷鍵設定

| 參數鍵名 | 預設值 | 說明 |
|---|---|---|
| `hotkey_paste` | `"<alt>+<shift>+space"` | 觸發「游標直接輸入」的快捷鍵組合 |
| `hotkey_copy` | `"<alt>+<shift>+c"` | 觸發「純複製剪貼簿」的快捷鍵組合 |
| `hotkey_mode` | `"toggle"` | 按鍵模式：<br>• `"toggle"`：按一下開始、再按一下（或說完停頓）結束<br>• `"push_to_talk"`：按住說話、放開即轉寫 |

> **支援的按鍵名稱**：`<alt>` / `<option>`、`<shift>`、`<cmd>` / `<command>`、`<ctrl>` / `<control>`、`<space>`、字母鍵（如 `a`, `b`, `c`...）。

---

### 2.4 智慧語音感應 (VAD) 參數調優

| 參數鍵名 | 預設值 | 建議範圍 | 說明 |
|---|---|---|---|
| `vad_mode` | `"smart_stop"` | `"smart_stop"`, `"hands_free"`, `"manual"` | 感應模式：<br>• `smart_stop`：按鍵開始，講完停頓自動轉寫貼上<br>• `hands_free`：全時感應，開口即錄<br>• `manual`：純手動按鍵切換 |
| `vad_silence_timeout` | `1.2` | `0.8 ~ 2.0` | 講完話後判定停頓結束的秒數。<br>• 語速快者可設 `0.8 ~ 1.0`<br>• 常有思考停頓者可設 `1.5 ~ 1.8` |
| `vad_energy_threshold` | `0.012` | `0.008 ~ 0.030` | 說話音量判定門檻（RMS）。<br>• 麥克風音量較小可調低至 `0.008`<br>• 環境嘈雜可調高至 `0.020` |
| `vad_min_speech_duration` | `0.4` | `0.2 ~ 0.8` | 最小有效語音長度（秒），避免因輕微敲鍵盤或清喉嚨誤觸發。 |

---

### 2.5 麥克風與本機 API

| 參數鍵名 | 預設值 | 說明 |
|---|---|---|
| `selected_device_name` | `null` | 指定的麥克風名稱（例如 `"AT2020USB-X"`）。設為 `null` 代表使用 macOS 系統預設。 |
| `api_port` | `8765` | 本機 REST API 監聽 Port |
| `enable_api_server` | `true` | 是否在背景啟動本機 HTTP API |
