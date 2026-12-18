"""الذاكرة، ومواعيدك، وصحصحة الصبح، ومشاريعك."""
from persona import _
import persona
import datetime as dt
import json
import os
import shutil
import subprocess
import time
import urllib.parse
import urllib.request

from PyQt6.QtCore import QDateTime, QTimeZone

import features
import tools
from paths import HERE

PROFILE = HERE / "profile.json"
SETTINGS = HERE / "settings.json"
PROJECTS = HERE / "projects.json"
HISTORY = HERE / "history.json"
DEFAULTS = {"name": _("{owner}"), "city": "", "glow": "#38e8ff", "trim": "#c9a24b",
            "hood": "#221c2e", "briefing": True, "last_briefing": "",
            "timezone": persona.cfg["timezone"], "clipboard": False, "files": False, "share_memory": False,
            "setup_done": False, "auto_update": True, "seen_notices": [], "skin": persona.cfg["default_skin"], "roots": [], "walk": True, "chatter": True,
            "health": True, "speak": False}


def read(path, default):
    return features._read(path, default)


def write(path, data):
    features._write(path, data)


def settings() -> dict:
    return {**DEFAULTS, **read(SETTINGS, {})}


def set_setting(key, value):
    write(SETTINGS, {**settings(), key: value})


# ---------- الوقت حسب التايم زون ----------
def _zone():
    name = settings()["timezone"]
    zone = QTimeZone(name.encode()) if name else QTimeZone.systemTimeZone()
    return zone if zone.isValid() else QTimeZone.systemTimeZone()


def local(stamp: float) -> dt.datetime:
    offset = _zone().offsetFromUtc(QDateTime.fromSecsSinceEpoch(int(stamp)))
    utc = dt.datetime.fromtimestamp(stamp, dt.timezone.utc).replace(tzinfo=None)
    return utc + dt.timedelta(seconds=offset)


def now() -> dt.datetime:
    return local(time.time())


def stamp(moment: dt.datetime) -> float:
    """وقت محلي (في التايم زون بتاعك) إلى epoch."""
    guess = moment.replace(tzinfo=dt.timezone.utc).timestamp()
    offset = _zone().offsetFromUtc(QDateTime.fromSecsSinceEpoch(int(guess)))
    return guess - offset


# ---------- يفتكرك ----------
def facts() -> list:
    return read(PROFILE, [])


def remember(text: str) -> str:
    items = facts()
    if text.strip() not in items:
        write(PROFILE, items + [text.strip()])
    return _("هفتكرها 🧠")


def what_i_know() -> str:
    items = facts()
    if not items:
        return _("لسه معرفش حاجة. قولّي «افتكر إن …».")
    return _("اللي أعرفه عنك:\n") + "\n".join(f"{i}. {f}" for i, f in enumerate(items, 1))


def forget(number: int) -> str:
    items = facts()
    if not 1 <= number <= len(items):
        return _("مفيش حاجة بالرقم ده.")
    gone = items.pop(number - 1)
    write(PROFILE, items)
    return f"نسيت «{gone}»."


# ---------- المواعيد ----------
def add_appointment(text: str, when: str) -> str:
    """when بالشكل 2026-12-15 18:00"""
    try:
        moment = dt.datetime.fromisoformat(when.strip())
    except ValueError:
        return _("اكتب الميعاد كده: 2026-12-15 18:00")
    if moment <= now():
        return _("الميعاد ده فات.")
    items = tools._load()
    items.append({"text": text.strip(), "at": stamp(moment)})
    tools._save(items)
    return _("سجلت الميعاد: «{0}» يوم {1:%d/%m} الساعة {2:%H:%M} 📅", text, moment, moment)


def appointments(today_only=False) -> str:
    items = sorted(tools._load(), key=lambda r: r["at"])
    if today_only:
        today = now().date()
        items = [r for r in items if local(r["at"]).date() == today]
    if not items:
        return _("مفيش مواعيد.")
    return "\n".join(f"• {local(r['at']):%d/%m %H:%M} - {r['text']}"
                     for r in items[:10])


