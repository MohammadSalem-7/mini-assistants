import asyncio
import logging
import sys

from PyQt6.QtCore import QThread, pyqtSignal

import extras
import persona

log = logging.getLogger(persona.ID)
INTERVAL = 3


def describe(item):
    app = item.app_info.display_info.display_name
    binding = item.notification.visual.get_binding("ToastGeneric")
    texts = [t.text.strip() for t in binding.get_text_elements() if t.text.strip()] if binding else []
    if not texts:
        return app, ""
    body = " ".join(" ".join(texts[1:]).split())
    text = texts[0] + (": " + body if body else "")
    return app, text[:160]


def ignored(app: str) -> bool:
    words = [w.strip().lower() for w in extras.settings()["notif_ignore"].replace("،", ",").split(",") if w.strip()]
    return any(w in app.lower() for w in words)


class Watcher(QThread):
    found = pyqtSignal(str, str)
    problem = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.active = True

    def stop(self):
        self.active = False

    def run(self):
        if sys.platform != "win32":
            return
        try:
            from winrt.windows.ui.notifications import NotificationKinds
            from winrt.windows.ui.notifications.management import (
                UserNotificationListener, UserNotificationListenerAccessStatus)
        except ImportError:
            self.problem.emit("missing")
            return

        async def watch():
            listener = UserNotificationListener.current
            if await listener.request_access_async() != UserNotificationListenerAccessStatus.ALLOWED:
                self.problem.emit("denied")
                return
            seen = None
            while self.active:
                items = await listener.get_notifications_async(NotificationKinds.TOAST)
                current = {item.id for item in items}
                if seen is not None:
                    for item in items:
                        if item.id in seen:
                            continue
                        try:
                            app, text = describe(item)
                        except Exception:
                            log.warning("معرفتش أقرا إشعار", exc_info=True)
                            continue
                        if text and not ignored(app):
                            self.found.emit(app, text)
                seen = current
                await asyncio.sleep(INTERVAL)

        try:
            asyncio.run(watch())
        except Exception:
            log.warning("مراقبة الإشعارات وقفت", exc_info=True)
            self.problem.emit("error")
