from persona import _
import persona
import sys

from PyQt6.QtCore import Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QAction, QKeySequence, QShortcut
from PyQt6.QtMultimedia import QMediaPlayer
from PyQt6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                             QScrollArea, QVBoxLayout, QWidget)

import extras
import logs
from actions import Actions
from life import Life
from update_ui import UpdateUI
import update
from notifications import Watcher
from voice import Chirp, Recorder, Speaker
import features
import library
import tools
from brain import Brain
from character import SKINS, Character, apply_theme
from music import Music
from onboarding import Onboarding
from settings_ui import Settings

STYLE = """
#panel { background: #100d17; border: 1px solid #c9a24b; border-radius: 14px; }
QScrollArea, #view, #log { background: transparent; border: none; }
QLabel { color: #eee8ff; font-family: 'Cairo', 'Segoe UI'; font-size: 13px;
         padding: 6px 10px; border-radius: 10px; }
QLabel#me { background: #33254f; }
QLabel#bot { background: #1b1626; }
QLineEdit { background: #07060b; color: #eee8ff; border: 1px solid #38e8ff;
            border-radius: 10px; padding: 8px; font-family: 'Cairo', 'Segoe UI'; }
"""


class Worker(QThread):
    done = pyqtSignal(str)

    def __init__(self, job):
        super().__init__()
        self.job = job

    def run(self):
        try:
            self.done.emit(self.job())
        except Exception as e:
            logs.log.error("فشل الطلب", exc_info=True)
            self.done.emit(_("حصل خطأ: {0}", e))


