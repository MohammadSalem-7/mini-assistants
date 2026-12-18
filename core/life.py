"""حياة الشخصية: المشي، الوقوع، الاستخبا، الكلام من نفسه، والتنبيهات."""
from persona import _
import persona
import random
import threading
import time

from PyQt6.QtCore import QObject, QPoint, Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import QApplication, QLabel

import extras
import system

LINES = [_("أنا هنا لو احتجتني 👋"), _("شغلك ماشي كويس؟"), _("لو عايز أغاني قولّي 🎵"),
         _("ما تنساش تحفظ شغلك 💾"), _("قعدت كتير، اتحرك شوية.")]
HEALTH = [_("💧 اشرب مية"), _("👀 بص بعيد 20 ثانية وريّح عينك")]


class Bubble(QLabel):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
                            | Qt.WindowType.WindowStaysOnTopHint
                            | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setStyleSheet("background: #100d17; color: #eee8ff; border: 1px solid #c9a24b;"
                           "padding: 8px 12px; font-size: 13px;")
        self.timer = QTimer(self, singleShot=True)
        self.timer.timeout.connect(self.hide)

    def pop(self, text, anchor: QPoint):
        self.setText(text)
        self.adjustSize()
        self.move(anchor.x() - self.width() // 2, anchor.y() - self.height())
        self.show()
        self.timer.start(5000)


class Life(QObject):
    net = pyqtSignal(bool)

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.bot = window.bot
        self.bubble = Bubble()
        self.direction = -1
        self.until = time.time() + 10
        self.walking = False
        self.fall_speed = 0
        self.falling = False
        self.hidden = False
        self.summoned = False
        self.movie = None
        self.was_online = True
        self.warned_battery = False
        self.yawned = None
        now = time.time()
        self.next_line = now + random.uniform(1200, 2400)
        self.next_health = now + 2700
        self.net.connect(self._net_changed)
        self.bot.dropped.connect(self.drop)
        for interval, slot in ((40, self.move), (1500, self.check_screen),
                               (30000, self.ambient), (15000, self.watch_movie)):
            timer = QTimer(self)
            timer.timeout.connect(slot)
            timer.start(interval)

    # ---------- الحركة ----------
    def area(self):
        screen = self.window.screen() or QApplication.primaryScreen()
        return screen.availableGeometry()

    def floor(self):
        return self.area().bottom() - self.window.height() + 1

    def drop(self):
        self.falling, self.fall_speed = True, 0

    def stop_walking(self):
        self.walking = self.bot.walking = False
        self.until = time.time() + random.uniform(8, 25)

    def move(self):
        w = self.window
        if self.hidden or self.bot.held:
            self.falling = False
            return
        if self.falling:
            self.fall_speed += 2
            y = min(self.floor(), w.y() + self.fall_speed)
            w.move(w.x(), y)
            if y >= self.floor():
                self.falling = False
                self.bot.set_state("happy", back_after_ms=900)
            return
        busy = (w.panel.isVisible() or self.bot.sleeping or self.bot.dancing or self.movie
                or self.bot.state != "idle" or not extras.settings()["walk"]
                or not persona.skin(self.bot.skin).get("step"))  # اللي ليه خطوة بس بيتحرك
        if busy:
            if self.walking:
                self.stop_walking()
            return
        if time.time() > self.until:
            if self.walking:
                self.stop_walking()
            else:
                self.walking = self.bot.walking = True
                self.direction = random.choice((-1, 1))
                self.until = time.time() + random.uniform(3, 9)
        if self.walking:
            area = self.area()
            step = persona.skin(self.bot.skin)["step"]
            x = w.x() + step * self.direction
            left, right = area.left(), area.right() - w.width() + 1
            if not left <= x <= right:
                self.direction *= -1
                x = max(left, min(right, x))
            self.bot.direction = self.direction
            w.move(x, self.floor())

    # ---------- الشاشة الكاملة ----------
    def check_screen(self):
        full = system.fullscreen(int(self.window.winId()))
        if not full:
            self.summoned = False
        if full and not self.hidden and not self.summoned:
            self.hidden = True
            self.bubble.hide()
            self.window.hide()
        elif not full and self.hidden:
            self.hidden = False
            self.window.show()

    def appear(self):
        """لما تناديه بالاختصار يظهر حتى فوق الشاشة الكاملة."""
        self.hidden, self.summoned = False, True
        self.window.show()

    # ---------- الكلام من نفسه ----------
    def tell(self, text):
        if self.hidden:
            return
        self.bot.wake()
        head = self.bot.mapToGlobal(QPoint(self.bot.width() // 2, 0))
        self.bubble.pop(text, head)

    def ambient(self):
        s, now = extras.settings(), time.time()
        clock = extras.now()
        power = system.battery()
        if power and power[0] <= 20 and not power[1]:
            if not self.warned_battery:
                self.warned_battery = True
                self.tell(f"🔋 البطارية {power[0]}%، وصل الشاحن")
        else:
            self.warned_battery = False
        threading.Thread(target=lambda: self.net.emit(system.online()), daemon=True).start()
        if s["health"] and now > self.next_health:
            self.next_health = now + 2700
            self.tell(random.choice(HEALTH))
        if s["chatter"] and 1 <= clock.hour < 5 and self.yawned != clock.date():
            self.yawned = clock.date()
            self.tell(_("هاااه 🥱 الوقت اتأخر، مش هتنام؟"))
        elif s["chatter"] and now > self.next_line:
            self.next_line = now + random.uniform(1200, 2400)
            self.tell(random.choice(LINES))

    def _net_changed(self, online):
        if online != self.was_online:
            self.was_online = online
            self.tell(_("✅ النت رجع") if online else _("📡 النت قطع"))

    # ---------- وقت الفيلم ----------
    def start_movie(self, path):
        self.stop_walking()
        self.movie = {"path": path, "seen": False, "since": time.time()}
        self.bot.watching = True
        area = self.area()
        self.window.move(area.right() - self.window.width() - 10, self.floor())
        saved = extras.watched().get(path, {}).get("position", 0)
        if saved > 60:
            self.tell(_("هحاول أرجعك للدقيقة {0}", int(saved // 60)))
            QTimer.singleShot(5000, lambda: system.player_seek(saved))

    def end_movie(self):
        self.movie = None
        self.bot.watching = False

    def watch_movie(self):
        if not self.movie:
            return
        state = system.player_position()
        age = time.time() - self.movie["since"]
        if state:
            self.movie["seen"] = True
            position, end = state
            if age > 20 and position > 30:  # قرب الآخر = خلصته
                extras.set_watched(self.movie["path"],
                                   0 if end and position > end * 0.95 else position)
        elif self.movie["seen"] or age > 3 * 3600:
            self.end_movie()
