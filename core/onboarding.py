from persona import _
import os

from PyQt6.QtCore import QTimeZone, Qt
from PyQt6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog,
                             QFormLayout, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
                             QPushButton, QVBoxLayout)

import extras
import features
import library
from brain import CONFIG
from character import SKINS
from paths import load_config
from settings_ui import DARK

PERMISSIONS = [
    ("clipboard", _("يقرا المنسوخ لما أقوله «اشرح ده» (وبيتبعت للموديل)")),
    ("files", "يفحص ملفاتي (ألعاب وأغاني وأفلام وصور) ويفتحها"),
    ("share_memory", _("يبعت للموديل اسمي والحاجات اللي بفتكرها له")),
    ("media", _("يتحكم في المشغّل (سبوتيفاي واليوتيوب) ويشغّل من اليوتيوب")),
    ("notifications", _("يعرضلي إشعارات ويندوز (زي الواتساب) فوقه")),
]


class Onboarding(QDialog):
    def __init__(self, music, parent=None):
        super().__init__(parent)
        self.music = music
        self.setWindowTitle(_("أهلاً، أنا {name}"))
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setStyleSheet(DARK)
        self.setMinimumWidth(520)
        s = extras.settings()
        self.config = load_config()

        self.name = QLineEdit(s["name"])
        self.city = QLineEdit(s["city"], placeholderText="مثلاً: القاهرة")
        self.zone = QComboBox()
        self.zone.addItems(sorted(bytes(z).decode() for z in QTimeZone.availableTimeZoneIds()))
        self.zone.setCurrentText(s["timezone"] or bytes(QTimeZone.systemTimeZoneId()).decode())
        self.folder = QLineEdit(music.data["folder"], placeholderText="اختياري")
        browse = QPushButton("اختار…")
        browse.clicked.connect(self.browse)
        folder_row = QHBoxLayout()
        folder_row.addWidget(self.folder)
        folder_row.addWidget(browse)
        self.key = QLineEdit(self.config.get("api_key", ""), placeholderText="اختياري")
        self.key.setEchoMode(QLineEdit.EchoMode.Password)

        self.roots = QLineEdit(";".join(s["roots"] or library.roots()))
        self.skin = QComboBox()
        for key, label in SKINS.items():
            self.skin.addItem(label, key)
        self.skin.setCurrentIndex(max(0, self.skin.findData(s["skin"])))

        form = QFormLayout()
        form.addRow("اسمك", self.name)
        form.addRow("مدينتك (للطقس)", self.city)
        form.addRow("التايم زون", self.zone)
        form.addRow("فولدر الأغاني", folder_row)
        form.addRow(_("يفحص فين (بفاصلة ;)"), self.roots)
        if len(SKINS) > 1:
            form.addRow("شكلي", self.skin)
        form.addRow("مفتاح Gemini", self.key)

        box = QVBoxLayout(self)
        box.addLayout(form)
        box.addWidget(QLabel("الصلاحيات:"))
        self.checks = {}
        for key, label in PERMISSIONS:
            self.checks[key] = QCheckBox(label)
            self.checks[key].setChecked(s[key])
            box.addWidget(self.checks[key])
        self.checks["briefing"] = QCheckBox(_("يصحصحني أول مرة كل يوم"))
        self.checks["briefing"].setChecked(s["briefing"])
        box.addWidget(self.checks["briefing"])
        self.startup = QCheckBox(_("يشتغل مع بداية ويندوز"))
        self.startup.setChecked(features.startup_enabled())
        box.addWidget(self.startup)

        buttons = QDialogButtonBox()
        buttons.addButton(_("يلا نبدأ"), QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton("بعدين", QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        box.addWidget(buttons)

    def browse(self):
        path = QFileDialog.getExistingDirectory(self, "فولدر الأغاني", self.folder.text())
        if path:
            self.folder.setText(path)

    def save(self):
        folder = self.folder.text().strip().strip('"')
        if folder and not os.path.isdir(folder):
            QMessageBox.warning(self, "فولدر الأغاني", _("ملقتش الفولدر ده. صلحه أو سيبه فاضي."))
            return
        extras.write(extras.SETTINGS, {
            **extras.settings(), "name": self.name.text().strip() or "صاحبي",
            "city": self.city.text().strip(), "timezone": self.zone.currentText(),
            **{k: c.isChecked() for k, c in self.checks.items()}, "setup_done": True, "skin": self.skin.currentData(),
            "roots": [r.strip().strip('"') for r in self.roots.text().split(";") if r.strip()]})
        self.music.data["folder"] = folder
        self.music._save()
        extras.write(CONFIG, {**self.config, "api_key": self.key.text().strip()})
        features.set_startup(self.startup.isChecked())
        self.accept()
