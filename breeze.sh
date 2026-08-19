#!/usr/bin/env bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON="$SCRIPT_DIR/.venv/bin/python"
LABEL="ai.nenwa.breeze-asr"
PLIST="$HOME/Library/LaunchAgents/${LABEL}.plist"
LOG_FILE="$HOME/Library/Logs/breeze-asr.log"
ERR_FILE="$HOME/Library/Logs/breeze-asr.err.log"

export PYTHONPATH="$SCRIPT_DIR/src"

if [ ! -f "$PYTHON" ]; then
    echo "❌ 虛擬環境未就緒，請先執行 ./setup.sh 進行安裝。"
    exit 1
fi

case "$1" in
    start)
        echo "🚀 啟動 Breeze ASR 背景服務..."
        # Parse extra options like --device
        shift
        while [[ "$#" -gt 0 ]]; do
            case "$1" in
                --device)
                    "$PYTHON" -c "from breeze_asr.config import update_config_key; update_config_key('selected_device_name', '$2')"
                    echo "🎤 已設定麥克風為: $2"
                    shift ;;
            esac
            shift
        done
        # 確保並更新 LaunchAgent 設定檔與啟動常駐服務
        if ! "$PYTHON" -m breeze_asr.app --autostart-install; then
            echo "❌ Breeze ASR 啟動設定失敗！"
            exit 1
        fi
        
        echo "⏳ 正在檢查服務狀態..."
        # Wait up to 5 seconds for the process to appear
        for i in {1..5}; do
            PID=$(pgrep -f "breeze_asr.app" | head -n 1 || true)
            if [ -n "$PID" ]; then
                break
            fi
            sleep 1
        done

        if [ -n "$PID" ]; then
            echo "✅ Breeze ASR 已成功啟動！(PID: $PID) 請檢查右上角 Menu Bar 圖示。"
        else
            echo "❌ Breeze ASR 啟動失敗！服務可能發生崩潰，請執行 './breeze.sh logs' 查看錯誤原因。"
            exit 1
        fi
        ;;

    stop)
        echo "🛑 停止 Breeze ASR 服務..."
        launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || launchctl unload "$PLIST" 2>/dev/null || true
        pkill -f "breeze_asr.app" 2>/dev/null || true
        echo "✅ Breeze ASR 已停止。"
        ;;

    restart)
        echo "🔄 重啟 Breeze ASR 服務..."
        "$0" stop
        sleep 1
        "$0" start
        ;;

    status)
        echo "📊 Breeze ASR 服務狀態："
        echo "----------------------------------------"
        if [ -f "$PLIST" ]; then
            echo "• LaunchAgent 設定檔: 已安裝 ($PLIST)"
        else
            echo "• LaunchAgent 設定檔: 未安裝"
        fi

        PID=$(pgrep -f "breeze_asr.app" | head -n 1 || true)
        if [ -n "$PID" ]; then
            echo "• 執行狀態: 🟢 運行中 (PID: $PID)"
        else
            echo "• 執行狀態: ⚪ 已停止"
        fi
        echo "----------------------------------------"
        ;;

    logs)
        echo "📜 查看 Breeze ASR 即時日誌 (Ctrl+C 離開)："
        touch "$LOG_FILE" "$ERR_FILE"
        tail -n 50 -f "$LOG_FILE" "$ERR_FILE"
        ;;

    run)
        echo "🖥️ 在前景執行 Breeze ASR (除錯模式)..."
        exec "$PYTHON" -m breeze_asr.app
        ;;

    test)
        echo "🧪 啟動 Breeze-ASR-25 即時語音感應測試 (開口直接說話，說完自動辨識)..."
        exec "$PYTHON" -m breeze_asr.cli record --mode clean "${@:2}"
        ;;

    devices)
        exec "$PYTHON" -m breeze_asr.cli devices
        ;;

    autostart)
        if [ "$2" == "enable" ] || [ "$2" == "on" ]; then
            "$PYTHON" -m breeze_asr.app --autostart-install
        elif [ "$2" == "disable" ] || [ "$2" == "off" ]; then
            "$PYTHON" -m breeze_asr.app --autostart-uninstall
        else
            echo "用法: ./breeze.sh autostart [enable|disable]"
        fi
        ;;

    *)
        echo "🎙️ Breeze-ASR-25 macOS 語音轉文字管理工具"
        echo ""
        echo "用法: $0 {start|stop|restart|status|logs|run|test|devices|autostart}"
        echo ""
        echo "指令說明:"
        echo "  start       啟動背景服務並在開機時常駐"
        echo "  stop        停止背景服務"
        echo "  restart     重新啟動服務"
        echo "  status      查看當前運行狀態"
        echo "  logs        追蹤即時運行日誌"
        echo "  run         在終端機前景執行 (方便除錯)"
        echo "  test        測試錄音 5 秒並轉寫"
        echo "  devices     列出所有麥克風輸入裝置"
        echo "  autostart   啟用或停用開機自動啟動 (enable/disable)"
        exit 1
        ;;
esac
