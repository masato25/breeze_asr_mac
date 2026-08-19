import logging
import os
import subprocess
import time

logger = logging.getLogger("breeze_asr.injector")

try:
    import AppKit
    import Quartz

    HAS_PYOBJC = True
except ImportError:
    HAS_PYOBJC = False


class TextInjector:
    """Handles clipboard injection, direct keystroke typing, and Command+V pasting at cursor position."""

    @staticmethod
    def is_accessibility_trusted() -> bool:
        """Check if application has macOS Accessibility permissions."""
        if HAS_PYOBJC:
            try:
                from ApplicationServices import AXIsProcessTrusted

                return AXIsProcessTrusted()
            except Exception:
                pass
        return True

    @staticmethod
    def check_microphone_permission() -> int:
        """Check macOS microphone authorization status.
        0: NotDetermined, 1: Restricted, 2: Denied, 3: Authorized
        """
        try:
            import AVFoundation

            return int(AVFoundation.AVCaptureDevice.authorizationStatusForMediaType_(AVFoundation.AVMediaTypeAudio))
        except Exception:
            return 3

    @staticmethod
    def open_microphone_settings() -> None:
        """Opens macOS Privacy & Security > Microphone settings panel."""
        subprocess.run(
            ["open", "x-apple.systempreferences:com.apple.preference.security?Privacy_Microphone"], check=False
        )

    @staticmethod
    def copy_to_clipboard(text: str) -> bool:
        """Copy text to macOS system clipboard."""
        if not text:
            return False
        try:
            if HAS_PYOBJC:
                pasteboard = AppKit.NSPasteboard.generalPasteboard()
                pasteboard.clearContents()
                pasteboard.setString_forType_(text, AppKit.NSPasteboardTypeString)
                return True
            else:
                p = subprocess.Popen(["pbcopy"], stdin=subprocess.PIPE)
                p.communicate(text.encode("utf-8"))
                return p.returncode == 0
        except Exception as e:
            logger.error(f"Failed to copy to clipboard: {e}")
            return False

    @staticmethod
    def paste_into_active_app(text: str | None = None) -> bool:
        """Copies text (if provided) and triggers Cmd+V key event in the active window at cursor."""
        if text:
            TextInjector.copy_to_clipboard(text)

        # Small delay to ensure clipboard is ready
        time.sleep(0.04)

        try:
            if HAS_PYOBJC:
                kVK_ANSI_V = 0x09
                source = Quartz.CGEventSourceCreate(Quartz.kCGEventSourceStateCombinedSessionState)

                # Command down + V down
                key_down = Quartz.CGEventCreateKeyboardEvent(source, kVK_ANSI_V, True)
                Quartz.CGEventSetFlags(key_down, Quartz.kCGEventFlagMaskCommand)
                Quartz.CGEventPost(Quartz.kCGHIDEventTap, key_down)

                # V up + Command up
                key_up = Quartz.CGEventCreateKeyboardEvent(source, kVK_ANSI_V, False)
                Quartz.CGEventSetFlags(key_up, Quartz.kCGEventFlagMaskCommand)
                Quartz.CGEventPost(Quartz.kCGHIDEventTap, key_up)
                return True
            else:
                applescript = """
                tell application "System Events"
                    keystroke "v" using command down
                end tell
                """
                subprocess.run(["osascript", "-e", applescript], check=False)
                return True
        except Exception as e:
            logger.error(f"Failed to simulate paste: {e}")
            return False

    @staticmethod
    def type_unicode_into_active_app(text: str) -> bool:
        """Types unicode characters directly at cursor location using Quartz CGEventKeyboardSetUnicodeString."""
        if not text or not HAS_PYOBJC:
            return TextInjector.paste_into_active_app(text)

        try:
            source = Quartz.CGEventSourceCreate(Quartz.kCGEventSourceStateCombinedSessionState)
            for char in text:
                event = Quartz.CGEventCreateKeyboardEvent(source, 0, True)
                Quartz.CGEventKeyboardSetUnicodeString(event, len(char), char)
                Quartz.CGEventPost(Quartz.kCGHIDEventTap, event)
                time.sleep(0.002)
            return True
        except Exception as e:
            logger.error(f"Direct unicode typing failed, falling back to paste: {e}")
            return TextInjector.paste_into_active_app(text)

    @staticmethod
    def play_sound(sound_name: str = "Pop") -> None:
        """Plays a system sound (e.g., Pop, Ping, Plop, Tweet, Bleep, Bonk)."""
        sound_path = f"/System/Library/Sounds/{sound_name}.aiff"
        if os.path.exists(sound_path):
            try:
                subprocess.Popen(["afplay", sound_path], stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
            except Exception:
                pass
