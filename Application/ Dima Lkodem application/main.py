
import sys
from PySide6.QtWidgets import QApplication, QMainWindow

from ui.dashboard import Dashboard
from core.database import initialize_database


app = QApplication(sys.argv)
app.setStyle("Fusion")

# Initialize database
initialize_database()

window = QMainWindow()
window.setWindowTitle("Dima Lkodem - Teacher Portal")
window.resize(1366, 820)
window.setMinimumSize(1100, 700)

# Keep the desktop layout comfortable on standard Windows displays.
window.setContentsMargins(0, 0, 0, 0)

dashboard = Dashboard()
window.setCentralWidget(dashboard)

window.show()

sys.exit(app.exec())
