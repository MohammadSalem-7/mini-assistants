"""ملف الأخطاء <الشخصية>.log: ابعته لو حاجة وقعت."""
import logging
import sys
import threading
from logging.handlers import RotatingFileHandler

import persona
from paths import HERE

log = logging.getLogger(persona.ID)


def setup():
    handler = RotatingFileHandler(HERE / f"{persona.ID}.log", maxBytes=500_000, backupCount=1,
                                  encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.addHandler(handler)
    log.setLevel(logging.INFO)
    sys.excepthook = lambda *e: log.error("خطأ غير متوقع", exc_info=e)
    threading.excepthook = lambda a: log.error(
        "خطأ في thread", exc_info=(a.exc_type, a.exc_value, a.exc_traceback))
    log.info("بدأ التشغيل")