# ---------- صحصحة الصبح ----------
def _get(url, **params):
    with urllib.request.urlopen(url + "?" + urllib.parse.urlencode(params), timeout=10) as r:
        return json.load(r)


def weather(city: str) -> str:
    if not city:
        return _("قولّي «مدينتي القاهرة» (اكتب مدينتك) عشان أجيبلك الطقس.")
    try:
        place = _get("https://geocoding-api.open-meteo.com/v1/search",
                     name=city, count=1, language="ar")["results"][0]
        data = _get("https://api.open-meteo.com/v1/forecast",
                    latitude=place["latitude"], longitude=place["longitude"],
                    current="temperature_2m", timezone="auto", forecast_days=1,
                    daily="temperature_2m_max,temperature_2m_min,precipitation_probability_max")
        day = data["daily"]
        return (_("🌤 {0}: دلوقتي {1:.0f}°، من {2:.0f}° لـ {3:.0f}°، احتمال المطر {4}%", place['name'], data['current']['temperature_2m'], day['temperature_2m_min'][0], day['temperature_2m_max'][0], day['precipitation_probability_max'][0]))
    except Exception:
        return _("معرفتش أجيب الطقس دلوقتي (اتأكد من اسم المدينة والنت).")


def briefing() -> str:
    s = settings()
    today = now()
    hello = "صباح الخير" if today.hour < 12 else "مساء الخير"
    days = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]
    set_setting("last_briefing", today.date().isoformat())
    return "\n".join([f"{hello} يا {s['name']} ☀️",
                      _("النهارده {0} {1:%d/%m/%Y}", days[today.weekday()], today),
                      weather(s["city"]),
                      _("مواعيد النهارده:\n") + appointments(today_only=True),
                      features.list_notes()])


def briefing_due() -> bool:
    s = settings()
    today = now()
    return s["briefing"] and today.hour >= 5 and s["last_briefing"] != today.date().isoformat()


# ---------- المشاريع ----------
def projects() -> dict:
    return read(PROJECTS, {})


def add_project(name: str, path: str) -> str:
    path = path.strip().strip('"\'')
    if not os.path.isdir(path):
        return _("ملقتش الفولدر ده.")
    write(PROJECTS, {**projects(), name.strip(): path})
    return f"ضفت مشروع {name}. اكتب «افتح مشروع {name}»."


def _project(name):
    for title, path in projects().items():
        if title.lower() == name.strip().lower():
            return title, path
    return None, None


def git_status(name: str) -> str:
    title, path = _project(name)
    if not path:
        return _("مفيش مشروع اسمه {0}. ضيفه بـ «ضيف مشروع {1} <المسار>».", name, name)
    try:
        done = subprocess.run(
            ["git", "-c", "core.fsmonitor=false", "-C", path, "status", "--short", "--branch"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired):
        return _("معرفتش أشغل git. اتأكد إنه متسطب.")
    if done.returncode:
        return _("{0}: الفولدر ده مش git repo.", title)
    lines = done.stdout.strip().splitlines()
    branch, changes = lines[0].lstrip("# "), lines[1:]
    if not changes:
        return _("{0} ({1}): مفيش تعديلات ✅", title, branch)
    return f"{title} ({branch}): {len(changes)} ملف متعدل\n" + "\n".join(changes[:10])


def open_project(name: str) -> str:
    title, path = _project(name)
    if not path:
        return git_status(name)
    code = shutil.which("code")
    if code:
        subprocess.Popen([code, path], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        opened = f"فتحت {title} في VS Code ✅"
    elif hasattr(os, "startfile"):
        os.startfile(path)
        opened = _("ملقتش VS Code، فتحتلك الفولدر.")
    else:
        return _("ملقتش VS Code.")
    return opened + "\n" + git_status(name)


# ---------- الأفلام اللي شفتها ----------
WATCHED = HERE / "watched.json"


def watched() -> dict:
    return read(WATCHED, {})


def set_watched(path: str, position: float = 0):
    write(WATCHED, {**watched(), path: {"at": time.time(), "position": position}})
