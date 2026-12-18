"""مكان ملفات البيانات: data/<الشخصية> وقت التطوير، أو جنب الـ exe."""
import json
import sys
from pathlib import Path

import persona

FROZEN = getattr(sys, "frozen", False)
HERE = Path(sys.executable).resolve().parent if FROZEN else persona.ROOT / "data" / persona.ID
HERE.mkdir(parents=True, exist_ok=True)

ASSETS = persona.ASSETS  # characters/<الشخصية>/assets (جوه الـ exe أو جنب الكود)
DEFAULT_CONFIG = {"base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
                  "model": "gemini-3.5-flash-lite", "api_key": ""}


def load_config() -> dict:
    """اللي ناقص أو فاضي في config.json بياخد القيمة الافتراضية."""
    try:
        saved = json.loads((HERE / "config.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        saved = {}
    return {**DEFAULT_CONFIG, **{k: v.strip() if isinstance(v, str) else v
                                 for k, v in saved.items() if v}}
