# 🌐 Breeze-ASR-25 本機 REST API 串接手冊

Breeze ASR 在本機啟動時，會於背景開啟輕量化的 FastAPI 伺服器（預設 Port: `8765`），網址為：
`http://127.0.0.1:8765`

這讓您可以將 Breeze-ASR-25 輕鬆整合至 Raycast、Alfred、Apple 捷徑（Shortcuts）、終端機腳本或任何第三方應用程式中。

---

## 📡 1. API 端點列表

| 端點 | 方法 | 說明 |
|---|---|---|
| `/transcribe` | `POST` | 上傳音訊檔案（WAV / MP3 / M4A 等）並進行本機 GPU 轉寫 |
| `/health` | `GET` | 檢查模型載入狀態、運算硬體（MPS）與錄音狀態 |
| `/record/toggle` | `POST` | 透過 API 觸發/結束背景錄音 |

---

## 🛠️ 2. 端點規格與範例

### 2.1 `/transcribe`（音訊檔案轉寫）

- **Request Type**: `multipart/form-data`
- **Parameters**:
  - `file`: 音訊檔案（二進位檔案）
  - `mode`: （選填，預設 `"clean"`）可選 `"clean"`（繁中修飾）、`"raw"`（原文逐字稿）

#### cURL 範例：
```bash
curl -X POST "http://127.0.0.1:8765/transcribe" \
  -F "file=@/path/to/recording.wav" \
  -F "mode=clean"
```

#### JSON 回應範例：
```json
{
  "text": "今天想要討論關於產品架構的設計方向。",
  "mode": "clean",
  "model": "MediaTek-Research/Breeze-ASR-25",
  "elapsed_seconds": 0.385
}
```

---

### 2.2 `/health`（服務健康狀態）

#### cURL 範例：
```bash
curl -s "http://127.0.0.1:8765/health"
```

#### JSON 回應範例：
```json
{
  "status": "ok",
  "model": "MediaTek-Research/Breeze-ASR-25",
  "device": "mps",
  "is_loaded": true,
  "is_recording": false
}
```

---

### 2.3 `/record/toggle`（觸發錄音切換）

#### cURL 範例：
```bash
curl -X POST "http://127.0.0.1:8765/record/toggle"
```

#### JSON 回應範例：
```json
{
  "is_recording": true
}
```

---

## 💡 3. 第三方工具串接範例

### 3.1 Python 腳本串接

```python
import requests

url = "http://127.0.0.1:8765/transcribe"
files = {"file": open("meeting_audio.wav", "rb")}
data = {"mode": "clean"}

response = requests.post(url, files=files, data=data)
result = response.json()

print("轉寫文字:", result["text"])
print("推論耗時:", result["elapsed_seconds"], "秒")
```

---

### 3.2 Raycast Script Command 範例

將以下腳本儲存為 `breeze-transcribe.sh` 並放入 Raycast Script Commands 目錄：

```bash
#!/bin/bash

# Required parameters:
# @raycast.schemaVersion 1
# @raycast.title 語音轉寫 (Breeze ASR)
# @raycast.mode silent

# Optional parameters:
# @raycast.icon 🎙️
# @raycast.argument1 { "type": "text", "placeholder": "音訊路徑", "optional": true }

# 觸發錄音切換
curl -s -X POST "http://127.0.0.1:8765/record/toggle"
```

---

### 3.3 macOS 捷徑（Apple Shortcuts）串接

1. 打開 macOS「捷徑」App，新增一個捷徑。
2. 加入「**取得 URL 內容**」動作：
   - URL: `http://127.0.0.1:8765/transcribe`
   - 方法: `POST`
   - 要求內文: `表單`
   - 欄位加入: `file`（選擇音訊輸入）、`mode`（`clean`）
3. 將回傳的 `text` 欄位加入「**複製到剪貼簿**」或「**朗讀文字**」。
