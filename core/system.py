from persona import _
import asyncio
import ctypes
import json
import shutil
import socket
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from logs import log
from paths import HERE

WIN = sys.platform == "win32"


def fullscreen(own_window=0) -> bool:
    if not WIN:
        return False
    from ctypes import wintypes

    class Info(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("monitor", wintypes.RECT),
                    ("work", wintypes.RECT), ("flags", wintypes.DWORD)]

    user = ctypes.windll.user32
    user.GetForegroundWindow.restype = wintypes.HWND
    user.MonitorFromWindow.restype = wintypes.HANDLE
    user.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
    user.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
    hwnd = user.GetForegroundWindow()
    if not hwnd or hwnd == own_window:
        return False
    name = ctypes.create_unicode_buffer(64)
    user.GetClassNameW(hwnd, name, 64)
    if name.value in ("Progman", "WorkerW", "Shell_TrayWnd"):
        return False
    rect, info = wintypes.RECT(), Info(cbSize=ctypes.sizeof(Info))
    user.GetWindowRect(hwnd, ctypes.byref(rect))
    user.GetMonitorInfoW(user.MonitorFromWindow(hwnd, 2), ctypes.byref(info))
    m = info.monitor
    return (rect.left <= m.left and rect.top <= m.top
            and rect.right >= m.right and rect.bottom >= m.bottom)


def battery():
    if not WIN:
        return None

    class Power(ctypes.Structure):
        _fields_ = [("ac", ctypes.c_byte), ("flag", ctypes.c_ubyte),
                    ("percent", ctypes.c_ubyte), ("saver", ctypes.c_byte),
                    ("life", ctypes.c_ulong), ("full", ctypes.c_ulong)]

    p = Power()
    if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(p)):
        return None
    return None if p.percent > 100 or p.flag & 128 else (p.percent, p.ac == 1)


def online() -> bool:
    try:
        socket.create_connection(("1.1.1.1", 53), timeout=3).close()
        return True
    except OSError:
        return False


def media_key(action: str) -> str:
    if not WIN:
        return _("التحكم في المشغلات شغال على ويندوز بس.")
    key = {"pause": 0xB3, "resume": 0xB3, "next": 0xB0, "previous": 0xB1}[action]
    ctypes.windll.user32.keybd_event(key, 0, 0, 0)
    ctypes.windll.user32.keybd_event(key, 0, 2, 0)
    return {"pause": _("⏯ وقفت المشغل"), "resume": _("⏯ شغلت المشغل"),
            "next": "⏭ اللي بعده", "previous": "⏮ اللي قبله"}[action]


def _session(seek=None):
    try:
        from winrt.windows.media.control import \
            GlobalSystemMediaTransportControlsSessionManager as Manager

        async def run():
            session = (await Manager.request_async()).get_current_session()
            if not session or "ZuneMusic" not in session.source_app_user_model_id:
                return None
            line = session.get_timeline_properties()
            if seek is not None:
                await session.try_change_playback_position_async(int(seek * 10_000_000))
            return line.position.total_seconds(), line.end_time.total_seconds()

        with ThreadPoolExecutor(1) as pool:
            return pool.submit(asyncio.run, run()).result(timeout=5)
    except ImportError:
        return None
    except Exception:
        log.warning("معرفتش أقرا المشغل", exc_info=True)
        return None


def now_playing():
    try:
        from winrt.windows.media.control import \
            GlobalSystemMediaTransportControlsSessionManager as Manager

        async def run():
            session = (await Manager.request_async()).get_current_session()
            if not session:
                return None
            props = await session.try_get_media_properties_async()
            if not props.title:
                return None
            return session.source_app_user_model_id, props.title, props.artist

        with ThreadPoolExecutor(1) as pool:
            return pool.submit(asyncio.run, run()).result(timeout=5)
    except ImportError:
        return None
    except Exception:
        log.warning("معرفتش أقرا اللي شغال", exc_info=True)
        return None


def player_position():
    return _session()


def player_seek(seconds: float):
    return _session(seek=seconds)


def shutdown(seconds: int, restart: bool = False) -> str:
    if not WIN:
        return _("قفل الجهاز شغال على ويندوز بس.")
    hidden = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    subprocess.run(["shutdown", "/a"], capture_output=True, creationflags=hidden)
    done = subprocess.run(["shutdown", "/r" if restart else "/s", "/t", str(seconds)],
                          capture_output=True, creationflags=hidden)
    if done.returncode:
        log.warning("shutdown فشل: %s %s", done.returncode, done.stderr)
        return f"ويندوز رفض الأمر (خطأ {done.returncode})."
    if not seconds:
        return _("بقفل دلوقتي 👋 لو فيه حاجة مش متسيفة ويندوز هيسألك.")
    return _("تمام ✅ لو غيرت رأيك قول «الغي القفل».")


def cancel_shutdown() -> str:
    if WIN:
        subprocess.run(["shutdown", "/a"], capture_output=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return _("لغيت قفل الجهاز.")


FOLDERS = {
    "صور": {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp"},
    "فيديو": {".mp4", ".mkv", ".avi", ".mov", ".webm"},
    "صوتيات": {".mp3", ".wav", ".m4a", ".flac"},
    "مستندات": {".pdf", ".docx", ".doc", ".xlsx", ".pptx", ".txt"},
    "برامج": {".exe", ".msi"},
    "مضغوط": {".zip", ".rar", ".7z"},
}
UNDO = HERE / "undo.json"


def plan_downloads(folder: Path = None) -> list:
    folder = folder or Path.home() / "Downloads"
    moves = []
    for f in folder.iterdir() if folder.is_dir() else []:
        if not f.is_file() or time.time() - f.stat().st_mtime < 300:
            continue
        for name, exts in FOLDERS.items():
            if f.suffix.lower() in exts:
                moves.append((f, folder / name / f.name))
    return moves


def apply_moves(moves: list) -> str:
    done = []
    for source, target in moves:
        target.parent.mkdir(exist_ok=True)
        number = 1
        while target.exists():
            target = target.with_name(f"{source.stem} ({number}){source.suffix}")
            number += 1
        try:
            shutil.move(str(source), str(target))
            done.append([str(source), str(target)])
        except OSError:
            log.warning("معرفتش أنقل %s", source, exc_info=True)
    UNDO.write_text(json.dumps(done, ensure_ascii=False), encoding="utf-8")
    return _("رتبت {0} ملف ✅ لو عايز ترجعهم قول «رجع التنزيلات».", len(done))


def undo_downloads() -> str:
    try:
        done = json.loads(UNDO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return _("مفيش ترتيب أرجعه.")
    count = 0
    for source, target in done:
        if Path(target).is_file() and not Path(source).exists():
            shutil.move(target, source)
            count += 1
    UNDO.unlink()
    return _("رجعت {0} ملف مكانه.", count)
