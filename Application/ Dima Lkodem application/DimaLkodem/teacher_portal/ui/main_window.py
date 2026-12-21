from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QHBoxLayout, QListWidget, QMainWindow, QStackedWidget, QWidget

from teacher_portal.ui.pages import (DashboardPage, ExercisesPage, ModulesPage, ResultsPage, SettingsPage,
                                     StudentsPage, SyncPage)

NAV = [("dashboard", DashboardPage), ("students", StudentsPage), ("modules", ModulesPage),
       ("exercises", ExercisesPage), ("results", ResultsPage), ("sync", SyncPage), ("settings", SettingsPage)]


class MainWindow(QMainWindow):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self.resize(1180, 720)
        root = QWidget(); lay = QHBoxLayout(root); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(0)
        self.nav = QListWidget(); self.nav.setObjectName("nav"); self.nav.setFixedWidth(210)
        self.stack = QStackedWidget()
        self.pages = []
        for key, cls in NAV:
            self.nav.addItem(key); page = cls(ctx); self.pages.append(page)
            holder = QWidget(); hl = QHBoxLayout(holder); hl.setContentsMargins(20, 16, 20, 16); hl.addWidget(page)
            self.stack.addWidget(holder)
        lay.addWidget(self.nav); lay.addWidget(self.stack, 1)
        self.setCentralWidget(root)
        self.nav.currentRowChanged.connect(self.stack.setCurrentIndex)
        ctx.language_changed.connect(self.apply_language)
        self.apply_language()
        self.nav.setCurrentRow(0)

    def apply_language(self):
        lang = self.ctx.settings.language
        direction = Qt.RightToLeft if lang == "ar" else Qt.LeftToRight
        QApplication.setLayoutDirection(direction)
        self.setLayoutDirection(direction)
        self.centralWidget().setLayoutDirection(direction)
        self.setWindowTitle(self.ctx.tr("app_title"))
        for i, (key, _) in enumerate(NAV):
            self.nav.item(i).setText(self.ctx.tr(key))
        for p in self.pages:
            p.retranslate()
