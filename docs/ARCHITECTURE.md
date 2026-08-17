# 🏗️ Breeze-ASR-25 macOS 系統架構與設計文件

本文檔詳細說明 Breeze-ASR-25 macOS 語音轉文字助手的系統架構、各模組設計原理、硬體加速機制與線程模型。

---

## 📐 1. 系統整體架構圖

```mermaid
graph TD
    User([使用者輸入 / 說話]) --> Mic[🎤 麥克風 (AT2020 / 內建)]
    User --> Hotkey[⌨️ 全域快捷鍵 (⌥⇧Space / ⌥⇧C)]
    
    subgraph Core App Architecture
        HM[hotkey.py<br>全域按鍵監聽器] --> AC[app.py<br>核心協調器 (Controller)]
        MB[menu_bar.py<br>macOS 選單列介面] <--> AC
        
        AC --> AR[recorder.py<br>PortAudio 錄音串流]
        Mic --> AR
        
        AR -->|即時音訊 Chunks| VAD[vad.py<br>動態語音感應偵測]
        VAD -->|說話結束 (Silence Timeout)| AC
        
        AC -->|完整音訊陣列| ENG[engine.py<br>Breeze-ASR-25 本機推論]
        
        subgraph Hardware Acceleration
            ENG --> MPS[Apple Silicon GPU (MPS)<br>Float16 精度推論]
        end
        
        ENG -->|轉寫繁體中文| AC
        
        AC --> INJ[injector.py<br>系統輸入注入]
    end
    
    INJ -->|Cmd+V 貼上 / 鍵入| ActiveApp[💻 當前焦點視窗<br>(ChatGPT / Notion / VS Code)]
    INJ -->|寫入文字| Clipboard[📋 macOS 剪貼簿]
    
    subgraph Background Lifecycle
        Launchd[macOS launchd] -->|登入自動啟動| Autostart[autostart.py<br>LaunchAgent]
        Autostart --> AC
        AC --> Server[server.py<br>FastAPI Port 8765]
    end
```

---

## 🧩 2. 核心子系統設計

### 2.1 語音辨識推論核心 (`engine.py`)
- **模型**：`MediaTek-Research/Breeze-ASR-25`（基於 Whisper-large-v2 架構，針對台灣口音與中英混用微調）。
- **硬體加速**：
  - 偵測 Apple Silicon GPU，使用 **Metal Performance Shaders (`mps`)** 進行加速。
  - 使用 **`torch.float16`** 精度，推論顯存僅佔用約 3.1 GB 統一記憶體（Unified Memory）。
  - 對於 3~6 秒的日常口述語音，在 M 系列晶片上的推論時間僅需 **0.3 ~ 0.6 秒**。
- **純本機離線載入**：
  - 啟用 `local_files_only=True`，優先自本機快取載入，不進行任何遠端連網請求。
  - 關閉 tokenizer 多線程警告與符號連結提示，保持日誌簡潔。

### 2.2 麥克風音訊採集與裝置路由 (`recorder.py`)
- **採樣規格**：16,000 Hz, 1 聲道 (Mono), 32-bit Float PCM。
- **多裝置彈性解析 (`resolve_device_index`)**：
  - 支援以「數字 ID」、「精確名稱」或「名稱關鍵字（如 `AT2020`）」指定麥克風。
  - 若指定裝置被拔除，自動回退至 macOS「系統預設麥克風」。
  - 支援在錄音進行中或待機狀態下動態切換裝置。

### 2.3 智慧語音感應偵測器 (`vad.py`)
為了擺脫固定秒數倒數的死板體驗，採用了動態能量閾值與滑動狀態機：
1. **前置緩衝滾動隊列 (Pre-roll Buffer, 0.4s)**：
   - 待機時持續保留最近 0.4 秒的音訊塊。
   - 當偵測到說話起始點時，將前置緩衝區一併納入，**確保「開頭第一個字」絕不被切掉**。
2. **動態背景噪音底噪追蹤 (Dynamic Noise Floor)**：
   - 於靜音時以慢速移動平均（Moving Average）估算環境雜音底限，自動調適靈敏度。
3. **靜音停頓判定 (Silence Timeout)**：
   - 使用者說話結束後，持續追蹤靜音時間。
   - 當靜音達到預設門檻（預設 1.2 秒），觸發 `on_speech_end` 回呼。

### 2.4 非阻塞線程模型與死鎖防護
在整合 PortAudio 與 VAD 時，傳統同步回呼常會發生死鎖：
- **問題**：音訊回呼在 PortAudio 專用 C 線程執行；若回呼直接呼叫 `stream.stop()`，PortAudio 會因等待回呼結束而產生致命死鎖（Deadlock）。
- **架構解法**：`vad.py` 觸發 `on_speech_end` 時，`app.py` 立即將 `recorder.stop()` 與模型推論派發至獨立背景線程（`threading.Thread`），讓音訊回呼在 1 毫秒內返回，確保完全無阻塞。

### 2.5 游標注入與鍵盤事件模擬 (`injector.py`)
- **剪貼簿寫入**：使用 PyObjC 的 `NSPasteboard.generalPasteboard()` 直接寫入 UTF-8 內容。
- **自動貼上**：使用 Quartz API 產生 `kCGEventFlagMaskCommand` 加上 `kVK_ANSI_V` 鍵盤事件，模擬真實按鍵將文字貼至目前游標位置。
- **直接打字支援**：提供 `CGEventKeyboardSetUnicodeString` 接口，可直接發送 Unicode 虛擬按鍵。

### 2.6 開機常駐生命週期 (`autostart.py`)
- **macOS Launchd 整合**：
  - 建立 `~/Library/LaunchAgents/ai.nenwa.breeze-asr.plist`。
  - 設定 `ProcessType = Interactive`，確保應用程式享有與使用者桌面互動（GUI、選單列、音訊裝置與輔助使用）的權限。
  - 設定 `KeepAlive = { Crashed: true, SuccessfulExit: false }`，若程式異常崩潰會自動由 launchd 重新喚醒。

---

## 📊 3. 模組互動流程序列

```mermaid
sequenceDiagram
    autonumber
    actor User as 使用者
    participant Hotkey as hotkey.py
    participant App as app.py
    participant Rec as recorder.py
    participant VAD as vad.py
    participant Engine as engine.py (MPS)
    participant Injector as injector.py
    participant ActiveApp as 焦點 App (游標)

    User->>Hotkey: 按下 ⌥⇧Space
    Hotkey->>App: 觸發 on_hotkey_toggle("paste")
    App->>Rec: start() (開始收音)
    App->>Injector: 播放 Tink 提示音
    
    loop 音訊傳輸
        Rec->>VAD: process_chunk(pcm_chunk)
        VAD->>VAD: 評估 RMS 音量
    end

    User->>Rec: 開口說話...
    VAD->>App: on_speech_start() -> 變更選單狀態
    
    User->>Rec: 講完話，靜音 1.2 秒
    VAD->>App: on_speech_end(audio_frames)
    
    par 異步處理
        App->>Rec: stop() (非阻塞停止音訊流)
        App->>Engine: transcribe(audio_frames, mode='clean')
        Engine->>Engine: Apple Silicon GPU 推論 (~0.4s)
        Engine-->>App: 回傳繁中文字
    end

    App->>Injector: copy_to_clipboard(text)
    App->>Injector: paste_into_active_app() (Cmd+V)
    Injector->>ActiveApp: 模擬 Cmd+V 注入文字至游標
    App->>Injector: 播放 Hero 提示音
```
