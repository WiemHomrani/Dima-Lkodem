import sys

from PySide6.QtWidgets import QApplication

from teacher_portal.core.config import Settings, data_dir
from teacher_portal.database import schema
from teacher_portal.database.repo import Repository
from teacher_portal.ui.context import AppContext
from teacher_portal.ui.main_window import MainWindow
from teacher_portal.ui.style import QSS


def build_context():
    base = data_dir()
    conn = schema.connect(str(base / "dima_lkodem.db"))
    schema.migrate(conn)
    return AppContext(Repository(conn), Settings(base), base)


def main():
    app = QApplication(sys.argv)
    app.setStyleSheet(QSS)
    window = MainWindow(build_context())
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
