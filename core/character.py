"""شخصية المساعد: روبوت أسود بهودي وشاشة فيها عين حورس. كلها مرسومة بالكود."""
import math
import time

from paths import ASSETS
import time

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import (QBrush, QColor, QPainter, QPainterPath, QPen, QPixmap,
                         QRadialGradient)
from PyQt6.QtWidgets import QWidget

GOLD = QColor("#c9a24b")
BODY = QColor("#15121c")
HOOD = QColor("#221c2e")
# لون العين حسب الحالة
GLOW = {
    "idle": QColor("#38e8ff"),
    "thinking": QColor("#b06bff"),
    "happy": QColor("#4dff9a"),
    "error": QColor("#ff4d6d"),
}


import persona

SKINS = {key: skin["label"] for key, skin in persona.cfg["skins"].items()}


def apply_theme(glow, trim, hood):
    for color, value in ((GLOW["idle"], glow), (GOLD, trim), (HOOD, hood)):
        new = QColor(value)
        if new.isValid():
            color.setRgb(new.red(), new.green(), new.blue())


class Character(QWidget):
    clicked = pyqtSignal()
    patted = pyqtSignal()
    dropped = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(150, 170)
        self.state = "idle"
        self._tick = 0
        self._press = None
        self._dragged = False
        self.dancing = False
        self.skin = persona.cfg["default_skin"]
        self.walking = self.watching = self.held = False
        self.direction = 1
        self._sprites = {}
        self._active = time.monotonic()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._animate)
        self._timer.start(40)

    def wake(self):
        self._active = time.monotonic()
        self.update()

    @property
    def sleeping(self):
        return (self.state == "idle" and not self.dancing
                and time.monotonic() - self._active > 600)

    def set_state(self, state, back_after_ms=0):
        self.state = state
        self.wake()
        self.update()
        if back_after_ms:
            QTimer.singleShot(back_after_ms, lambda: self.set_state("idle"))

    def _animate(self):
        self._tick += 1
        self.update()

    # ---------- الرسم ----------
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        glow = GLOW[self.state]
        sleeping = self.sleeping
        sprite = self._walk_frame() if self.walking else self._sprite(sleeping)
        if self.dancing:
            bob = -abs(math.sin(self._tick / 5)) * 7
        else:
            bob = math.sin(self._tick / (32 if sleeping else 14)) * 4

        # ظل
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 70))
        p.drawEllipse(QRectF(42 + bob / 2, 158, 66 - bob, 8))
        if self.dancing or sleeping:
            self._draw_floating(p, glow, "z" if sleeping else "♪")
        p.translate(0, bob)
        if self.dancing:
            p.translate(75, 150)
            p.rotate(math.sin(self._tick / 5) * 7)
            p.translate(-75, -150)
        if self.watching:
            font = p.font()
            font.setPixelSize(26)
            p.setFont(font)
        if sprite is not None:
            self._draw_sprite(p, sprite, glow, sleeping)
            self._draw_popcorn(p)
            return

        gold_pen = QPen(GOLD, 2)

        # الرجلين والإيدين والجسم
        p.setPen(gold_pen)
        p.setBrush(BODY)
        p.drawRoundedRect(QRectF(52, 132, 18, 22), 8, 8)
        p.drawRoundedRect(QRectF(80, 132, 18, 22), 8, 8)
        p.drawEllipse(QRectF(30, 104, 18, 28))
        p.drawEllipse(QRectF(102, 104, 18, 28))
        p.drawRoundedRect(QRectF(44, 94, 62, 46), 18, 18)

        # الهودي بطرف مدبب
        hood = QPainterPath(QPointF(75, 6))
        hood.cubicTo(100, 16, 138, 30, 132, 74)
        hood.cubicTo(130, 102, 104, 110, 75, 110)
        hood.cubicTo(46, 110, 20, 102, 18, 74)
        hood.cubicTo(12, 30, 50, 16, 75, 6)
        p.setBrush(HOOD)
        p.drawPath(hood)

        # الشاشة
        screen = QRectF(34, 36, 82, 60)
        p.setBrush(QColor("#07060b"))
        p.drawRoundedRect(screen, 24, 24)
        aura = QRadialGradient(screen.center(), 46)
        inner = QColor(glow)
        inner.setAlpha(75)
        aura.setColorAt(0, inner)
        aura.setColorAt(1, QColor(0, 0, 0, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(aura))
        p.drawRoundedRect(screen, 24, 24)

        self._draw_eye(p, glow)

        # جوهرة على الصدر
        gem = QPainterPath(QPointF(75, 114))
        for x, y in ((82, 122), (75, 132), (68, 122)):
            gem.lineTo(x, y)
        gem.closeSubpath()
        p.setPen(gold_pen)
        p.setBrush(glow)
        p.drawPath(gem)
        self._draw_popcorn(p)

    def _draw_eye(self, p, glow):
        pen = QPen(glow, 3.2)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)

        # الحاجب
        brow = QPainterPath(QPointF(50, 54))
        brow.quadTo(74, 40, 102, 52)
        p.drawPath(brow)

        smiling = self.state == "happy" or (self.dancing and self.state == "idle")
        if smiling or self.sleeping or self._tick % 110 < 5:
            lid = QPainterPath(QPointF(54, 66))
            lid.quadTo(74, 56 if smiling else 72, 96, 66)
            p.drawPath(lid)
        else:
            eye = QPainterPath(QPointF(52, 65))
            eye.quadTo(73, 49, 97, 63)
            eye.quadTo(74, 78, 52, 65)
            p.drawPath(eye)
            look = math.sin(self._tick / 5) * 7 if self.state == "thinking" else 0
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(glow)
            p.drawEllipse(QPointF(74 + look, 64), 6, 6)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)

        # خط عين حورس النازل والذيل الملفوف
        p.drawLine(QPointF(72, 75), QPointF(68, 89))
        tail = QPainterPath(QPointF(81, 73))
        tail.cubicTo(88, 86, 100, 92, 104, 83)
        tail.cubicTo(106, 77, 98, 76, 98, 81)
        p.drawPath(tail)

    def _image(self, name):
        if name not in self._sprites:
            self._sprites[name] = QPixmap(str(ASSETS / f"{name}.png"))
        return self._sprites[name]

    def _sprite(self, sleeping):
        if self.skin == "horus":
            return None
        closed = sleeping or self._tick % 100 < 5  # رمشة كل 4 ثواني تقريباً
        if persona.skin(self.skin).get("laugh_eyes_closed"):
            # صورته الأصلية ضاحك وعينه مقفولة، فبتظهر وهو مبسوط أو بيرمش
            laughing = self.state == "happy" or self.dancing
            name = self.skin if closed or laughing else f"{self.skin}_open"
        else:
            name = f"{self.skin}_blink" if closed else self.skin
        image = self._image(name)
        if image.isNull():
            image = self._image(self.skin)
        return None if image.isNull() else image  # لو الصورة ناقصة ارسم حورس

    def _walk_frame(self):
        if self.skin == "horus":
            return None
        image = self._image(f"{self.skin}_walk{1 + (self._tick // 7) % 2}")
        return None if image.isNull() else image

    def _draw_popcorn(self, p):
        if self.watching:
            font = p.font()
            font.setPixelSize(28)
            p.setFont(font)
            p.setPen(QColor("#ffffff"))
            p.drawText(QPointF(4, 158), "🍿")

    def _draw_sprite(self, p, image, glow, sleeping):
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        scale = min(132 / image.width(), 150 / image.height())
        w, h = image.width() * scale, image.height() * scale
        shake = math.sin(self._tick) * 4 if self.state == "error" else 0
        hop = -abs(math.sin(self._tick / 3)) * 8 if self.state == "happy" else 0
        if sleeping:
            p.setOpacity(0.7)
        # صورة البيبي وهو بيزحف وشه ناحية الشمال، والكبار ناحية اليمين
        native = persona.skin(self.skin).get("native", 1)
        if self.walking and self.direction != native:
            p.translate(150, 0)
            p.scale(-1, 1)
        p.drawPixmap(QRectF(75 - w / 2 + shake, 158 - h + hop, w, h), image, QRectF(image.rect()))
        p.setOpacity(1)
        if self.state == "thinking":
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(glow)
            for i in range(3):
                up = max(0, math.sin(self._tick / 4 - i)) * 4
                p.drawEllipse(QPointF(116 + i * 11, 18 - up), 3.5, 3.5)

    def _draw_floating(self, p, glow, symbol):
        for i, x in enumerate((6, 132)):
            phase = (self._tick / 60 + i / 2) % 1
            color = QColor(glow)
            color.setAlpha(int(255 * (1 - phase)))
            p.setPen(color)
            font = p.font()
            font.setPixelSize(14 + int(phase * 8))
            p.setFont(font)
            p.drawText(QPointF(x, 55 - phase * 40), symbol)

    # ---------- السحب والضغط ----------
    def mousePressEvent(self, e):
        self.wake()
        if e.button() == Qt.MouseButton.LeftButton:
            self._press = e.globalPosition().toPoint()
            self._origin = self.window().pos()
            self.held = True
            self._dragged = False

    def mouseMoveEvent(self, e):
        if self._press is None:
            return
        delta = e.globalPosition().toPoint() - self._press
        if delta.manhattanLength() > 5:
            self._dragged = True
            self.window().move(self._origin + delta)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.held = False
            if self._dragged:
                self.dropped.emit()
            elif e.position().y() < 75:
                self.patted.emit()
            else:
                self.clicked.emit()
            self._press = None
