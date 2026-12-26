from persona import _
import persona
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (QCheckBox, QColorDialog, QDialog, QDialogButtonBox, QFormLayout,
                             QHeaderView, QLabel, QLineEdit, QPushButton, QTableWidget,
                             QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)

import extras
import update
import features
from brain import CONFIG
from paths import load_config


DARK = """
QDialog, QTabWidget::pane, QTabWidget QWidget { background: #100d17; color: #eee8ff; }
QLabel { background: transparent; }
QCheckBox { color: #eee8ff; background: transparent; spacing: 8px; }
QCheckBox::indicator { width: 14px; height: 14px; border: 1px solid #c9a24b;
                       border-radius: 3px; background: #07060b; }
QCheckBox::indicator:checked { background: #38e8ff; }
QComboBox, QComboBox QAbstractItemView { background: #07060b; color: #eee8ff;
                                         border: 1px solid #44375f; padding: 4px; }
QLineEdit, QTableWidget { background: #07060b; color: #eee8ff; border: 1px solid #44375f;
                          border-radius: 6px; padding: 4px; }
QPushButton, QHeaderView::section, QTabBar::tab { background: #221c2e; color: #eee8ff;
                                                  border: 1px solid #44375f; padding: 6px 12px; }
QTabBar::tab:selected { border-color: #c9a24b; }
"""


class Table(QWidget):
    def __init__(self, headers, rows):
        super().__init__()
        self.table = QTableWidget(0, len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        for row in rows:
            self.add(row)
        add = QPushButton("إضافة")
        add.clicked.connect(lambda: self.add([""] * len(headers)))
        remove = QPushButton(_("مسح السطر المحدد"))
        remove.clicked.connect(lambda: self.table.removeRow(self.table.currentRow()))
        box = QVBoxLayout(self)
        for w in (self.table, add, remove):
            box.addWidget(w)

    def add(self, values):
        r = self.table.rowCount()
        self.table.insertRow(r)
        for c, value in enumerate(values):
            self.table.setItem(r, c, QTableWidgetItem(str(value)))

    def rows(self):
        for r in range(self.table.rowCount()):
            cells = [self.table.item(r, c) for c in range(self.table.columnCount())]
            values = [c.text().strip() if c else "" for c in cells]
            if values[0]:
                yield values


def _number(text, default):
    return int(text) if text.isdigit() and int(text) > 0 else default


class Settings(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("إعدادات {name}"))
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.resize(560, 420)
        self.setStyleSheet(DARK)
        s = extras.settings()
        self.config = load_config()
        tabs = QTabWidget()

        general = QWidget()
        form = QFormLayout(general)
        self.name = QLineEdit(s["name"])
        self.city = QLineEdit(s["city"])
        self.briefing = QCheckBox()
        self.briefing.setChecked(s["briefing"])
        form.addRow("اسمك", self.name)
        form.addRow("مدينتك", self.city)
        form.addRow(_("صحصحة الصبح"), self.briefing)
        self.colors = {}
        for key, label in ((("glow", "لون العين"), ("trim", "لون الحواف"), ("hood", "لون الهودي"))
                           if persona.cfg.get("colors") else ()):
            button = QPushButton(s[key])
            button.clicked.connect(lambda _, k=key: self.pick(k))
            self.colors[key] = button
            self.paint(key, s[key])
            form.addRow(label, button)
        tabs.addTab(general, "عام")

        self.modes = Table(["الاسم", "يفتح (بفاصلة)", _("أغاني (اه/لا)"), "تركيز", "راحة"], [
            [n, ", ".join(m.get("open", [])), _("اه") if m.get("music") else "لا",
             m.get("focus", 25), m.get("break", 5)] for n, m in features.modes().items()])
        tabs.addTab(self.modes, "الأوضاع")
        self.projects = Table(["اسم المشروع", "المسار"], extras.projects().items())
        tabs.addTab(self.projects, "المشاريع")

        model = QWidget()
        form = QFormLayout(model)
        self.url = QLineEdit(self.config.get("base_url", ""))
        self.model = QLineEdit(self.config.get("model", ""))
        self.key = QLineEdit(self.config.get("api_key", ""))
        self.key.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow("العنوان", self.url)
        form.addRow("الموديل", self.model)
        form.addRow("المفتاح", self.key)
        tabs.addTab(model, "الذكاء")

        updates = QWidget()
        form = QFormLayout(updates)
        self.auto_update = QCheckBox()
        self.auto_update.setChecked(s["auto_update"])
        self.check_now = False
        check = QPushButton(_("تحقق من التحديثات الآن"))
        check.clicked.connect(self.request_check)
        form.addRow(_("الإصدار الحالي"), QLabel(update.current()))
        form.addRow(_("يتحقق لوحده عند التشغيل"), self.auto_update)
        form.addRow(check)
        tabs.addTab(updates, _("التحديثات"))

        access = QWidget()
        access_form = QFormLayout(access)
        self.media = QCheckBox()
        self.media.setChecked(s["media"])
        self.notifications = QCheckBox()
        self.notifications.setChecked(s["notifications"])
        self.notif_ignore = QLineEdit(s["notif_ignore"])
        access_form.addRow(_("يتحكم في المشغّل واليوتيوب"), self.media)
        access_form.addRow(_("يعرض إشعارات ويندوز"), self.notifications)
        access_form.addRow(_("تجاهل إشعارات (بفاصلة)"), self.notif_ignore)
        tabs.addTab(access, _("الصلاحيات"))

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save
                                   | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        box = QVBoxLayout(self)
        box.addWidget(tabs)
        box.addWidget(buttons)

    def request_check(self):
        self.check_now = True
        self.save()

    def paint(self, key, color):
        self.colors[key].setText(color)
        self.colors[key].setStyleSheet(f"border: 3px solid {color}; padding: 4px;")

    def pick(self, key):
        color = QColorDialog.getColor(QColor(self.colors[key].text()), self)
        if color.isValid():
            self.paint(key, color.name())

    def save(self):
        extras.write(extras.SETTINGS, {
            **extras.settings(), "name": self.name.text().strip() or _("{owner}"),
            "city": self.city.text().strip(), "briefing": self.briefing.isChecked(),
            "auto_update": self.auto_update.isChecked(), "media": self.media.isChecked(),
            "notifications": self.notifications.isChecked(),
            "notif_ignore": self.notif_ignore.text().strip(),
            **{k: b.text() for k, b in self.colors.items()}})
        extras.write(features.MODES, {
            name: {"open": [x.strip() for x in opens.replace("،", ",").split(",") if x.strip()],
                   "music": music in ("اه", "أه", "آه", "yes"),
                   "focus": _number(focus, 25), "break": _number(rest, 5)}
            for name, opens, music, focus, rest in self.modes.rows()})
        extras.write(extras.PROJECTS, {n: p.strip('"') for n, p in self.projects.rows()})
        extras.write(CONFIG, {**self.config, "base_url": self.url.text().strip(),
                              "model": self.model.text().strip(),
                              "api_key": self.key.text().strip()})
        self.accept()
