
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QFrame, QComboBox, QPushButton
)
from PySide6.QtCore import Qt, Signal, QSettings

from core.translations import translator


class SettingsPage(QWidget):

    language_changed = Signal(str)

    def __init__(self):
        super().__init__()

        self.settings = QSettings("DimaLkodem", "TeacherPortal")
        self.translator = translator
        self.translator.load_language(self.settings.value("language", "fr"))

        self.setStyleSheet("""
            QWidget {
                background-color: #F4F6FA;
                color: #203653;
                font-family: Arial;
            }

            QFrame#card {
                background-color: white;
                border: 1px solid #E8EDF4;
                border-radius: 12px;
            }

            QComboBox {
                background-color: #F7F9FC;
                border: 1px solid #DCE3ED;
                border-radius: 8px;
                padding: 10px;
                min-width: 180px;
            }

            QPushButton {
                background-color: #203653;
                color: white;
                border: none;
                border-radius: 8px;
                padding: 12px 20px;
                font-weight: bold;
            }

            QPushButton:hover {
                background-color: #304968;
            }
        """)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(30, 30, 30, 30)
        main_layout.setSpacing(20)

        self.title = QLabel("Settings")
        self.title.setStyleSheet("font-size: 26px; font-weight: bold;")

        self.subtitle = QLabel(
            "Customize your Teacher Portal experience."
        )
        self.subtitle.setStyleSheet("color: #8793A5; font-size: 13px;")

        main_layout.addWidget(self.title)
        main_layout.addWidget(self.subtitle)

        # LANGUAGE CARD
        card = QFrame()
        card.setObjectName("card")

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(22, 22, 22, 22)
        card_layout.setSpacing(15)

        self.section_title = QLabel("Language Preferences")
        self.section_title.setStyleSheet(
            "font-size: 17px; font-weight: bold;"
        )

        self.description = QLabel(
            "Choose the language used throughout the application."
        )
        self.description.setStyleSheet("color: #8793A5; font-size: 13px;")
        self.description.setWordWrap(True)

        language_layout = QHBoxLayout()

        self.language_label = QLabel("Application Language")
        self.language_label.setStyleSheet("font-weight: bold;")

        self.language_combo = QComboBox()
        self.language_combo.addItem("Français", "fr")
        self.language_combo.addItem("English", "en")
        self.language_combo.addItem("العربية", "ar")

        saved_language = self.settings.value(
            "language", "fr"
        )

        index = self.language_combo.findData(saved_language)
        self.language_combo.setCurrentIndex(index if index >= 0 else 0)

        language_layout.addWidget(self.language_label)
        language_layout.addStretch()
        language_layout.addWidget(self.language_combo)

        self.save_button = QPushButton("Save Settings")
        self.save_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.save_button.clicked.connect(self.save_settings)

        self.status_label = QLabel("")
        self.status_label.setStyleSheet(
            "color: #23865B; font-size: 12px;"
        )

        card_layout.addWidget(self.section_title)
        card_layout.addWidget(self.description)
        card_layout.addLayout(language_layout)
        card_layout.addWidget(self.save_button)
        card_layout.addWidget(self.status_label)

        main_layout.addWidget(card)
        main_layout.addStretch()

        self.retranslate()

    def retranslate(self):
        self.title.setText(self.translator.get("settings_title"))
        self.subtitle.setText(self.translator.get("settings_subtitle"))
        self.section_title.setText(self.translator.get("language_preferences"))
        self.description.setText(self.translator.get("language_description"))
        self.language_label.setText(self.translator.get("application_language"))
        self.save_button.setText(self.translator.get("save_settings"))
        self.status_label.setText(self.translator.get("settings_saved") if self.status_label.text() else "")

        # keep the language selector values localized while preserving the saved language code
        current = self.language_combo.currentData() or self.settings.value("language", "fr")
        self.language_combo.blockSignals(True)
        self.language_combo.clear()
        for code, label in (("fr", "Français"), ("en", "English"), ("ar", "العربية")):
            self.language_combo.addItem(label, code)
        index = self.language_combo.findData(current)
        if index >= 0:
            self.language_combo.setCurrentIndex(index)
        else:
            self.language_combo.setCurrentIndex(0)
        self.language_combo.blockSignals(False)

    def save_settings(self):

        language = self.language_combo.currentData()

        self.settings.setValue("language", language)
        self.settings.sync()
        self.translator.save_language(language)

        self.language_changed.emit(language)

        self.status_label.setText(
            self.translator.get("settings_saved")
        )
