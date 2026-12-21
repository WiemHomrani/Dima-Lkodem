from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QFrame, QHBoxLayout, QHeaderView, QLabel, QMessageBox,
                               QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)


def make_table(n_cols=0):
    t = QTableWidget(0, n_cols)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setSelectionMode(QAbstractItemView.SingleSelection)
    t.setAlternatingRowColors(True)
    t.verticalHeader().setVisible(False)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
    return t


def fill_table(table, headers, rows, key_col=None):
    """rows: list of lists of values. First column item stores nothing special; use selected_key()."""
    table.setColumnCount(len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setRowCount(len(rows))
    for r, row in enumerate(rows):
        for c, v in enumerate(row):
            item = QTableWidgetItem("" if v is None else str(v))
            item.setTextAlignment(Qt.AlignVCenter | Qt.AlignLeft)
            table.setItem(r, c, item)


def selected_key(table, rows_keys):
    r = table.currentRow()
    return rows_keys[r] if 0 <= r < len(rows_keys) else None


def button(text, secondary=False, danger=False):
    b = QPushButton(text)
    if secondary:
        b.setObjectName("secondary")
    if danger:
        b.setObjectName("danger")
    return b


class StatCard(QFrame):
    def __init__(self):
        super().__init__()
        self.setObjectName("card")
        lay = QVBoxLayout(self)
        self.value = QLabel("0"); self.value.setObjectName("cardValue")
        self.label = QLabel(""); self.label.setObjectName("cardLabel"); self.label.setWordWrap(True)
        lay.addWidget(self.value); lay.addWidget(self.label)


def page_header(title_label, *buttons):
    row = QHBoxLayout()
    row.addWidget(title_label)
    row.addStretch(1)
    for b in buttons:
        row.addWidget(b)
    return row


def confirm(parent, title, text) -> bool:
    return QMessageBox.question(parent, title, text, QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes


def warn(parent, title, text):
    QMessageBox.warning(parent, title, text)


def info(parent, title, text):
    QMessageBox.information(parent, title, text)
