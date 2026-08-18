# 🎙️ Breeze-ASR-25 macOS 語音轉文字助手 (Pure Local & Autostart)

<div align="center">
  <img src="assets/menu_screenshot.png" alt="Breeze ASR Menu Bar Interface" width="400" />
</div>

專為 **macOS（Apple Silicon M1 / M2 / M3 / M4 系列晶片）** 打造的高效本機語音轉文字工具。

搭載聯發創新基地（MediaTek Research）開源的 [MediaTek-Research/Breeze-ASR-25](https://huggingface.co/MediaTek-Research/Breeze-ASR-25) 模型，特別針對**台灣華語口音**、**台灣在地用語**與**中英夾雜（Code-switching）**情境進行深度最佳化。

所有推論運算 **100% 在本機 GPU (Metal MPS) 執行，完全零雲端傳輸、零資安疑慮**。

---

## 🌟 核心特色

- 🚀 **開機自動常駐 (macOS LaunchAgent)**：系統登入時自動在背景啟動並顯示於右上角選單列（Menu Bar），異常中斷自動重啟。
- 🎯 **智慧語音感應偵測 (Voice Activity Detection, VAD)**：
  - **💡 智慧停頓偵測（預設推薦）**：按一下快捷鍵開始說話，**講完自然停頓 1 秒後自動結束、轉寫並輸入**，完全不需按第二次按鍵！
  - **🎙️ 全自動免按鍵模式 (Hands-Free)**：常時監聽麥克風，開口即錄、講完即貼。
  - **✋ 手動切換模式**：按一下開始、再按一下結束。
- ⚡ **雙快捷鍵與游標直接輸入**：
  - **`⌥ + ⇧ + Space`** ➜ 語音輸入並**直接打字在當前游標停止處**（支援 ChatGPT, Notion, VS Code, LINE, Slack 等任意視窗）。
  - **`⌥ + ⇧ + C`** ➜ 語音輸入並**僅複製到剪貼簿**（不影響現有游標）。
- 🎤 **多麥克風動態切換**：選單列即時切換 USB 麥克風（如 AT2020USB-X）、MacBook 內建麥克風、AirPods 或 iPhone 連線麥克風。
- 🔴 **手動錄音浮動按鈕**：螢幕上紅色圓點按鈕，滑鼠點一下或按住即可開始錄音，可任意拖曳位置，選單列可隨時顯示/隱藏。
- 📝 **兩種文字輸出模式**：
  - **✨ 整理模式 (Clean)**：去除贅詞、正規化空白、補齊繁體中文標點。
  - **📄 原文模式 (Raw)**：保留原始口述逐字稿。
- 🍏 **Apple Silicon GPU 原生加速**：採用 PyTorch Metal Performance Shaders (MPS) 與 Float16 精度，~5 秒語音推論僅需 **0.3 ~ 0.6 秒**。
- 🌐 **本機 REST API (Port 8765)**：提供標準 HTTP API，方便與 Raycast、Alfred、Shortcuts 串接。

---

## 🚀 快速上手

### 1. 一鍵安裝與註冊開機啟動

```bash
cd ~/Dev/experiment/breeze_asr_mac
./setup.sh
```

> 安裝腳本會自動完成：
> - 建立 Python 3.11 虛擬環境 (`.venv`)
> - 安裝 PyTorch MPS、Transformers、SoundDevice、Rumps、PyObjC 等依賴
> - 預先下載並快取 `MediaTek-Research/Breeze-ASR-25` 模型權重
> - 註冊並載入 macOS LaunchAgent（開機自動常駐）

### 2. 啟動與管理服務

```bash
# 啟動背景服務並啟用開機常駐
./breeze.sh start

# 查看服務狀態
./breeze.sh status

# 查看即時轉寫日誌
./breeze.sh logs
```

---

## ⌨️ 常用快捷鍵操作

| 快捷鍵 | 動作 | 行為說明 |
|---|---|---|
| **`⌥ + ⇧ + Space`**<br>(Option+Shift+Space) | ⚡ **游標直接輸入** | 說完話停頓 1 秒，自動轉寫並**直接在目前游標處貼上**文字 |
| **`⌥ + ⇧ + C`**<br>(Option+Shift+C) | 📋 **純複製剪貼簿** | 說完話停頓 1 秒，**僅複製到剪貼簿**並跳出通知，不主動貼上 |

---

## 🔴 手動錄音浮動按鈕

螢幕上會顯示一個小型半透明浮動按鈕（紅色圓點 + 目前模式文字），可用滑鼠**任意拖曳位置**，方便在不離開視窗的情況下直接啟動錄音。

### 按鈕外觀與狀態

| 狀態 | 顯示 |
|---|---|
| 閒置（未錄音） | 紅色圓點 + 目前模式文字（智慧錄音 / 全自動感應 / 手動錄音） |
| 錄音中 | 圓點變深色 + 顯示「聆聽中...」/「全自動感應中」/「錄音中...」 |
| 辨識中 | 顯示「辨識中...」 |
| 全自動模式偵測到說話 | 顯示「說話中...」 |

### 各模式下的點擊行為

| VAD 模式 | 按下按鈕 | 鬆開按鈕 |
|---|---|---|
| **💡 智慧停頓偵測**（預設） | 開始錄音，說完自然停頓後自動結束並轉寫 | 無作用（保持智慧停頓判定） |
| **🎙️ 全自動免按鍵** | 開始監聽 | 無作用（保持常時監聽） |
| **✋ 手動切換模式** | 開始錄音 | **立即結束錄音並轉寫**（按住錄音、放開結束） |

> 提示：手動模式下按住按鈕即錄、放開即轉，行為類似對講機（Push-to-Talk）。

### 顯示與隱藏

- 選單列勾選 **🔴 顯示手動錄音浮動按鈕** 即可開關（預設開啟）。
- 亦可直接修改設定檔 `~/.config/breeze_asr/config.json`：

```json
{
  "show_floating_button": true
}
```

---

## 🛠️ 管理工具指令 (`./breeze.sh`)

```bash
./breeze.sh start                   # 啟動背景常駐服務
./breeze.sh stop                    # 停止背景服務
./breeze.sh restart                 # 重啟服務
./breeze.sh status                  # 查看服務狀態與 PID
./breeze.sh logs                    # 追蹤即時日誌 (Ctrl+C 離開)
./breeze.sh test                    # 終端機即時語音感應測試 (開口說話即測)
./breeze.sh test -c                 # 持續對話測試模式 (不中斷)
./breeze.sh devices                 # 列出系統所有可用麥克風
./breeze.sh autostart enable/disable# 啟用/停用開機自動啟動
./breeze.sh run                     # 終端機前景除錯模式
```

---

## 🔒 macOS 隱私權限設定

為了確保功能正常運作，macOS 需要授權以下兩項權限：

1. **麥克風權限 (Microphone)**：
   - 首次錄音時系統會跳出授權提示，點選「允許」。
   - 如需手動設定：**「系統設定」➜「隱私權與安全性」➜「麥克風」**，確認終端機（Terminal / Cursor / VS Code）或 Python 已勾選。
2. **輔助使用權限 (Accessibility)**：
   - 全域快捷鍵監聽與模擬 `⌘ + V` 自動貼上所需（若無此權限，文字將無法自動貼上）。
   - 前往：**「系統設定」➜「隱私權與安全性」➜「輔助使用」**，將您使用的終端機（如 Terminal、iTerm2）加入允許清單。
   - **⚠️ 重要提示**：若是透過開機自動常駐或是背景啟動，系統可能會要求您授權給特定路徑下的 **Python** 執行檔（通常顯示為 `python3.11` 或是帶有終端機圖示的 `python`）。請放心允許，如果清單中沒有出現，您也可以點擊下方 `+` 號，按 `Cmd + Shift + G` 手動加入本專案虛擬環境下的路徑：`/Users/您的使用者名稱/Dev/experiment/breeze_asr_mac/.venv/bin/python`。

---

## 📚 進階技術文件

- 🏗️ [系統架構與設計文件 (Architecture)](docs/ARCHITECTURE.md)
- ⚙️ [完整設定檔與自訂指南 (Configuration)](docs/CONFIGURATION.md)
- 🌐 [本機 REST API 串接指南 (API Reference)](docs/API_REFERENCE.md)
- 🔧 [常見問題排解與除錯 (Troubleshooting)](docs/TROUBLESHOOTING.md)

---

## 📁 專案檔案結構

```text
breeze_asr_mac/
├── README.md               # 專案總覽與使用手冊
├── breeze.sh               # 統一服務管理腳本 (啟動、停止、狀態、日誌等)
├── setup.sh                # 一鍵安裝與環境建立腳本
├── pyproject.toml          # Python 專案套件依賴宣告
├── src/breeze_asr/
│   ├── app.py              # 主程式與生命週期協調器
│   ├── autostart.py        # macOS LaunchAgent 開機自動常駐管理
│   ├── config.py           # 設定檔讀寫模組 (~/.config/breeze_asr/config.json)
│   ├── engine.py           # 100% 本機 Breeze-ASR-25 Metal GPU (MPS) 推論核心
│   ├── recorder.py         # 麥克風音訊錄製與多裝置切換
│   ├── vad.py              # 智慧語音感應偵測器 (Voice Activity Detection)
│   ├── hotkey.py           # 全域雙快捷鍵監聽管理器
│   ├── floating_button.py  # 螢幕手動錄音浮動按鈕 (PyObjC 非阻擋面板)
│   ├── injector.py         # 剪貼簿注入與游標處鍵盤事件模擬
│   ├── menu_bar.py         # macOS Menu Bar 選單列介面
│   ├── server.py           # FastAPI 本機 HTTP API 伺服器 (Port 8765)
│   └── cli.py              # 終端機即時語音轉寫與除錯工具
└── docs/                   # 詳細技術與設定文件
    ├── ARCHITECTURE.md     # 核心系統架構說明
    ├── CONFIGURATION.md    # 設定參數與調優指南
    ├── API_REFERENCE.md    # REST API 規格與第三方串接
    └── TROUBLESHOOTING.md  # 疑難排解指南
```
