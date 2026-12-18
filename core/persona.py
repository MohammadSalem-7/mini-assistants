"""الشخصية الحالية: بتتحدد بالمتغير PERSONA أو بملف persona.txt جنب الـ exe، وبتتحمل منها الإعدادات والقاموس."""
import json
import os
import sys
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)
ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))


def _pick() -> str:
    if os.environ.get("PERSONA"):
        return os.environ["PERSONA"]
    try:
        return (ROOT / "build_persona.txt").read_text(encoding="utf-8").strip()
    except OSError:
        return "medo"


ID = _pick()
DIR = ROOT / "characters" / ID
ASSETS = DIR / "assets"


def _json(name, default):
    try:
        return json.loads((DIR / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


cfg = _json("character.json", {})
catalog = _json("dialect.json", {})
commands = _json("commands.json", {})
if not cfg:
    raise SystemExit(f"الشخصية «{ID}» مش موجودة في characters/")

fields = {"name": cfg["name"], "owner": cfg["owner"], "owner_en": cfg["owner_en"], "hotkey": f"Ctrl+Alt+{cfg['hotkey']}"}


def _(text: str, *args) -> str:
    """رسالة بلهجة الشخصية. النص المصري هو الأصل، والقاموس بيبدله لو الشخصية ليها صيغة تانية."""
    return catalog.get(text, text).format(*args, **fields)


def skin(key: str) -> dict:
    return cfg["skins"].get(key, {})
