
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QLineEdit,
    QComboBox, QTableWidget, QTableWidgetItem,
    QMessageBox, QHeaderView, QDialog,
    QFormLayout, QTextEdit
)

from core.database import (
    add_module,
    get_modules,
    delete_module,
    search_modules
)
from core.translations import translator


class ModulesPage(QWidget):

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

        self.title = QLabel("Learning Modules")
        self.title.setStyleSheet("""
            color: #203653;
            font-size: 28px;
            font-weight: bold;
        """)

        self.main_layout.addWidget(self.title)

        self.description = QLabel(
            "Create and manage your educational modules."
        )
        self.description.setStyleSheet(
            "color: #64748B; font-size: 14px;"
        )

        self.main_layout.addWidget(self.description)

        # ================= ACTIONS =================

        actions_layout = QHBoxLayout()

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(self.translator.get("search_modules"))
        self.search_input.setFixedHeight(42)
        self.search_input.setStyleSheet("""
            QLineEdit {
                background-color: white;
                color: #203653;
                border: 1px solid #D9E2EC;
                border-radius: 8px;
                padding-left: 12px;
                font-size: 13px;
            }
            QLineEdit:focus {
                border: 1px solid #203653;
            }
        """)

        self.search_input.textChanged.connect(self.search_module)

        self.add_button = QPushButton("+ Add Module")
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

        # ================= MODULES TABLE =================

        self.table = QTableWidget()
        self.table.setColumnCount(5)

        self.table.setHorizontalHeaderLabels([
            "ID", "Module Title", "Subject",
            "Grade", "Description"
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
                color: #203653;
                border: 1px solid #E8EDF3;
                border-radius: 12px;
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

        self.delete_button = QPushButton("Delete Selected Module")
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

        self.delete_button.clicked.connect(self.remove_module)

        self.main_layout.addWidget(self.delete_button)

        self.retranslate()
        self.load_modules()
        self._refresh_dashboard()

    def retranslate(self):
        self.title.setText(self.translator.get("learning_modules"))
        self.description.setText(self.translator.get("explore_modules"))
        self.search_input.setPlaceholderText(self.translator.get("search_modules"))
        self.add_button.setText(self.translator.get("add_module"))
        self.delete_button.setText(self.translator.get("delete_module"))

    # ================= LOAD MODULES =================

    def load_modules(self, modules=None):

        if modules is None:
            modules = get_modules()

        self.table.setRowCount(0)

        for row_data in modules:

            row = self.table.rowCount()
            self.table.insertRow(row)

            for column, value in enumerate(row_data):

                item = QTableWidgetItem(
                    "" if value is None else str(value)
                )

                item.setTextAlignment(
                    Qt.AlignmentFlag.AlignCenter
                )

                self.table.setItem(row, column, item)

    # ================= ADD MODULE =================

    def open_add_dialog(self):

        dialog = QDialog(self)
        dialog.setWindowTitle("Add New Module")
        dialog.setFixedWidth(400)

        dialog.setStyleSheet("""
            QDialog {
                background-color: white;
            }

            QLabel {
                background-color: transparent;
                color: #203653;
                font-size: 13px;
            }

            QLineEdit, QComboBox, QTextEdit {
                background-color: #F8FAFC;
                color: #203653;
                border: 1px solid #CBD5E1;
                border-radius: 6px;
                padding: 8px;
            }

            QLineEdit:focus, QComboBox:focus,
            QTextEdit:focus {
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

        title_input = QLineEdit()
        title_input.setPlaceholderText("Enter module title")

        subject_input = QComboBox()
        subject_input.addItems([
            "Mathematics",
            "Arabic",
            "French",
            "English",
            "Science",
            "Other"
        ])

        grade_input = QComboBox()
        grade_input.addItems([
            "1st Grade",
            "2nd Grade",
            "3rd Grade",
            "4th Grade",
            "5th Grade",
            "6th Grade"
        ])

        description_input = QTextEdit()
        description_input.setPlaceholderText(
            "Describe this educational module..."
        )
        description_input.setFixedHeight(90)

        form.addRow("Module Title:", title_input)
        form.addRow("Subject:", subject_input)
        form.addRow("Grade:", grade_input)
        form.addRow("Description:", description_input)

        layout.addLayout(form)

        save_button = QPushButton("Save Module")

        save_button.clicked.connect(
            lambda: self.save_module(
                dialog,
                title_input.text(),
                subject_input.currentText(),
                grade_input.currentText(),
                description_input.toPlainText()
            )
        )

        layout.addWidget(save_button)

        dialog.exec()

    # ================= SAVE MODULE =================

    def save_module(
        self, dialog, title, subject, grade, description
    ):

        if not title.strip():

            QMessageBox.warning(
                self,
                "Missing Information",
                "Please enter the module title."
            )
            return

        add_module(
            title.strip(),
            subject,
            grade,
            description.strip()
        )

        self.load_modules()
        self._refresh_dashboard()
        dialog.accept()

    # ================= DELETE MODULE =================

    def remove_module(self):

        selected_row = self.table.currentRow()

        if selected_row < 0:

            QMessageBox.warning(
                self,
                "No Selection",
                "Please select a module first."
            )
            return

        module_id = int(
            self.table.item(selected_row, 0).text()
        )

        confirmation = QMessageBox.question(
            self,
            "Confirm Deletion",
            "Are you sure you want to delete this module?",
            QMessageBox.StandardButton.Yes |
            QMessageBox.StandardButton.No
        )

        if confirmation == QMessageBox.StandardButton.Yes:

            delete_module(module_id)
            self.load_modules()
            self._refresh_dashboard()

    # ================= SEARCH MODULE =================

    def _refresh_dashboard(self):
        parent = self.parentWidget()
        while parent is not None:
            if hasattr(parent, "refresh_dashboard_stats"):
                parent.refresh_dashboard_stats()
                break
            parent = parent.parentWidget()

    def search_module(self, keyword):

        modules = search_modules(keyword)
        self.load_modules(modules)
        self._refresh_dashboard()
