import persona

from PyQt6.QtCore import QThread, QTimer, pyqtSignal
from PyQt6.QtWidgets import QApplication

import extras
import logs
import update
from persona import _


class Job(QThread):
    done = pyqtSignal(object, object)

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
    update_job = None

    def auto_check_updates(self):
        if extras.settings()["auto_update"]:
            self.check_updates(manual=False)

    def check_updates(self, manual=True):
        if self.update_job and self.update_job.isRunning():
            return
        if manual:
            self.notify(_("بدوّر على تحديثات…"))
        self.update_job = Job(update.check)
        self.update_job.done.connect(lambda info, err: self.checked(info, err, manual))
        self.update_job.start()

    def checked(self, info, err, manual):
        if err:
            if manual:
                self.notify(_("معرفتش أوصل لمكان التحديثات: {0}", err))
            return
        seen = extras.settings()["seen_notices"]
        for notice in info["notices"]:
            text = notice["text"]
            if isinstance(text, dict):
                text = text.get(persona.ID) or text.get("default", "")
            if notice["id"] not in seen and text:
                self.notify("📣 " + text)
        extras.set_setting("seen_notices", sorted({*seen, *(n["id"] for n in info["notices"])}))
        if not info["available"]:
            if manual:
                self.notify(_("أنت على آخر إصدار ({0}) ✅", update.current()))
            return
        notes = f"\n{info['notes']}" if info["notes"] else ""
        if not update.FROZEN:
            self.notify(_("فيه تحديث {0}، بس التحديث التلقائي بيشتغل من الـ exe بس.", info["version"]))
        elif self.confirm(_("فيه تحديث جديد {0} (عندك {1}).{2}\nأحدّث دلوقتي؟", info["version"], update.current(), notes)):
            self.notify(_("بنزّل التحديث… ممكن ياخد شوية ⬇️"))
            self.update_job = Job(lambda: update.download(info))
            self.update_job.done.connect(self.downloaded)
            self.update_job.start()

    def downloaded(self, path, err):
        if err:
            self.notify(_("فشل التحديث: {0}. نسختك القديمة سليمة.", err))
            return
        try:
            update.install(path)
        except OSError as e:
            self.notify(_("فشل التبديل: {0}. نسختك القديمة سليمة.", e))
            return
        self.notify(_("تم التحديث ✅ هفتح النسخة الجديدة…"))
        QTimer.singleShot(1200, QApplication.quit)

    def notify(self, text):
        self.say(text, "bot")
        self.life.tell(text)
