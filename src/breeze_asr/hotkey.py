import logging
from collections.abc import Callable

from pynput import keyboard

logger = logging.getLogger("breeze_asr.hotkey")


class GlobalHotkeyManager:
    """Manages global hotkeys supporting multiple action triggers (e.g., paste at cursor vs copy only)."""

    def __init__(
        self,
        hotkeys: dict[str, str] | None = None,  # action -> hotkey_str
        on_action_toggle: Callable[[str], None] | None = None,
        on_action_start: Callable[[str], None] | None = None,
        on_action_stop: Callable[[str], None] | None = None,
        mode: str = "toggle",
    ):
        self.hotkeys = hotkeys or {
            "paste": "<alt>+<shift>+space",
            "copy": "<alt>+<shift>+c",
        }
        self.mode = mode
        self.on_action_toggle = on_action_toggle
        self.on_action_start = on_action_start
        self.on_action_stop = on_action_stop

        self._listener = None
        self._is_running = False
        self._current_keys = set()
        self._parsed_hotkeys: dict[str, set] = {}
        self._active_action: str | None = None
        self._reload_hotkeys()

    def _reload_hotkeys(self):
        self._parsed_hotkeys = {}
        for action, hotkey_str in self.hotkeys.items():
            self._parsed_hotkeys[action] = self._parse_hotkey(hotkey_str)

    def _parse_hotkey(self, hotkey_str: str) -> set:
        """Parse hotkey string like '<alt>+<shift>+space' into key set."""
        parts = [p.strip().lower() for p in hotkey_str.split("+")]
        target = set()
        for p in parts:
            if p in ("<alt>", "<option>", "alt", "option"):
                target.add(keyboard.Key.alt)
            elif p in ("<shift>", "shift"):
                target.add(keyboard.Key.shift)
            elif p in ("<cmd>", "<command>", "cmd", "command"):
                target.add(keyboard.Key.cmd)
            elif p in ("<ctrl>", "<control>", "ctrl", "control"):
                target.add(keyboard.Key.ctrl)
            elif p in ("<space>", "space"):
                target.add(keyboard.Key.space)
            elif len(p) == 1:
                target.add(keyboard.KeyCode.from_char(p))
            elif hasattr(keyboard.Key, p.strip("<>")):
                target.add(getattr(keyboard.Key, p.strip("<>")))
        return target

    def _normalize_key(self, key):
        if isinstance(key, keyboard.Key):
            if key in (keyboard.Key.alt_l, keyboard.Key.alt_r):
                return keyboard.Key.alt
            if key in (keyboard.Key.shift_l, keyboard.Key.shift_r):
                return keyboard.Key.shift
            if key in (keyboard.Key.cmd_l, keyboard.Key.cmd_r):
                return keyboard.Key.cmd
            if key in (keyboard.Key.ctrl_l, keyboard.Key.ctrl_r):
                return keyboard.Key.ctrl
        return key

    def _on_press(self, key) -> None:
        normalized = self._normalize_key(key)
        self._current_keys.add(normalized)

        # Check each action
        for action, target_keys in self._parsed_hotkeys.items():
            if target_keys and target_keys.issubset(self._current_keys):
                if self.mode == "toggle":
                    if self._active_action != action:
                        self._active_action = action
                        if self.on_action_toggle:
                            self.on_action_toggle(action)
                elif self.mode == "push_to_talk":
                    if self._active_action != action:
                        self._active_action = action
                        if self.on_action_start:
                            self.on_action_start(action)
                break

    def _on_release(self, key) -> None:
        normalized = self._normalize_key(key)
        self._current_keys.discard(normalized)

        if self.mode == "push_to_talk":
            if self._active_action:
                target_keys = self._parsed_hotkeys.get(self._active_action, set())
                if not target_keys.issubset(self._current_keys):
                    finished_action = self._active_action
                    self._active_action = None
                    if self.on_action_stop:
                        self.on_action_stop(finished_action)
        elif self.mode == "toggle":
            if self._active_action:
                target_keys = self._parsed_hotkeys.get(self._active_action, set())
                if not target_keys.issubset(self._current_keys):
                    self._active_action = None

    def start(self) -> None:
        if self._is_running:
            return
        self._is_running = True
        self._listener = keyboard.Listener(
            on_press=self._on_press,
            on_release=self._on_release,
        )
        self._listener.daemon = True
        self._listener.start()
        logger.info(f"Global hotkey listener started for hotkeys: {self.hotkeys} (mode={self.mode}).")

    def stop(self) -> None:
        if not self._is_running:
            return
        self._is_running = False
        if self._listener:
            self._listener.stop()
            self._listener = None
        logger.info("Global hotkey listener stopped.")

    def update_hotkeys(self, hotkeys: dict[str, str], mode: str | None = None) -> None:
        self.stop()
        self.hotkeys = hotkeys
        if mode:
            self.mode = mode
        self._reload_hotkeys()
        self.start()
