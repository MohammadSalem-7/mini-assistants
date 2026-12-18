"""فهرس الجهاز: الألعاب والأغاني والأفلام والفيديوهات والصور. بيتحفظ على جهازك بس."""
from persona import _
import persona
import json
import os
import random
import re
from pathlib import Path

import extras
from music import normalize
from paths import HERE

INDEX = HERE / "library.json"
AUDIO = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".wma"}
VIDEO = {".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm", ".m4v"}
IMAGE = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp"}
LABELS = {"games": "ألعاب", "movies": "أفلام", "videos": "فيديوهات",
          "songs": "أغاني", "pictures": "صور"}
SKIP = {"windows", "$recycle.bin", "system volume information", "programdata", "appdata",
        "recovery", "node_modules", "__pycache__", "venv", "program files", "program files (x86)"}
GAME_PARENTS = {"games", "game", "common", "epic games", "xboxgames", "gog games", "العاب", "ألعاب"}
NOT_GAME = ("unins", "setup", "install", "crash", "redist", "vcredist", "dxsetup", "report",
            "update", "helper", "config", "touchup", "cleanup")
MOVIE_HINT = re.compile(r"movie|film|افلام|أفلام|فيلم", re.I)


def roots() -> list:
    chosen = [r for r in extras.settings()["roots"] if os.path.isdir(r)]
    if chosen:
        return chosen
    if os.path.isdir("D:\\"):
        return ["D:\\"]
    home = Path.home()
    return [str(home / n) for n in ("Desktop", "Downloads", "Music", "Videos", "Pictures")]


def _game_exe(folder: str):
    best, size = None, 0
    for root, dirs, files in os.walk(folder):
        if root[len(folder):].count(os.sep) >= 3:
            dirs[:] = []
        for f in files:
            if f.lower().endswith(".exe") and not any(w in f.lower() for w in NOT_GAME):
                path = os.path.join(root, f)
                try:
                    if os.path.getsize(path) > size:
                        best, size = path, os.path.getsize(path)
                except OSError:
                    pass
    return best


def scan(folders=None) -> str:
    if not extras.settings()["files"]:
        return _("مش معايا صلاحية للملفات. فعّلها من «اسألني من الأول».")
    index = {kind: [] for kind in LABELS}
    index["_v"] = 2
    for top in folders or roots():
        for root, dirs, files in os.walk(top):
            parent = os.path.basename(root).lower()
            keep = []
            for d in dirs:
                if d.lower() in SKIP or d.startswith((".", "$")):
                    continue
                if parent in GAME_PARENTS:  # كل فولدر هنا لعبة
                    exe = _game_exe(os.path.join(root, d))
                    if exe:
                        index["games"].append([d, exe])
                        continue
                keep.append(d)
            dirs[:] = keep
            # فيديوهات وصور Steam والألعاب مش بتاعتك
            parts = [p.lower() for p in Path(root).parts]
            if any(p.startswith("steam") or p in GAME_PARENTS for p in parts):
                continue
            for f in files:
                name, ext = os.path.splitext(f)
                ext, path = ext.lower(), os.path.join(root, f)
                try:
                    if ext in AUDIO:
                        kind = "songs"
                    elif ext in VIDEO:
                        size = os.path.getsize(path) / 1024 / 1024
                        movie = size >= 300 or (size >= 100 and MOVIE_HINT.search(path))
                        kind = "movies" if movie else "videos"
                    elif ext in IMAGE and os.path.getsize(path) >= 30 * 1024:
                        kind = "pictures"
                    else:
                        continue
                except OSError:
                    continue
                if len(index[kind]) < 20000:
                    index[kind].append([name, path])
    INDEX.write_text(json.dumps(index, ensure_ascii=False), encoding="utf-8")
    return "فحصت " + "، ".join(folders or roots()) + " ✅\n" + summary()


def load() -> dict:
    try:
        index = json.loads(INDEX.read_text(encoding="utf-8"))
        return index if index.get("_v") == 2 else {}  # فهرس قديم يتعمل من جديد
    except (OSError, ValueError):
        return {}


