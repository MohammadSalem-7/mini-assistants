"""الاختصار، والتشغيل مع ويندوز، والملاحظات، وأوضاع المذاكرة والشغل."""
from persona import _
import persona
import ctypes
import json
import sys
import time
from pathlib import Path

from PyQt6.QtCore import QAbstractNativeEventFilter

import tools
from paths import FROZEN, HERE

NOTES = HERE / "notes.json"
MODES = HERE / "modes.json"

# ---------- الأوضاع (عدّلها من modes.json) ----------
DEFAULT_MODES = {
    "مذاكرة": {"open": ["https://youtube.com", "المفكرة"], "music": True, "focus": 25, "break": 5},
    "شغل": {"open": ["https://github.com", "visual studio code"], "music": True, "focus": 50, "break": 10},
}


def _read(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return default


def _write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def modes():
    if not MODES.exists():
        _write(MODES, DEFAULT_MODES)
    return _read(MODES, DEFAULT_MODES)


class Pomodoro:
    def __init__(self):
        self.stop()

    def start(self, focus=25, rest=5) -> str:
        self.focus, self.rest, self.resting = focus, rest, False
        self.until = time.time() + focus * 60
        return f"⏱ تركيز {focus} دقيقة وراحة {rest}."

    def stop(self) -> str:
        self.until = None
        return _("⏱ قفلت التايمر.")

    def left(self) -> str:
        if not self.until:
            return _("مفيش تايمر شغال.")
        minutes = max(1, round((self.until - time.time()) / 60))
        return _("فاضل حوالي {0} دقيقة على {1}.", minutes, 'آخر الراحة' if self.resting else 'الراحة')

    def tick(self):
        """بيرجع رسالة لما المرحلة تخلص."""
        if not self.until or time.time() < self.until:
            return None
        self.resting = not self.resting
        self.until = time.time() + (self.rest if self.resting else self.focus) * 60
        return _("☕ راحة {0} دقايق، قوم اتحرك.", self.rest) if self.resting else _("💪 الراحة خلصت، يلا نكمل.")


# ---------- الملاحظات ----------
def add_note(text: str) -> str:
    notes = _read(NOTES, [])
    notes.append(text.strip())
    _write(NOTES, notes)
    return _("سجلتها 📝 (رقم {0})", len(notes))


def list_notes() -> str:
    notes = _read(NOTES, [])
    if not notes:
        return _("مفيش ملاحظات.")
    return "ملاحظاتك:\n" + "\n".join(f"{i}. {n}" for i, n in enumerate(notes, 1))


def delete_note(number: int) -> str:
    notes = _read(NOTES, [])
    if not 1 <= number <= len(notes):
        return _("مفيش ملاحظة بالرقم ده.")
    gone = notes.pop(number - 1)
    _write(NOTES, notes)
    return f"مسحت «{gone}»."


def remind_note(number: int, minutes: int) -> str:
    notes = _read(NOTES, [])
    if not 1 <= number <= len(notes):
        return _("مفيش ملاحظة بالرقم ده.")
    return tools.add_reminder(notes[number - 1], minutes)


# ---------- التشغيل مع ويندوز ----------
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def startup_enabled() -> bool:
    if sys.platform != "win32":
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            winreg.QueryValueEx(key, persona.cfg["registry"])
        return True
    except OSError:
        return False


def set_startup(enabled: bool) -> str:
    if sys.platform != "win32":
        return _("دي شغالة على ويندوز بس.")
    import winreg
    exe = Path(sys.executable).with_name("pythonw.exe")
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        try:
            for old in persona.cfg.get("old_registry", []):  # أسماء قديمة
                winreg.DeleteValue(key, old)
        except FileNotFoundError:
            pass
        if enabled:
            command = f'"{sys.executable}"' if FROZEN else f'"{exe}" "{HERE / "assistant.py"}"'
            winreg.SetValueEx(key, persona.cfg["registry"], 0, winreg.REG_SZ, command)
            return _("هشتغل لوحدي مع بداية ويندوز ✅")
        try:
            winreg.DeleteValue(key, persona.cfg["registry"])
        except FileNotFoundError:
            pass
    return _("مش هشتغل مع بداية ويندوز.")


# ---------- اختصار Ctrl+Alt+H ----------
class Hotkey(QAbstractNativeEventFilter):
    def __init__(self, callback):
        super().__init__()
        self.callback = callback
        self.ok = False
        if sys.platform == "win32":
            MOD_ALT, MOD_CONTROL, MOD_NOREPEAT = 0x1, 0x2, 0x4000
            self.ok = bool(ctypes.windll.user32.RegisterHotKey(
                None, 1, MOD_ALT | MOD_CONTROL | MOD_NOREPEAT, ord(persona.cfg["hotkey"])))

    def nativeEventFilter(self, event_type, message):
        if sys.platform == "win32" and event_type == b"windows_generic_MSG":
            from ctypes import wintypes
            if wintypes.MSG.from_address(int(message)).message == 0x0312:  # WM_HOTKEY
                self.callback()
        return False, 0
