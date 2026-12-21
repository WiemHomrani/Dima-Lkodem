from ui.settings import SettingsPage
from ui.connect_box import ConnectBoxPage
from ui.results import ResultsPage
from ui.students import StudentsPage
from ui.modules import ModulesPage
from ui.exercices import ExercisesPage
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,QWidget, QHBoxLayout, QVBoxLayout,
    QLabel, QFrame, QPushButton, QGridLayout,
    QStackedWidget
)

from core.database import get_dashboard_stats
from core.translations import translator


class Dashboard(QWidget):

    def __init__(self):
        super().__init__()
        self.translator = translator
        self.translator.load_language(self.translator._settings.value("language", "fr"))

        self.main_layout = QHBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)

        # ================= SIDEBAR =================

        self.sidebar = QFrame()
        self.sidebar.setFixedWidth(230)
        self.sidebar.setStyleSheet("""
            QFrame {
                background-color: #203653;
                border: none;
                border-right: 1px solid #1A2D45;
            }
        """)

        self.sidebar_layout = QVBoxLayout(self.sidebar)
        self.sidebar_layout.setContentsMargins(20, 30, 20, 20)
        self.sidebar_layout.setSpacing(12)

        self.logo = QLabel("DIMA LKODEM")
        self.logo.setStyleSheet(
            "color: white; font-size: 20px; font-weight: bold;"
        )
        self.sidebar_layout.addWidget(self.logo)

        self.subtitle = QLabel("TEACHER PORTAL")
        self.subtitle.setStyleSheet(
            "color: #AFC2D9; font-size: 10px;"
        )
        self.sidebar_layout.addWidget(self.subtitle)

        self.sidebar_layout.addSpacing(30)

        self.menu_items = [
            "dashboard",
            "students",
            "modules",
            "exercises",
            "results",
            "connect_box",
            "settings"
        ]

        self.menu_buttons = []

        for index, item in enumerate(self.menu_items):

            button = QPushButton(self.translator.get(item))
            button.setFixedHeight(45)
            button.setCursor(Qt.CursorShape.PointingHandCursor)

            button.setStyleSheet("""
                QPushButton {
                    color: #DCE6F1;
                    background-color: transparent;
                    border: none;
                    border-radius: 8px;
                    text-align: left;
                    padding-left: 15px;
                    font-size: 14px;
                }

                QPushButton:hover {
                    background-color: #304968;
                    color: white;
                }
            """)

            button.clicked.connect(
                lambda checked=False, i=index: self.change_page(i)
            )

            self.sidebar_layout.addWidget(button)
            self.menu_buttons.append(button)

        self.sidebar_layout.addStretch()

        self.main_layout.addWidget(self.sidebar)

        # ================= PAGES =================

        self.pages = QStackedWidget()
        self.pages.setStyleSheet("""
            QStackedWidget {
                background-color: #F4F6FA;
            }
        """)

        self.pages.addWidget(self.create_dashboard_page())
        self.pages.addWidget(StudentsPage())
        self.pages.addWidget(ModulesPage())
        self.pages.addWidget(ExercisesPage(self.refresh_dashboard_stats))
        self.pages.addWidget(ResultsPage())
        self.pages.addWidget(ConnectBoxPage())
        self.settings_page = SettingsPage()
        self.settings_page.language_changed.connect(self.apply_language_direction)
        self.settings_page.language_changed.connect(self.retranslate)
        self.pages.addWidget(self.settings_page)

        page_names = [
            "Connect Box"
        ]

        for name in page_names:
            self.pages.addWidget(self.create_empty_page(name))

        self.main_layout.addWidget(self.pages)

        # Initial page
        self.change_page(0)
        self.apply_language_direction(self.settings_page.language_combo.currentData() or self.translator.current_language())
        self.refresh_dashboard_stats()
        self.retranslate()

    # ================= DASHBOARD PAGE =================

    def create_dashboard_page(self):

        page = QWidget()
        page.setStyleSheet("background-color: #F4F6FA;")

        layout = QVBoxLayout(page)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(18)

        self.welcome_label = QLabel("Welcome back, Teacher!")
        self.welcome_label.setStyleSheet(
            "color: #64748B; font-size: 14px;"
        )
        layout.addWidget(self.welcome_label)

        self.dashboard_title = QLabel("Dashboard")
        self.dashboard_title.setStyleSheet("""
            color: #203653;
            font-size: 28px;
            font-weight: bold;
        """)
        layout.addWidget(self.dashboard_title)

        cards_layout = QGridLayout()
        cards_layout.setSpacing(16)

        self.dashboard_cards = []
        self.dashboard_stat_keys = [
            "dashboard.total_students",
            "dashboard.total_modules",
            "dashboard.total_exercises",
            "dashboard.total_activities",
        ]
        statistics = [
            ("dashboard.total_students", "0"),
            ("dashboard.total_modules", "0"),
            ("dashboard.total_exercises", "0"),
            ("dashboard.total_activities", "0")
        ]

        for index, (name, value) in enumerate(statistics):

            card = QFrame()
            card.setStyleSheet("""
                QFrame {
                    background-color: white;
                    border: 1px solid #E6EDF4;
                    border-radius: 12px;
                }
            """)

            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(18, 16, 18, 16)
            card_layout.setSpacing(8)

            name_label = QLabel(self.translator.get(name))
            name_label.setStyleSheet(
                "color: #64748B; font-size: 13px;"
            )

            value_label = QLabel(value)
            value_label.setStyleSheet("""
                color: #203653;
                font-size: 28px;
                font-weight: bold;
            """)

            card_layout.addWidget(name_label)
            card_layout.addWidget(value_label)

            self.dashboard_cards.append((name_label, value_label))
            cards_layout.addWidget(card, index // 2, index % 2)

        layout.addLayout(cards_layout)

        box_section = QFrame()
        box_section.setStyleSheet("""
            QFrame {
                background-color: white;
                border: 1px solid #E6EDF4;
                border-radius: 12px;
            }
        """)

        box_layout = QVBoxLayout(box_section)
        box_layout.setContentsMargins(20, 18, 20, 18)
        box_layout.setSpacing(10)

        self.box_title = QLabel("Educational Box Connection")
        self.box_title.setStyleSheet(
            "color: #203653; font-size: 18px; font-weight: bold;"
        )

        self.box_description = QLabel(
            "Connect your educational box via USB to send lessons "
            "and retrieve student results."
        )
        self.box_description.setWordWrap(True)
        self.box_description.setStyleSheet(
            "color: #64748B; font-size: 13px;"
        )

        box_layout.addWidget(self.box_title)
        box_layout.addWidget(self.box_description)

        layout.addWidget(box_section)
        layout.addStretch()

        return page

    # ================= EMPTY PAGES =================

    def create_empty_page(self, page_name):

        page = QWidget()
        page.setStyleSheet("background-color: #F4F6FA;")

        layout = QVBoxLayout(page)
        layout.setContentsMargins(35, 30, 35, 30)

        title = QLabel(page_name)
        title.setStyleSheet("""
            color: #203653;
            font-size: 28px;
            font-weight: bold;
        """)

        layout.addWidget(title)

        description = QLabel(
            f"Welcome to the {page_name} page. "
            "This section will be developed soon."
        )

        description.setStyleSheet(
            "color: #64748B; font-size: 14px;"
        )

        layout.addWidget(description)
        layout.addStretch()

        return page

    # ================= NAVIGATION =================

    def change_page(self, index):

        self.pages.setCurrentIndex(index)

        for i, button in enumerate(self.menu_buttons):

            if i == index:
                button.setStyleSheet("""
                    QPushButton {
                        color: white;
                        background-color: #304968;
                        border: none;
                        border-radius: 8px;
                        text-align: left;
                        padding-left: 15px;
                        font-size: 14px;
                        font-weight: bold;
                    }
                """)

            else:
                button.setStyleSheet("""
                    QPushButton {
                        color: #DCE6F1;
                        background-color: transparent;
                        border: none;
                        border-radius: 8px;
                        text-align: left;
                        padding-left: 15px;
                        font-size: 14px;
                    }

                    QPushButton:hover {
                        background-color: #304968;
                        color: white;
                    }
                """)

        # ================= LANGUAGE DIRECTION =================

    def refresh_dashboard_stats(self):
        stats = get_dashboard_stats()
        values = [
            stats["students"],
            stats["modules"],
            stats["exercises"],
            stats["completed_activities"],
        ]
        if hasattr(self, "dashboard_cards") and self.dashboard_cards:
            for (name_label, value_label), key, value in zip(self.dashboard_cards, self.dashboard_stat_keys, values):
                name_label.setText(self.translator.get(key))
                value_label.setText(str(value))

    def retranslate(self):
        current = self.settings_page.settings.value("language", self.translator.current_language())
        self.translator.load_language(current)

        for i, key in enumerate(self.menu_items):
            self.menu_buttons[i].setText(self.translator.get(key))

        self.subtitle.setText(self.translator.get("teacher_portal"))
        self.welcome_label.setText(self.translator.get("welcome_back"))
        self.dashboard_title.setText(self.translator.get("dashboard"))

        if hasattr(self, "dashboard_cards") and self.dashboard_cards:
            for index, (name_label, _) in enumerate(self.dashboard_cards):
                name_label.setText(self.translator.get(self.dashboard_stat_keys[index]))

        if hasattr(self, "box_title"):
            self.box_title.setText(self.translator.get("connect_box_title"))
        if hasattr(self, "box_description"):
            self.box_description.setText(self.translator.get("connect_box_subtitle"))

        for page_index in range(self.pages.count()):
            page = self.pages.widget(page_index)
            if hasattr(page, "retranslate"):
                page.retranslate()

        self.settings_page.retranslate()
        self.refresh_dashboard_stats()

    def apply_language_direction(self, language):
        language = language or self.translator.current_language()
        self.translator.set_language(language)
        if language == "ar":
            QApplication.setLayoutDirection(Qt.RightToLeft)
        else:
            QApplication.setLayoutDirection(Qt.LeftToRight)