def summary() -> str:
    index = load()
    if not index:
        return _("لسه مفحصتش الجهاز. اكتب «افحص الجهاز».")
    return "، ".join(f"{len(index.get(k, []))} {label}" for k, label in LABELS.items())


def find(kind: str, query: str) -> list:
    words = normalize(query).split()
    return [item for item in load().get(kind, [])
            if all(w in normalize(item[0]) for w in words)]


class Picker:
    """بيعرض اقتراحات ويستنى المستخدم يختار."""

    def __init__(self, music):
        self.music = music
        self.kind = None
        self.items = []
        self.on_movie = None

    def browse(self, kind: str, query: str = "") -> str:
        if not extras.settings()["files"]:
            return _("مش معايا صلاحية للملفات. فعّلها من «اسألني من الأول».")
        if kind not in LABELS:
            return _("مش عارف النوع ده.")
        if not load():
            return _("لسه مفحصتش الجهاز. اكتب «افحص الجهاز».")
        matches = find(kind, query)
        if not matches:
            return _("ملقتش {0}", LABELS[kind]) + (f" بالاسم «{query}»." if query else " على جهازك.")
        if query and len(matches) == 1:
            return self.open(kind, matches[0])
        self.kind = kind
        seen = extras.watched() if kind == "movies" else {}
        fresh = [m for m in matches if m[1] not in seen]
        old = [m for m in matches if m[1] in seen]
        self.items = random.sample(fresh, min(8, len(fresh)))  # اللي لسه متشافش الأول
        self.items += random.sample(old, min(8 - len(self.items), len(old)))
        lines = "\n".join(f"{i}. {name}" + (_(" (شفته)") if path in seen else "")
                          for i, (name, path) in enumerate(self.items, 1))
        return _("عندك {0} من الـ{1}. اختار رقم أو اسم (أو «غيرهم»):\n{2}", len(matches), LABELS[kind], lines)

    def answer(self, text: str):
        """بيرجع رد لو الكلام اختيار من القايمة، وإلا None."""
        if not self.kind:
            return None
        t = " ".join(normalize(text).split())
        if t in ("الغي", "خلاص", "لا خلاص", "cancel", *persona.commands.get("cancel", [])):
            self.kind = None
            return "تمام، لغيت."
        if t in ("غيرهم", "غيرها", "غيرو", "حاجه تانيه", "تاني", "اقترح تاني", *persona.commands.get("other", [])):
            return self.browse(self.kind)
        if t.isdigit():
            if 1 <= int(t) <= len(self.items):
                return self.open(self.kind, self.items[int(t) - 1])
            return _("اختار رقم من القايمة.")
        wanted = re.sub(r"^(?:شغل|شغلي|افتح|افتحي|هات|اختار)\s+", "", t)
        matches = find(self.kind, wanted) if len(wanted) >= 2 else []
        if len(matches) == 1:
            return self.open(self.kind, matches[0])
        if matches:
            return self.browse(self.kind, wanted)
        return None

    def open(self, kind: str, item: list) -> str:
        name, path = item
        self.kind = None
        if not os.path.isfile(path):
            return _("الملف اتنقل أو اتمسح. اكتب «افحص الجهاز».")
        if kind == "songs":
            return self.music.play_path(path)
        allowed = {"games": {".exe"}, "movies": VIDEO, "videos": VIDEO, "pictures": IMAGE}[kind]
        if Path(path).suffix.lower() not in allowed:
            return _("مش هفتح النوع ده.")
        if not hasattr(os, "startfile"):
            return _("الفتح شغال على ويندوز بس.")
        try:
            os.startfile(path, cwd=os.path.dirname(path))
        except OSError as e:
            return _("معرفتش أفتح {0}: {1}", name, e)
        if kind == "movies":
            extras.set_watched(path, extras.watched().get(path, {}).get("position", 0))
            if self.on_movie:
                self.on_movie(path)
        return f"فتحت {name} ✅"
