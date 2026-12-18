"""أوامر محتاجة الواجهة: تأكيد، ميكروفون، سكرين شوت، ملفات مرمية عليه."""
from persona import _
import base64
import re
from pathlib import Path

from PyQt6.QtCore import QBuffer, QIODevice, Qt, QTimer
from PyQt6.QtWidgets import QApplication, QMessageBox

import extras
import power
import system
from brain import words
from logs import log

IMAGES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
SECRET = re.compile(r"(?i)(^\.env|config\.json|password|\.pem$|\.key$|id_rsa)")
TOGGLES = [
    (r"(?:اقعد|اقف مكانك|متتمشاش)", "walk", False, _("ماشي، هقعد مكاني.")),
    (r"(?:اتمشي|امشي|قوم)", "walk", True, _("يلا بينا 🚶")),
    (r"(?:اسكت|متتكلمش)", "chatter", False, _("تمام، مش هتكلم من نفسي 🤐")),
    (r"(?:اتكلم تاني|اتكلم)", "chatter", True, _("رجعت أتكلم 😄")),
    (r"(?:اتكلم بصوت|رد بصوت)", "speak", True, _("هرد بصوت 🔊")),
    (r"(?:متتكلمش بصوت|بلاش صوت)", "speak", False, _("هرد كتابة بس.")),
    (r"(?:فكرني بالميه|تذكير الميه)", "health", True, _("هفكرك كل 45 دقيقة 💧")),
    (r"(?:بطل تذكير الميه|متفكرنيش بالميه)", "health", False, _("قفلت التذكير.")),
]


