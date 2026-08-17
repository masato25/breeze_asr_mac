import logging
import os
import plistlib
import subprocess
import sys
from pathlib import Path

logger = logging.getLogger("breeze_asr.autostart")

LAUNCH_AGENT_LABEL = "ai.nenwa.breeze-asr"
LAUNCH_AGENTS_DIR = Path.home() / "Library" / "LaunchAgents"
PLIST_PATH = LAUNCH_AGENTS_DIR / f"{LAUNCH_AGENT_LABEL}.plist"
LOG_DIR = Path.home() / "Library" / "Logs"
OUT_LOG_PATH = LOG_DIR / "breeze-asr.log"
ERR_LOG_PATH = LOG_DIR / "breeze-asr.err.log"


class LaunchAgentManager:
    """Manages macOS LaunchAgent for automatic boot/login startup."""

    @staticmethod
    def get_python_path() -> str:
        """Find the virtualenv python or current python interpreter."""
        project_root = Path(__file__).parent.parent.parent.resolve()
        venv_python = project_root / ".venv" / "bin" / "python"
        if venv_python.exists():
            return str(venv_python)
        return sys.executable

    @classmethod
    def generate_plist_dict(cls) -> dict:
        python_path = cls.get_python_path()
        project_root = str(Path(__file__).parent.parent.parent.resolve())
        src_dir = str(Path(__file__).parent.parent.resolve())

        return {
            "Label": LAUNCH_AGENT_LABEL,
            "ProgramArguments": [
                python_path,
                "-m",
                "breeze_asr.app",
            ],
            "WorkingDirectory": project_root,
            "RunAtLoad": True,
            "KeepAlive": {
                "SuccessfulExit": False,
                "Crashed": True,
            },
            "ProcessType": "Interactive",
            "StandardOutPath": str(OUT_LOG_PATH),
            "StandardErrorPath": str(ERR_LOG_PATH),
            "EnvironmentVariables": {
                "PYTHONPATH": src_dir,
                "PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin",
                "LANG": "en_US.UTF-8",
                "LC_ALL": "en_US.UTF-8",
            },
        }

    @classmethod
    def install(cls) -> tuple[bool, str]:
        """Installs LaunchAgent plist and loads it via launchctl."""
        try:
            LAUNCH_AGENTS_DIR.mkdir(parents=True, exist_ok=True)
            LOG_DIR.mkdir(parents=True, exist_ok=True)

            plist_dict = cls.generate_plist_dict()
            with open(PLIST_PATH, "wb") as f:
                plistlib.dump(plist_dict, f)

            # Unload old if exists
            cls.unload()

            # Load into launchd
            res = cls.load()
            if res[0]:
                return True, f"已成功設定開機自動啟動 (LaunchAgent: {PLIST_PATH})"
            else:
                return False, f"寫入設定檔成功，但載入失敗：{res[1]}"
        except Exception as e:
            logger.error(f"Install LaunchAgent failed: {e}")
            return False, str(e)

    @classmethod
    def uninstall(cls) -> tuple[bool, str]:
        """Unloads and removes the LaunchAgent."""
        try:
            cls.unload()
            if PLIST_PATH.exists():
                PLIST_PATH.unlink()
            return True, "已成功移除開機自動啟動設定"
        except Exception as e:
            logger.error(f"Uninstall LaunchAgent failed: {e}")
            return False, str(e)

    @classmethod
    def load(cls) -> tuple[bool, str]:
        """Load service with launchctl."""
        if not PLIST_PATH.exists():
            return False, "Plist file does not exist"

        uid = os.getuid()
        # Try modern bootstrap first
        cmd = ["launchctl", "bootstrap", f"gui/{uid}", str(PLIST_PATH)]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode == 0:
            return True, "Loaded successfully"

        # Fallback to load
        fallback_cmd = ["launchctl", "load", "-w", str(PLIST_PATH)]
        res_fb = subprocess.run(fallback_cmd, capture_output=True, text=True)
        if res_fb.returncode == 0:
            return True, "Loaded successfully (legacy)"
        return False, res.stderr or res_fb.stderr

    @classmethod
    def unload(cls) -> tuple[bool, str]:
        """Unload service with launchctl."""
        uid = os.getuid()
        cmd = ["launchctl", "bootout", f"gui/{uid}/{LAUNCH_AGENT_LABEL}"]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode == 0:
            return True, "Unloaded successfully"

        fallback_cmd = ["launchctl", "unload", str(PLIST_PATH)]
        res_fb = subprocess.run(fallback_cmd, capture_output=True, text=True)
        return True, "Unload finished"

    @classmethod
    def is_installed(cls) -> bool:
        return PLIST_PATH.exists()

    @classmethod
    def is_running(cls) -> bool:
        try:
            res = subprocess.run(["launchctl", "list"], capture_output=True, text=True)
            return LAUNCH_AGENT_LABEL in res.stdout
        except Exception:
            return False

    @classmethod
    def restart(cls) -> tuple[bool, str]:
        cls.unload()
        return cls.load()
