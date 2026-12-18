"""التحديث الذاتي: بيقرا manifest من ريبو GitHub، وبيحمّل exe الشخصية دي بس، وبيتحقق منه قبل ما يبدّله."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

import persona
from paths import FROZEN, HERE

REPO = "MohammadSalem-7/mini-assistants"
OVERRIDE = os.environ.get("UPDATE_URL", "").rstrip("/")  # للتجربة بس
BASE = OVERRIDE or f"https://github.com/{REPO}/releases/latest/download"
ALLOWED = (f"https://github.com/{REPO}/releases/download/",) + ((OVERRIDE + "/",) if OVERRIDE else ())
WORK = HERE / "update"
SHOW_FILE = "--persona-id"


def current() -> str:
    try:
        return (persona.ROOT / "version.txt").read_text(encoding="utf-8").strip()
    except OSError:
        return "0.0.0"


def parse(version: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", version)[:3])


def _get(url: str, timeout=20):
    request = urllib.request.Request(url, headers={"User-Agent": f"{persona.ID}-updater"})
    return urllib.request.urlopen(request, timeout=timeout)


def pick(value):
    """نص ممكن يكون لكل شخصية بلهجتها: {"hamouda": "...", "default": "..."}."""
    if isinstance(value, dict):
        return value.get(persona.ID) or value.get("default") or ""
    return value or ""


def check() -> dict:
    """بيرجع {available, version, notes, entry, notices}. بيرمي استثناء لو النت أو الملف فيه مشكلة."""
    with _get(f"{BASE}/manifest.json") as response:
        manifest = json.loads(response.read().decode("utf-8"))
    entry = manifest.get("characters", {}).get(persona.ID)
    notices = [{"id": n["id"], "text": pick(n.get("text"))} for n in manifest.get("notices", [])
               if not n.get("characters") or persona.ID in n["characters"]]
    return {"available": bool(entry) and parse(manifest["version"]) > parse(current()),
            "version": manifest["version"], "notes": pick(manifest.get("notes")),
            "entry": entry, "notices": notices}


def verify_persona(path: Path) -> bool:
    """بنشغّل الـ exe الجديد مرة بس يكتب اسم شخصيته، ونقارنه بشخصيتنا."""
    out = WORK / "id.txt"
    out.unlink(missing_ok=True)
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    subprocess.run([str(path), SHOW_FILE, str(out)], timeout=120, creationflags=flags,
                   capture_output=True)
    try:
        return out.read_text(encoding="utf-8").strip() == persona.ID
    except OSError:
        return False


def download(info: dict) -> Path:
    entry = info["entry"]
    url = entry["url"]
    if not url.startswith(ALLOWED):
        raise ValueError("رابط التحديث مش من الريبو بتاعنا")
    WORK.mkdir(parents=True, exist_ok=True)
    target = WORK / f"{persona.cfg['exe']}.new.exe"
    digest = hashlib.sha256()
    with _get(url, timeout=60) as response, open(target, "wb") as f:
        while chunk := response.read(1 << 20):
            f.write(chunk)
            digest.update(chunk)
    target.chmod(0o755)  # لينكس بس بيحتاجها
    if digest.hexdigest().lower() != entry["sha256"].lower():
        target.unlink(missing_ok=True)
        raise ValueError("الملف اتحمّل تالف (الهاش مش مطابق)")
    if not verify_persona(target):
        target.unlink(missing_ok=True)
        raise ValueError("الملف ده مش بتاع الشخصية دي")
    return target


def install(new: Path, current_exe: Path = None, launch: bool = True) -> None:
    """بنغيّر اسم الـ exe الشغال (ويندوز بيسمح)، وبنحط الجديد مكانه، وبنفتحه بعد ما القديم يقفل."""
    exe = Path(current_exe or sys.executable)
    old = exe.with_name(exe.stem + ".old.exe")
    old.unlink(missing_ok=True)
    exe.rename(old)
    try:
        shutil.move(str(new), str(exe))
    except OSError:
        old.rename(exe)  # رجّع القديم لو فشل
        raise
    if launch:
        subprocess.Popen(f'ping -n 3 127.0.0.1 >nul & start "" "{exe}"', shell=True,
                         creationflags=getattr(subprocess, "DETACHED_PROCESS", 0)
                         | getattr(subprocess, "CREATE_NO_WINDOW", 0))


def cleanup() -> None:
    """بعد التحديث: امسح القديم والملفات المؤقتة."""
    if FROZEN:
        for old in Path(sys.executable).parent.glob("*.old.exe"):
            old.unlink(missing_ok=True)
    shutil.rmtree(WORK, ignore_errors=True)