class Assistant(Actions, UpdateUI, QWidget):
    movie_opened = pyqtSignal(str)
    command_requested = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.music = Music()
        self.brain = Brain(self.music)
        self.worker = None
        self.scanner = None
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint
                            | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setStyleSheet(STYLE)

        self.panel = QFrame(objectName="panel")
        self.panel.setFixedSize(320, 360)
        log = QWidget(objectName="log")
        self.messages = QVBoxLayout(log)
        self.messages.addStretch()
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setWidget(log)
        self.scroll.viewport().setObjectName("view")
        bar = self.scroll.verticalScrollBar()
        bar.rangeChanged.connect(lambda _, top: bar.setValue(top))
        self.entry = QLineEdit(placeholderText="اكتب هنا…")
        self.entry.returnPressed.connect(self.send)
        inside = QVBoxLayout(self.panel)
        inside.addWidget(self.scroll)
        self.mic = QPushButton("🎤")
        self.mic.setFixedWidth(40)
        self.mic.setToolTip(_("دوس واتكلم، ودوس تاني لما تخلص"))
        self.mic.clicked.connect(self.toggle_mic)
        typing = QHBoxLayout()
        typing.addWidget(self.entry)
        typing.addWidget(self.mic)
        inside.addLayout(typing)

        self.bot = Character()
        self.bot.clicked.connect(self.toggle)
        layout = QVBoxLayout(self)
        layout.addWidget(self.panel)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(self.bot)
        layout.addLayout(row)

        startup = QAction("تشغيل مع ويندوز", self, checkable=True)
        startup.setChecked(features.startup_enabled())
        startup.triggered.connect(lambda on: self.say(features.set_startup(on), "bot"))
        self.bot.addAction(startup)
        QShortcut(QKeySequence("Esc"), self).activated.connect(lambda: self._show_panel(False))
        self.music.player.playbackStateChanged.connect(self.dance)
        self.entry.textEdited.connect(lambda _: self.bot.wake())

        prefs = QAction("الإعدادات", self)
        prefs.triggered.connect(self.open_settings)
        self.bot.addAction(prefs)

        upd = QAction(_("تحقق من التحديثات"), self)
        upd.triggered.connect(lambda: self.check_updates())
        self.bot.addAction(upd)

        again = QAction("اسألني من الأول", self)
        again.triggered.connect(self.onboard)
        self.bot.addAction(again)

        for key, label in (SKINS.items() if len(SKINS) > 1 else ()):
            look = QAction(f"الشكل: {label}", self)
            look.triggered.connect(lambda _, k=key: self.set_skin(k))
            self.bot.addAction(look)
        rescan = QAction("افحص الجهاز", self)
        rescan.triggered.connect(self.start_scan)
        self.bot.addAction(rescan)

        quit_action = QAction("إغلاق", self)
        quit_action.triggered.connect(QApplication.quit)
        self.bot.addAction(quit_action)
        self.bot.setContextMenuPolicy(Qt.ContextMenuPolicy.ActionsContextMenu)

        self.panel.hide()
        self.adjustSize()
        screen = QApplication.primaryScreen().availableGeometry()
        self.move(screen.right() - self.width() - 10, screen.bottom() - self.height() - 10)

        self.music.now.connect(lambda text: self.say(text, "bot"))
        self.clock = QTimer(self)
        self.clock.timeout.connect(self.check_reminders)
        self.clock.start(5000)
        self.setAcceptDrops(True)
        self.recorder, self.speaker, self.chirp = Recorder(), Speaker(), Chirp()
        self.voice_turn = False
        self.mic_timer = QTimer(self, singleShot=True)
        self.mic_timer.timeout.connect(self.toggle_mic)
        self.life = Life(self)
        self.bot.patted.connect(self.pat)
        self.movie_opened.connect(self.life.start_movie)
        self.brain.picker.on_movie = self.movie_opened.emit
        self.command_requested.connect(self.run_requested)
        self.brain.on_command = self.command_requested.emit
        self.load_theme()
        self.say(_("أهلاً {0}، أنا {name}. تحب أعمل إيه؟", extras.settings()['name']), "bot")
        QTimer.singleShot(800, self.first_run)

    def first_run(self):
        if not extras.settings()["setup_done"]:
            self.onboard()
            return
        QTimer.singleShot(6000, self.auto_check_updates)
        self.apply_notifications()
        self.morning()
        if extras.settings()["files"] and not library.load():
            self.start_scan()

    def start_scan(self):
        if self.scanner and self.scanner.isRunning():
            return
        self.say(_("بفحص الجهاز، ممكن ياخد شوية… تقدر تكمل كلام عادي 🔍"), "bot")
        self.scanner = Worker(library.scan)
        self.scanner.done.connect(lambda text: self.say(text, "bot"))
        self.scanner.start()

    def set_skin(self, key):
        extras.set_setting("skin", key)
        self.load_theme()
        self.bot.wake()

    def pat(self):
        self.bot.set_state("happy", back_after_ms=1500)
        self.chirp.play()

    def dance(self, state):
        self.bot.dancing = state == QMediaPlayer.PlaybackState.PlayingState
        self.bot.wake()

    def summon(self):
        if self.panel.isVisible() and self.isActiveWindow():
            self._show_panel(False)
            return
        self.bot.wake()
        self.life.appear()
        self._show_panel(True)
        self.raise_()
        self.activateWindow()
        self.entry.setFocus()

    def toggle(self):
        self._show_panel(not self.panel.isVisible())

    def _show_panel(self, show):
        if show == self.panel.isVisible():
            return
        corner = self.geometry().bottomRight()
        self.panel.setVisible(show)
        self.layout().activate()
        self.resize(self.sizeHint())
        left = self.screen().availableGeometry().left()
        self.move(max(left, corner.x() - self.width() + 1), corner.y() - self.height() + 1)
        if show:
            self.activateWindow()
            self.entry.setFocus()

    def say(self, text, who):
        label = QLabel(text, objectName=who)
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setWordWrap(True)
        label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.messages.addWidget(label)

    def send(self):
        text = self.entry.text().strip()
        if not text or (self.worker and self.worker.isRunning()):
            return
        self.entry.clear()
        self.say(text, "me")
        if self.route_gui(text):
            self.voice_turn = False
            return
        action = self.brain.clip_action(text)
        if action and not extras.settings()["clipboard"]:
            self.say(_("مش معايا صلاحية أشوف المنسوخ. فعّلها من «اسألني من الأول»."), "bot")
        elif action:
            clip = QApplication.clipboard().text()
            self.run_job(lambda: self.brain.explain(action, clip))
        else:
            self.run_job(lambda: self.brain.reply(text))

    def route_gui(self, text) -> bool:
        if text in ("الإعدادات", "الاعدادات", "settings"):
            self.open_settings()
        elif text in ("غير شكلك", "غيري شكلك", "غير الشكل"):
            keys = list(SKINS)
            self.set_skin(keys[(keys.index(self.bot.skin) + 1) % len(keys)])
            self.say(_("الشكل دلوقتي: {0}", SKINS[self.bot.skin]), "bot")
        elif text in ("افحص الجهاز", "افحص الملفات", "scan"):
            self.start_scan()
        elif text in ("اسألني من الأول", "اسالني من الاول", "setup"):
            self.onboard()
        else:
            return self.gui_command(text)
        return True

    def run_requested(self, command):
        if not self.route_gui(command):
            self.say(_("مش عارف أعمل دي لسه."), "bot")

    def run_job(self, job):
        self.bot.set_state("thinking")
        self.worker = Worker(job)
        self.worker.done.connect(self.answer)
        self.worker.start()

    def onboard(self):
        if self.front(Onboarding(self.music, self)):
            self.brain.reload()
            self.say(f"تمام يا {extras.settings()['name']}، أنا جاهز ✅", "bot")
            QTimer.singleShot(4000, self.auto_check_updates)
            self.apply_notifications()
            self.morning()
            if extras.settings()["files"]:
                self.start_scan()

    def apply_notifications(self):
        watcher = getattr(self, "watcher", None)
        wanted = extras.settings()["notifications"]
        if watcher and watcher.isRunning():
            if wanted:
                return
            watcher.stop()
            return
        if not wanted:
            return
        self.watcher = Watcher()
        self.watcher.found.connect(self.on_notification)
        self.watcher.problem.connect(self.on_notification_problem)
        self.watcher.start()
        QApplication.instance().aboutToQuit.connect(self.stop_watcher)

    def stop_watcher(self):
        watcher = getattr(self, "watcher", None)
        if watcher:
            watcher.stop()
            watcher.wait(4000)

    def on_notification(self, app, text):
        line = f"📩 {app}: {text}"
        self.say(line, "bot")
        self.life.tell(line)

    def on_notification_problem(self, kind):
        if kind == "denied":
            self.say(_("ويندوز رافض يدّيني صلاحية قراءة الإشعارات. فعّلها من إعدادات ويندوز > الخصوصية > الإشعارات."), "bot")

    def open_settings(self):
        dialog = Settings(self)
        if self.front(dialog):
            self.brain.reload()
            self.load_theme()
            self.say("حفظت الإعدادات ✅", "bot")
            self.apply_notifications()
            if dialog.check_now:
                self.check_updates()

    def load_theme(self):
        s = extras.settings()
        apply_theme(s["glow"], s["trim"], s["hood"])
        self.bot.skin = s["skin"] if s["skin"] in SKINS else persona.cfg["default_skin"]
        self.bot.update()

    def morning(self):
        if extras.settings()["setup_done"] and extras.briefing_due() and not (self.worker and self.worker.isRunning()):
            self._show_panel(True)
            self.run_job(extras.briefing)

    def answer(self, text):
        self.say(text, "bot")
        if self.voice_turn or extras.settings()["speak"]:
            if not self.speaker.say(text) and self.voice_turn:
                logs.log.info("مفيش صوت عربي متسطب في ويندوز")
        self.voice_turn = False
        self.brain.save_history()
        failed = text.startswith((_("ملقتش"), "مش عارف", "الموديل رفض", _("حصل خطأ")))
        self.bot.set_state("error" if failed else "happy", back_after_ms=1800)

    def check_reminders(self):
        self.morning()
        phase = self.brain.pomodoro.tick()
        for text in tools.due_reminders() + ([phase] if phase else []):
            self._show_panel(True)
            self.say(f"⏰ {text}", "bot")
            QApplication.beep()
            self.bot.set_state("happy", back_after_ms=4000)


def main():
    logs.setup()
    update.cleanup()
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    window = Assistant()
    window.show()
    hotkey = features.Hotkey(window.summon)
    app.installNativeEventFilter(hotkey)
    if sys.platform == "win32" and not hotkey.ok:
        window.say(_("اختصار {hotkey} محجوز لبرنامج تاني."), "bot")
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
