"""مشغّل الأغاني: بيختار على ذوقه وبيتعلم من السكيب."""
from persona import _
import ctypes
import json
import os
import random
import re
import sys
from pathlib import Path

from PyQt6.QtCore import QObject, QUrl, pyqtSignal
from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer

from paths import HERE

STATE = HERE / "music.json"
EXTS = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".wma"}


def normalize(text: str) -> str:
    text = re.sub(r"[\u064B-\u0652\u0640]", "", text.lower().strip())
    return text.translate(str.maketrans("أإآةى", "اااهي"))


def system_volume(action: str) -> str:
    """صوت ويندوز كله، كأنك دوست على زراير الصوت في الكيبورد."""
    if sys.platform != "win32":
        return _("التحكم في صوت الجهاز شغال على ويندوز بس.")
    key = {"louder": 0xAF, "quieter": 0xAE, "mute": 0xAD}[action]
    for _ in range(1 if action == "mute" else 5):  # كل دوسة 2%
        ctypes.windll.user32.keybd_event(key, 0, 0, 0)
        ctypes.windll.user32.keybd_event(key, 0, 2, 0)
    return {"louder": _("🔊 عليت صوت الجهاز"), "quieter": _("🔉 وطيت صوت الجهاز"),
            "mute": "🔇 كتمت/رجعت صوت الجهاز"}[action]


class Music(QObject):
    # الأوامر ممكن تيجي من thread تاني، فالمشغل نفسه بيتحرك عن طريق signal
    do = pyqtSignal(str, str)
    now = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        try:
            self.data = json.loads(STATE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.data = {}
        self.data.setdefault("folder", "")
        self.data.setdefault("scores", {})
        self.history = self.data.setdefault("history", [])
        self.current = self.data.get("current")
        self.state = "stopped"
        self.waiting = False  # مستني المستخدم يكتب المسار
        self.player = QMediaPlayer()
        self.output = QAudioOutput()
        self.output.setVolume(0.6)
        self.player.setAudioOutput(self.output)
        self.player.mediaStatusChanged.connect(self._status)
        self.do.connect(self._apply)

    def _apply(self, action, arg):
        if action == "load":
            self.player.setSource(QUrl.fromLocalFile(arg))
            self.player.play()
        elif action == "volume":
            self.output.setVolume(float(arg))
        else:
            getattr(self.player, action)()

    def _status(self, status):
        if status == QMediaPlayer.MediaStatus.EndOfMedia and self.current:
            self._score(+1)
            self.now.emit(self.next(skipped=False))

    def _save(self):
        STATE.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")

    def _score(self, delta):
        scores = self.data["scores"]
        scores[self.current] = max(-4, min(8, scores.get(self.current, 0) + delta))
        self._save()

    def _tracks(self):
        folder = self.data["folder"]
        if not folder or not os.path.isdir(folder):
            return self._from_library()
        return [os.path.join(r, f) for r, _, files in os.walk(folder)
                for f in files if Path(f).suffix.lower() in EXTS]

    def _from_library(self):
        try:  # لو مفيش فولدر محدد، خد الأغاني اللي لقاها الفحص
            allowed = json.loads((HERE / "settings.json").read_text(encoding="utf-8-sig"))["files"]
            index = json.loads((HERE / "library.json").read_text(encoding="utf-8"))
            return [p for _, p in index["songs"] if os.path.isfile(p)] if allowed else []
        except (OSError, ValueError, KeyError):
            return []

    def play_path(self, path: str) -> str:
        if self.current and self.current != path:
            self.history.append(self.current)
            del self.history[:-50]
        self.current = self.data["current"] = path
        self.state = "playing"
        self._save()
        self.do.emit("load", path)
        return f"▶ {Path(path).stem}"

    def resume(self) -> str:
        if not self.current or not os.path.isfile(self.current):
            return self.play(fresh=True)
        # بعد ما البرنامج يتقفل لازم نحمّل الملف من تاني
        if self.player.source().isEmpty():
            return self.play_path(self.current)
        self.state = "playing"
        self.do.emit("play", "")
        return f"▶ {Path(self.current).stem}"

    def set_folder(self, path: str) -> str:
        path = path.strip().strip('"\'')
        if not os.path.isdir(path):
            return _("ملقتش الفولدر ده. انسخ المسار تاني، أو اكتب «الغي».")
        self.data["folder"] = path
        count = len(self._tracks())
        if not count:
            self.data["folder"] = ""
            return _("الفولدر ده مفيهوش ملفات صوت. ابعت مسار تاني، أو اكتب «الغي».")
        self.waiting = False
        self._save()
        return f"لقيت {count} أغنية 🎵\n" + self.play()

    def ask_folder(self) -> str:
        self.waiting = True
        return _("فين فولدر الأغاني؟ ابعتلي المسار (مثلاً C:\\Users\\{owner_en}\\Music).")

    def play(self, query: str = "", fresh: bool = False) -> str:
        # «شغل» بعد إيقاف بتكمل نفس الأغنية مش بتعديها
        if not query and not fresh and self.current and self.state != "playing" \
                and os.path.isfile(self.current):
            return self.resume()
        tracks = self._tracks()
        if not tracks:
            return self.ask_folder()
        if query:
            q = normalize(query)
            matches = [t for t in tracks if q in normalize(Path(t).stem)]
            if not matches:
                return _("ملقتش أغنية فيها «{0}».", query)
            track = random.choice(matches)
        else:
            # على ذوقه: اللي بتكمله بيظهر أكتر، واللي بتعديه أقل، من غير تكرار قريب
            recent = self.history[-min(10, len(tracks) - 1):] if len(tracks) > 1 else []
            pool = [t for t in tracks if t not in recent and t != self.current] or tracks
            weights = [max(0.2, 1 + 0.5 * self.data["scores"].get(t, 0)) for t in pool]
            track = random.choices(pool, weights)[0]
        return self.play_path(track)

    def next(self, skipped: bool = True) -> str:
        if skipped and self.current:
            self._score(-1)
        return self.play(fresh=True)

    def previous(self) -> str:
        if not self.history:
            return _("مفيش أغنية قبلها.")
        track = self.history.pop()
        self.current = None  # عشان الحالية متتحطش في السجل تاني
        return self.play_path(track)

    def control(self, action: str, query: str = "") -> str:
        if action == "play":
            return self.play(query)
        if action == "next":
            return self.next()
        if action == "previous":
            return self.previous()
        if action == "mute":
            return system_volume(action)
        if action in ("louder", "quieter"):
            # من غير أغاني، أو لو صوتها وصل لآخره، نتحكم في صوت الجهاز
            playing = self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState
            limit = 1.0 if action == "louder" else 0.0
            if not playing or abs(self.output.volume() - limit) < 0.01:
                return system_volume(action)
            level = self.output.volume() + (0.15 if action == "louder" else -0.15)
            level = max(0.0, min(1.0, level))
            self.do.emit("volume", str(level))
            return f"الصوت {round(level * 100)}%"
        if action == "resume":
            return self.resume()
        if action == "restart":
            return self.play_path(self.current) if self.current else _("مفيش أغنية.")
        if action in ("pause", "stop"):
            if not self.current:
                return _("مفيش أغنية شغالة.")
            self.state = "paused" if action == "pause" else "stopped"
            self.do.emit(action, "")
            return _("⏸ وقفتها") if action == "pause" else _("⏹ قفلت الأغاني")
        return "أمر مش معروف."
