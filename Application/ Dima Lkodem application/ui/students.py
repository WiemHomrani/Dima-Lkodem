
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QLineEdit,
    QComboBox, QTableWidget, QTableWidgetItem,
    QMessageBox, QHeaderView, QDialog,
    QFormLayout
)

from core.database import (
    add_student,
    get_students,
    delete_student,
    search_students
)
from core.translations import translator


class StudentsPage(QWidget):

    def __init__(self):
        
        super().__init__()
        self.translator = translator

        self.setStyleSheet("""
    QWidget {
        background-color: #F4F6FA;
        color: #203653;
        font-family: Arial;
    }

    QLabel {
        background-color: transparent;
        color: #203653;
    }

    QLineEdit, QComboBox, QTextEdit {
        background-color: white;
        color: #203653;
        border: 1px solid #D9E2EC;
        border-radius: 8px;
        padding: 8px 10px;
        font-size: 13px;
    }

    QLineEdit:focus, QComboBox:focus, QTextEdit:focus {
        border: 1px solid #203653;
    }
""")

        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(32, 28, 32, 28)
        self.main_layout.setSpacing(18)

        # ================= TITLE =================

        self.title = QLabel("Students")
        self.title.setStyleSheet("""
            color: #203653;
            font-size: 28px;
            font-weight: bold;
        """)

        self.main_layout.addWidget(self.title)

        self.description = QLabel(
            "Manage your students and their school levels."
        )
        self.description.setStyleSheet(
            "color: #64748B; font-size: 14px;"
        )

        self.main_layout.addWidget(self.description)

        # ================= ACTIONS =================

        actions_layout = QHBoxLayout()

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(self.translator.get("search_students"))
        self.search_input.setFixedHeight(42)
        self.search_input.setStyleSheet("""
            QLineEdit {
                background-color: white;
                border: 1px solid #D9E2EC;
                border-radius: 8px;
                padding-left: 12px;
                font-size: 13px;
                color: #203653;
            }
            QLineEdit:focus {
                border: 1px solid #203653;
            }
        """)

        self.search_input.textChanged.connect(self.search_student)

        self.add_button = QPushButton("+ Add Student")
        self.add_button.setFixedHeight(42)
        self.add_button.setStyleSheet("""
            QPushButton {
                background-color: #203653;
                color: white;
                border: none;
                border-radius: 8px;
                padding: 0 20px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #304968;
            }
            QPushButton:pressed {
                background-color: #1A2D45;
            }
        """)

        self.add_button.clicked.connect(self.open_add_dialog)

        actions_layout.addWidget(self.search_input)
        actions_layout.addWidget(self.add_button)

        self.main_layout.addLayout(actions_layout)

        # ================= STUDENTS TABLE =================

        self.table = QTableWidget()
        self.table.setColumnCount(4)

        self.table.setHorizontalHeaderLabels([
            "ID", self.translator.get("first_name"), self.translator.get("last_name"), self.translator.get("grade")
        ])

        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

        self.table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )

        self.table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )

        self.table.setStyleSheet("""
            QTableWidget {
                background-color: white;
                border: 1px solid #E8EDF3;
                border-radius: 12px;
                color: #203653;
                gridline-color: #E8EDF3;
                selection-background-color: #EAF1FB;
                selection-color: #203653;
            }

            QHeaderView::section {
                background-color: #EAF0F6;
                color: #203653;
                padding: 12px;
                border: none;
                font-weight: bold;
            }

            QTableWidget::item {
                padding: 8px;
                border: none;
            }
        """)

        self.main_layout.addWidget(self.table)

        # ================= DELETE BUTTON =================

        self.delete_button = QPushButton("Delete Selected Student")
        self.delete_button.setFixedHeight(42)
        self.delete_button.setStyleSheet("""
            QPushButton {
                background-color: #FCE8E8;
                color: #B42318;
                border: none;
                border-radius: 8px;
                padding: 0 15px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #F8D4D4;
            }
            QPushButton:pressed {
                background-color: #F4C8C8;
            }
        """)

        self.delete_button.clicked.connect(self.remove_student)

        self.main_layout.addWidget(self.delete_button)

        self.retranslate()
        self.load_students()
        self._refresh_dashboard()

    def retranslate(self):
        self.title.setText(self.translator.get("students"))
        self.description.setText(self.translator.get("students"))
        self.search_input.setPlaceholderText(self.translator.get("search_students"))
        self.add_button.setText(self.translator.get("add_student"))
        self.delete_button.setText(self.translator.get("delete_student"))
        self.table.setHorizontalHeaderLabels([
            "ID", self.translator.get("first_name").replace(":", ""), self.translator.get("last_name").replace(":", ""), self.translator.get("grade").replace(":", "")
        ])

    # ================= LOAD STUDENTS =================

    def load_students(self, students=None):

        if students is None:
            students = get_students()

        self.table.setRowCount(0)

        for row_data in students:

            row = self.table.rowCount()
            self.table.insertRow(row)

            for column, value in enumerate(row_data):

                item = QTableWidgetItem(str(value))

                item.setTextAlignment(
                    Qt.AlignmentFlag.AlignCenter
                )

                self.table.setItem(row, column, item)

    # ================= ADD STUDENT =================

    def open_add_dialog(self):

        dialog = QDialog(self)
        dialog.setWindowTitle("Add New Student")
        dialog.setFixedWidth(350)
        dialog.setStyleSheet("""
    QDialog {
        background-color: white;
    }

    QLabel {
        background-color: transparent;
        color: #203653;
        font-size: 13px;
    }

    QLineEdit, QComboBox {
        background-color: #F8FAFC;
        color: #203653;
        border: 1px solid #CBD5E1;
        border-radius: 6px;
        padding: 8px;
        min-height: 22px;
    }

    QLineEdit:focus, QComboBox:focus {
        border: 1px solid #438BD0;
    }

    QPushButton {
        background-color: #203653;
        color: white;
        border: none;
        border-radius: 6px;
        padding: 10px;
        font-weight: bold;
    }

    QPushButton:hover {
        background-color: #304968;
    }
""")
        

        layout = QVBoxLayout(dialog)
        form = QFormLayout()

        first_name = QLineEdit()
        last_name = QLineEdit()

        grade = QComboBox()
        grade.addItems([
            "1st Grade",
            "2nd Grade",
            "3rd Grade",
            "4th Grade",
            "5th Grade",
            "6th Grade"
        ])

        form.addRow("First Name:", first_name)
        form.addRow("Last Name:", last_name)
        form.addRow("Grade:", grade)

        layout.addLayout(form)

        save_button = QPushButton("Save Student")
        save_button.clicked.connect(
            lambda: self.save_student(
                dialog,
                first_name.text(),
                last_name.text(),
                grade.currentText()
            )
        )

        layout.addWidget(save_button)

        dialog.exec()

    def save_student(self, dialog, first_name, last_name, grade):

        if not first_name.strip() or not last_name.strip():

            QMessageBox.warning(
                self,
                "Missing Information",
                "Please enter the student's first and last name."
            )
            return

        add_student(
            first_name.strip(),
            last_name.strip(),
            grade
        )

        self.load_students()
        self._refresh_dashboard()

        dialog.accept()

    # ================= DELETE STUDENT =================

    def remove_student(self):

        selected_row = self.table.currentRow()

        if selected_row < 0:

            QMessageBox.warning(
                self,
                "No Selection",
                "Please select a student first."
            )
            return

        student_id = int(
            self.table.item(selected_row, 0).text()
        )

        confirmation = QMessageBox.question(
            self,
            "Confirm Deletion",
            "Are you sure you want to delete this student?",
            QMessageBox.StandardButton.Yes |
            QMessageBox.StandardButton.No
        )

        if confirmation == QMessageBox.StandardButton.Yes:

            delete_student(student_id)

            self.load_students()
            self._refresh_dashboard()

    # ================= SEARCH STUDENT =================

    def _refresh_dashboard(self):
        parent = self.parentWidget()
        while parent is not None:
            if hasattr(parent, "refresh_dashboard_stats"):
                parent.refresh_dashboard_stats()
                break
            parent = parent.parentWidget()

    def search_student(self, keyword):

        students = search_students(keyword)

        self.load_students(students)
        self._refresh_dashboard()