class Actions:
    """mixin لشباك المساعد."""

    def front(self, dialog):
        """أي شباك يطلع في نص الشاشة وقدام الشخصية."""
        dialog.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        self.life.bubble.hide()

        def lift():
            area = self.screen().availableGeometry()
            dialog.move(area.center() - dialog.rect().center())
            dialog.raise_()
            dialog.activateWindow()

        QTimer.singleShot(0, lift)
        return dialog.exec()

    def confirm(self, question) -> bool:
        box = QMessageBox(QMessageBox.Icon.Question, _("{name}"), question,
                          QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, self)
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.button(QMessageBox.StandardButton.Yes).setText(_("أيوه"))
        box.button(QMessageBox.StandardButton.No).setText("لأ")
        box.setDefaultButton(QMessageBox.StandardButton.No)
        return self.front(box) == QMessageBox.StandardButton.Yes

    def gui_command(self, text) -> bool:
        t = words(text)
        for pattern, key, value, answer in TOGGLES:
            if re.fullmatch(pattern, t):
                extras.set_setting(key, value)
                self.say(answer, "bot")
                return True
        if re.fullmatch(r"(?:(?:تحقق من|شوف|دور علي) )?(?:ال)?تحديث(?:ات)?(?: جديد)?|(?:فيه|في) تحديث(?:ات)?(?: جديد)?|حدث(?: نفسك)?", t):
            self.check_updates()
            return True
        asked = power.parse(t)
        if asked:
            self.ask_shutdown(*asked)
        elif re.fullmatch(r"(?:بص|شوف) (?:علي|ع) (?:ال)?شاشه|(?:اشرح|شوف) (?:ال)?شاشه", t):
            self.look_at_screen()
        elif re.fullmatch(r"رتب (?:ال)?(?:تنزيلات|داونلود|downloads)", t):
            self.organize()
        elif re.fullmatch(r"رجع (?:ال)?تنزيلات", t):
            self.say(system.undo_downloads(), "bot")
        elif re.fullmatch(r"(?:وقف|كمل) (?:ال)?(?:فيلم|فيديو)", t):
            self.say(system.media_key("pause" if t.startswith("وقف") else "resume"), "bot")
        elif re.fullmatch(r"خلصت (?:ال)?فيلم", t):
            self.life.end_movie()
            self.say(_("نورت السينما 🍿"), "bot")
        else:
            return False
        return True

    def ask_shutdown(self, action, when):
        if action == "cancel":
            return self.say(system.cancel_shutdown(), "bot")
        restart = action == "restart"
        if "فيلم" in when:
            state = system.player_position()
            if not state or state[1] <= state[0]:
                return self.say(_("مش عارف الفيلم فاضله قد إيه. قول «اقفل الجهاز بعد ساعه ونص»."), "bot")
            seconds = int(state[1] - state[0]) + 120
        else:
            seconds = power.delay(when, extras.now())
        if seconds is None:
            return self.say(_("قولّي بعد قد إيه، مثلاً «اقفل الجهاز بعد ساعه»."), "bot")
        hours, minutes = divmod(round(seconds / 60), 60)
        timing = _("دلوقتي") if not seconds else "بعد " + " و".join(
            part for part in (f"{hours} ساعة" if hours else "",
                              f"{minutes} دقيقة" if minutes else "") if part)
        verb = "أعمل ريستارت" if restart else _("أقفل الجهاز")
        warning = _("\nاحفظ شغلك الأول، البرامج هتتقفل.") if seconds else ""
        if self.confirm(f"{verb} {timing}؟{warning}"):
            self.say(system.shutdown(seconds, restart), "bot")
        else:
            self.say(_("تمام، مش هقفل حاجة."), "bot")

    def organize(self):
        if not extras.settings()["files"]:
            self.say(_("مش معايا صلاحية للملفات. فعّلها من «اسألني من الأول»."), "bot")
            return
        moves = system.plan_downloads()
        if not moves:
            self.say(_("التنزيلات مترتبة، مفيش حاجة أنقلها."), "bot")
            return
        preview = "\n".join(f"{s.name} ← {t.parent.name}" for s, t in moves[:12])
        if self.confirm(_("هنقل {0} ملف:\n{1}\n…\nأنفذ؟", len(moves), preview)):
            self.say(system.apply_moves(moves), "bot")

    # ---------- اللي بيتبعت للموديل ----------
    def look_at_screen(self):
        if not self.confirm(_("هاخد صورة للشاشة وأبعتها لجوجل عشان أشرحها. متأكد إن مفيش باسوردات ظاهرة؟")):
            return
        self.hide()

        def grab():
            shot = QApplication.primaryScreen().grabWindow(0)
            self.show()
            if shot.width() > 1600:
                shot = shot.scaledToWidth(1600, Qt.TransformationMode.SmoothTransformation)
            buffer = QBuffer()
            buffer.open(QIODevice.OpenModeFlag.WriteOnly)
            shot.save(buffer, "PNG")
            self.send_image(bytes(buffer.data()), "image/png",
                            _("اشرح اللي على الشاشة، ولو فيه خطأ قول سببه وحله"))

        QTimer.singleShot(350, grab)

    def send_image(self, data, mime, question):
        url = f"data:{mime};base64,{base64.b64encode(data).decode()}"
        content = [{"type": "text", "text": question},
                   {"type": "image_url", "image_url": {"url": url}}]
        self.run_job(lambda: self.brain.ask_about(content))

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        paths = [Path(u.toLocalFile()) for u in event.mimeData().urls() if u.isLocalFile()]
        if paths:
            # نأجلها عشان رسالة التأكيد ما توقفش السحب
            QTimer.singleShot(0, lambda: self.read_dropped(paths[0]))

    def read_dropped(self, path):
        self._show_panel(True)
        if self.worker and self.worker.isRunning():
            return self.say(_("لسه بخلص الطلب اللي قبله."), "bot")
        try:
            if not path.is_file() or SECRET.search(path.name):
                return self.say(_("الملف ده مش هقراه (فولدر أو ملف ممكن يكون فيه أسرار)."), "bot")
            mime = IMAGES.get(path.suffix.lower())
            limit = 4_000_000 if mime else 200_000
            if path.stat().st_size > limit:
                return self.say(_("الملف كبير عليا."), "bot")
            data = path.read_bytes()
            text = None if mime else data.decode("utf-8-sig")
        except (OSError, UnicodeDecodeError):
            log.warning("ملف مش مقروء: %s", path, exc_info=True)
            return self.say(_("بعرف أقرا الصور وملفات النص والكود بس."), "bot")
        if not self.confirm(f"أبعت «{path.name}» لجوجل عشان أشرحه؟"):
            return
        self.say(f"📎 {path.name}", "me")
        if mime:
            self.send_image(data, mime, _("اشرح الصورة دي"))
        else:
            self.run_job(lambda: self.brain.explain("اشرح" if path.suffix in (".py", ".js", ".log")
                                                    else "لخص", text))

    # ---------- الصوت ----------
    def toggle_mic(self):
        if self.recorder.recording:
            self.mic_timer.stop()
            audio = self.recorder.stop()
            self.mic.setText("🎤")
            self.music.output.setMuted(False)
            if not audio:
                return self.say(_("مسمعتش حاجة."), "bot")
            if self.worker and self.worker.isRunning():
                return self.say(_("استنى أخلص اللي في إيدي."), "bot")
            self.bot.set_state("thinking")
            from assistant import Worker
            self.worker = Worker(lambda: self.brain.transcribe(audio))
            self.worker.done.connect(self.heard)
            self.worker.start()
        elif self.recorder.start():
            self.mic.setText("⏹")
            self.music.output.setMuted(True)  # عشان الأغنية متتسجلش
            self.mic_timer.start(30000)
        else:
            self.say(_("مش لاقي ميكروفون."), "bot")

    def heard(self, text):
        self.bot.set_state("idle")
        if text.startswith("!"):
            return self.say(text[1:], "bot")
        # نستنى الـ thread يقفل قبل ما نبدأ غيره
        self.worker.wait()
        self.voice_turn = True
        self.entry.setText(text)
        self.send()
