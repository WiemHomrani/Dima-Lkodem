NAVY, NAVY_DARK, GREY, BORDER = "#1F2A5A", "#16204A", "#F3F5F9", "#D8DCE6"

QSS = f"""
QWidget {{ font-size: 14px; color: #1b1f33; }}
QMainWindow, QStackedWidget, QDialog {{ background: {GREY}; }}
QListWidget#nav {{ background: {NAVY}; border: none; color: white; padding-top: 12px; outline: none; }}
QListWidget#nav::item {{ padding: 12px 18px; color: #cfd6ee; }}
QListWidget#nav::item:selected {{ background: {NAVY_DARK}; color: white; }}
QLabel#title {{ font-size: 22px; font-weight: 600; color: {NAVY}; }}
QFrame#card {{ background: white; border: 1px solid {BORDER}; border-radius: 10px; }}
QLabel#cardValue {{ font-size: 26px; font-weight: 700; color: {NAVY}; }}
QLabel#cardLabel {{ color: #5b6382; }}
QPushButton {{ background: {NAVY}; color: white; border: none; border-radius: 6px; padding: 7px 16px; }}
QPushButton:hover {{ background: {NAVY_DARK}; }}
QPushButton:disabled {{ background: #9aa1bd; }}
QPushButton#secondary {{ background: white; color: {NAVY}; border: 1px solid {NAVY}; }}
QPushButton#danger {{ background: #b3261e; }}
QLineEdit, QTextEdit, QComboBox, QSpinBox, QDateEdit {{ background: white; border: 1px solid {BORDER}; border-radius: 6px; padding: 5px; }}
QTableWidget {{ background: white; alternate-background-color: {GREY}; border: 1px solid {BORDER}; gridline-color: {BORDER}; }}
QHeaderView::section {{ background: {NAVY}; color: white; padding: 6px; border: none; }}
"""
