"""الحاجات اللي المساعد يقدر يعملها. عشان تزود قدرة: اكتب دالة وضيفها في TOOLS."""
from persona import _
import json
import os
import time
import webbrowser
from pathlib import Path

from paths import HERE

REMINDERS = HERE / "reminders.json"
# ملفات ممكن تشغل كود، فمش بنفتحها من البحث
BLOCKED = {".exe", ".bat", ".cmd", ".com", ".msi", ".ps1", ".vbs", ".js", ".jar",
           ".scr", ".reg", ".py", ".pyw", ".hta", ".wsf", ".lnk"}

# أسماء مختصرة، زود عليها براحتك
APPS = {
    "المفكرة": "notepad", "notepad": "notepad",
    "الآلة الحاسبة": "calc", "الالة الحاسبة": "calc", "calc": "calc",
    "الرسام": "mspaint", "paint": "mspaint",
    "المستكشف": "explorer", "explorer": "explorer",
}
SITES = {
    "يوتيوب": "https://youtube.com", "youtube": "https://youtube.com",
    "جيتهاب": "https://github.com", "github": "https://github.com",
    "جوجل": "https://google.com", "google": "https://google.com",
    "ديسكورد": "https://discord.com/app",
}


def _start_menu_shortcuts():
    for var in ("APPDATA", "PROGRAMDATA"):
        root = os.environ.get(var)
        if root:
            yield from (Path(root) / "Microsoft/Windows/Start Menu/Programs").rglob("*.lnk")


def open_app(name: str) -> str:
    key = name.strip().lower()
    if not key:
        return _("قولّي اسم البرنامج.")
    if key in SITES:
        return open_url(SITES[key])
    target = APPS.get(key)
    if not target:
        # دور في قائمة ابدأ
        matches = [s for s in _start_menu_shortcuts() if key in s.stem.lower()]
        if not matches:
            return _("ملقتش برنامج اسمه «{0}».", name)
        target = str(min(matches, key=lambda s: len(s.stem)))
    if not hasattr(os, "startfile"):
        return _("فتح البرامج شغال على ويندوز بس.")
    os.startfile(target)
    return f"فتحت {name} ✅"


def open_url(url: str) -> str:
    url = url.strip()
    if "://" not in url:
        url = "https://" + url
    if not url.lower().startswith(("http://", "https://")):
        return _("بفتح روابط المواقع بس.")
    webbrowser.open(url)
    return f"فتحت {url} ✅"


NO_FILES = _("مش معايا صلاحية للملفات. فعّلها من «اسألني من الأول».")


def _files_allowed() -> bool:
    try:
        return json.loads((HERE / "settings.json").read_text(encoding="utf-8-sig"))["files"] is True
    except (OSError, ValueError, KeyError):
        return False


def search_files(query: str, limit: int = 8) -> str:
    if not _files_allowed():
        return NO_FILES
    query = query.strip().lower()
    if not query:
        return _("قولّي أدور على إيه.")
    found, deadline = [], time.time() + 6
    for folder in ("Desktop", "Documents", "Downloads", "Pictures"):
        for root, dirs, files in os.walk(Path.home() / folder):
            dirs[:] = [d for d in dirs if not d.startswith(".") and d != "node_modules"]
            found += [os.path.join(root, f) for f in files if query in f.lower()]
            if len(found) >= limit or time.time() > deadline:
                break
        if len(found) >= limit or time.time() > deadline:
            break
    if not found:
        return _("ملقتش ملفات فيها «{0}».", query)
    return "لقيت:\n" + "\n".join(found[:limit])


def open_file(path: str) -> str:
    if not _files_allowed():
        return NO_FILES
    p = Path(path).expanduser()
    if not p.is_file():
        return "الملف مش موجود."
    if p.suffix.lower() in BLOCKED:
        return _("الملف ده ممكن يشغل كود، افتحه بنفسك.")
    if not hasattr(os, "startfile"):
        return _("فتح الملفات شغال على ويندوز بس.")
    os.startfile(p)
    return f"فتحت {p.name} ✅"


def _load():
    try:
        return json.loads(REMINDERS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def _save(items):
    REMINDERS.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")


def add_reminder(text: str, minutes: float) -> str:
    minutes = float(minutes)
    if not 0 < minutes <= 60 * 24 * 365:
        return _("المدة مش مظبوطة.")
    items = _load()
    items.append({"text": text, "at": time.time() + minutes * 60})
    _save(items)
    return _("هفكرك بـ «{0}» بعد {1:g} دقيقة ⏰", text, minutes)


def due_reminders() -> list:
    items, now = _load(), time.time()
    due = [r for r in items if r["at"] <= now]
    if due:
        _save([r for r in items if r["at"] > now])
    return [r["text"] for r in due]


def _spec(tool, description, /, **props):
    return {"type": "function", "function": {
        "name": tool, "description": description,
        "parameters": {"type": "object",
                       "properties": {k: {"type": v} for k, v in props.items()},
                       "required": list(props)}}}


TOOLS = {f.__name__: f for f in (open_app, open_url, search_files, open_file, add_reminder)}
SPECS = [
    _spec("open_app", "Open an installed Windows program by name", name="string"),
    _spec("open_url", "Open a website in the browser", url="string"),
    _spec("search_files", "Search file names in the user's folders", query="string"),
    _spec("open_file", "Open a document or image by full path", path="string"),
    _spec("music", "Control the music player. action: play, pause, resume, stop, next, "
          "previous, louder, quieter, mute. query: song name, or empty to let the assistant choose",
          action="string", query="string"),
    _spec("add_reminder", "Set a reminder after N minutes", text="string", minutes="number"),
]
