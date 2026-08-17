#!/usr/bin/env bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "============================================================"
echo "  🎙️ MediaTek Breeze-ASR-25 macOS 語音轉文字安裝程式"
echo "============================================================"
echo ""

# 1. 檢查 uv / Python
if command -v uv >/dev/null 2>&1; then
    UV_CMD="uv"
elif [ -f "/opt/homebrew/bin/uv" ]; then
    UV_CMD="/opt/homebrew/bin/uv"
else
    echo "⚠️ 尚未安裝 uv，嘗試使用 Homebrew 安裝 uv..."
    brew install uv
    UV_CMD="uv"
fi

echo "📦 [1/4] 建立獨立 Python 虛擬環境..."
if [ ! -d ".venv" ]; then
    $UV_CMD venv --python 3.11 .venv || $UV_CMD venv .venv
fi

PYTHON="$SCRIPT_DIR/.venv/bin/python"

echo "📥 [2/4] 安裝必要相依套件 (PyTorch MPS, Transformers, MLX, SoundDevice, Rumps, PyObjC)..."
$UV_CMD pip install --python "$PYTHON" \
    sounddevice soundfile numpy torch torchaudio \
    transformers accelerate mlx-whisper mlx \
    pynput pyobjc-framework-Quartz pyobjc-framework-Cocoa pyobjc-framework-AVFoundation \
    rumps fastapi uvicorn python-multipart huggingface_hub

echo "🤖 [3/4] 預先下載 MediaTek-Research/Breeze-ASR-25 模型快取..."
"$PYTHON" -c "
import torch
from transformers import AutoProcessor, AutoModelForSpeechSeq2Seq
model_id = 'MediaTek-Research/Breeze-ASR-25'
print(f'正在快取 {model_id} 模型權重與處理器...')
AutoProcessor.from_pretrained(model_id)
AutoModelForSpeechSeq2Seq.from_pretrained(model_id, dtype=torch.float16, low_cpu_mem_usage=True, use_safetensors=True)
print('✅ 模型已成功下載並快取完成！')
"

echo "🚀 [4/4] 安裝 macOS 開機自動啟動 (LaunchAgent)..."
"$PYTHON" -m pip install -e .
PYTHONPATH="$SCRIPT_DIR/src" "$PYTHON" -m breeze_asr.app --autostart-install

echo ""
echo "============================================================"
echo "  🎉 安裝完成！Breeze-ASR-25 語音輸入已就緒"
echo "============================================================"
echo ""
echo "💡 使用方式："
echo "  1. 系統 Menu Bar（右上角選單列）會出現 🎙️ Breeze 圖示。"
echo "  2. 在任何地方按下快捷鍵「⌥ + ⇧ + Space」（Option + Shift + Space）："
echo "     • 按一下開始錄音（提示音 Tink，選單列顯示 🔴 錄音中）"
echo "     • 再按一下結束錄音（提示音 Hero，選單列顯示 ⏳ 辨識中）"
echo "  3. 辨識完成後，文字會自動複製到剪貼簿，並自動貼到您目前游標所在的 App（如 ChatGPT, Notion, VS Code, LINE 等）！"
echo ""
echo "⚠️ 重要 macOS 權限提醒："
echo "  • 麥克風權限：第一次錄音時系統會提示允許取用麥克風。"
echo "  • 輔助使用權限 (Accessibility)：自動貼上 (Cmd+V) 與全域快捷鍵需要輔助使用權限。"
echo "    請至「系統設定」->「隱私權與安全性」->「輔助使用」允許 Python / Terminal 或背景程式。"
echo ""
echo "🛠️ 管理指令："
echo "  • 查看狀態:  ./breeze.sh status"
echo "  • 查看日誌:  ./breeze.sh logs"
echo "  • 停止服務:  ./breeze.sh stop"
echo "  • 啟動服務:  ./breeze.sh start"
echo "  • 測試錄音:  ./breeze.sh test"
echo "============================================================"
