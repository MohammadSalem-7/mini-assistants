"""واجهة التحديث: فحص هادي عند التشغيل، وإشعارات، وسؤال قبل التنزيل."""
import re

from PyQt6.QtCore import QThread, QTimer, pyqtSignal
from PyQt6.QtWidgets import QApplication

import extras
import logs
import update
from persona import _


class Job(QThread):
    done = pyqtSignal(object, object)  # (النتيجة, الخطأ)

    def __init__(self, job):
        super().__init__()
        self.job = job

    def run(self):
        try:
            self.done.emit(self.job(), None)
        except Exception as e:
            logs.log.warning("فشل التحديث", exc_info=True)
            self.done.emit(None, e)


class UpdateUI:
    """mixin لشباك المساعد."""
    update_job = None

    def auto_check_updates(self):
        if extras.settings()["auto_update"]:
            self.check_updates(manual=False)

    def check_updates(self, manual=True):
        if self.update_job and self.update_job.isRunning():
            return
        if manual:
            self.say(_("بدوّر على تحديثات…"), "bot")
        self.update_job = Job(update.check)
        self.update_job.done.connect(lambda info, err: self.checked(info, err, manual))
        self.update_job.start()

    def checked(self, info, err, manual):
        if err:
            if manual:
                self.say(_("معرفتش أوصل لمكان التحديثات: {0}", err), "bot")
            return
        seen = extras.settings()["seen_notices"]
        for notice in info["notices"]:
            if notice["id"] not in seen and notice["text"]:
                self.say("📣 " + notice["text"], "bot")
                self.show_panel_if_hidden()
        extras.set_setting("seen_notices", sorted({*seen, *(n["id"] for n in info["notices"])}))
        if not info["available"]:
            if manual:
                self.say(_("أنت على آخر إصدار ({0}) ✅", update.current()), "bot")
            return
        notes = f"\n{info['notes']}" if info["notes"] else ""
        if not update.FROZEN:
            self.say(_("فيه تحديث {0}، بس التحديث التلقائي بيشتغل من الـ exe بس.", info["version"]), "bot")
        elif self.confirm(_("فيه تحديث جديد {0} (عندك {1}).{2}\nأحدّث دلوقتي؟", info["version"], update.current(), notes)):
            self.say(_("بنزّل التحديث… ممكن ياخد شوية ⬇️"), "bot")
            self.update_job = Job(lambda: update.download(info))
            self.update_job.done.connect(self.downloaded)
            self.update_job.start()

    def downloaded(self, path, err):
        if err:
            self.say(_("فشل التحديث: {0}. نسختك القديمة سليمة.", err), "bot")
            return
        try:
            update.install(path)
        except OSError as e:
            self.say(_("فشل التبديل: {0}. نسختك القديمة سليمة.", e), "bot")
            return
        self.say(_("تم التحديث ✅ هفتح النسخة الجديدة…"), "bot")
        QTimer.singleShot(1200, QApplication.quit)

    def show_panel_if_hidden(self):
        if hasattr(self, "_show_panel"):
            self._show_panel(True)
