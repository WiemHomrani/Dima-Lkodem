from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame,
    QGridLayout, QScrollArea, QStackedWidget, QDialog, QFormLayout,
    QComboBox, QLineEdit, QTextEdit, QSpinBox, QRadioButton, QButtonGroup,
    QMessageBox, QFileDialog
)

from core.database import (
    get_modules, get_exercises_by_module, add_exercise, add_exercise_option,
    get_exercise_by_id, get_exercise_options, delete_exercise, update_exercise,
    delete_exercise_options, validate_exercise_data, export_exercise_json,
    get_module_by_id
)


class ExercisesPage(QWidget):

    def __init__(self, dashboard_refresh_callback=None):
        super().__init__()
        self.dashboard_refresh_callback = dashboard_refresh_callback
        self.current_module_id = None

        self.setStyleSheet("""
            QWidget {
                background-color: #F4F6FA;
                color: #203653;
            }
            QLabel {
                background-color: transparent;
            }
        """)

        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(35, 30, 35, 30)

        self.pages = QStackedWidget()
        self.main_layout.addWidget(self.pages)

        self.create_modules_page()
        self.create_exercises_page()

        self.load_modules()

    def set_dashboard_refresh_callback(self, callback):
        self.dashboard_refresh_callback = callback

    def _refresh_dashboard(self):
        if self.dashboard_refresh_callback is not None:
            self.dashboard_refresh_callback()

    # ==========================================
    # PAGE 1 : MODULES GROUPED BY SUBJECT
    # ==========================================

    def create_modules_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(15)

        header_row = QHBoxLayout()
        title = QLabel("Learning Modules")
        title.setStyleSheet("font-size: 28px; font-weight: bold;")
        header_row.addWidget(title)
        header_row.addStretch()

        add_button = QPushButton("+ Add Exercise")
        add_button.setCursor(Qt.CursorShape.PointingHandCursor)
        add_button.setStyleSheet("""
            QPushButton {
                background-color: #203653;
                color: white;
                border: none;
                border-radius: 8px;
                font-weight: bold;
                padding: 10px 16px;
            }
            QPushButton:hover {
                background-color: #304968;
            }
        """)
        add_button.clicked.connect(lambda: self.open_exercise_dialog())
        header_row.addWidget(add_button)

        description = QLabel("Explore educational modules and their exercises.")
        description.setStyleSheet("color: #64748B; font-size: 14px;")

        layout.addLayout(header_row)
        layout.addWidget(description)

        self.modules_content = QWidget()
        self.modules_layout = QVBoxLayout(self.modules_content)
        self.modules_layout.setSpacing(22)
        self.modules_layout.setContentsMargins(0, 10, 0, 10)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.modules_content)
        scroll.setStyleSheet("""
            QScrollArea {
                border: none;
                background: transparent;
            }
            QScrollBar:vertical {
                background: transparent;
                width: 7px;
                margin: 4px 1px 4px 1px;
                border: none;
            }
            QScrollBar::handle:vertical {
                background: #C8D8D2;
                border-radius: 3px;
                min-height: 35px;
            }
            QScrollBar::handle:vertical:hover {
                background: #71998A;
            }
            QScrollBar::add-line:vertical,
            QScrollBar::sub-line:vertical {
                height: 0px;
            }
            QScrollBar::add-page:vertical,
            QScrollBar::sub-page:vertical {
                background: transparent;
            }
            QScrollBar:horizontal {
                height: 0px;
            }
        """)

        layout.addWidget(scroll)
        self.pages.addWidget(page)

    def load_modules(self):
        while self.modules_layout.count():
            item = self.modules_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        modules = get_modules()
        subjects = {}

        for module in modules:
            module_id = module[0]
            title = module[1]
            subject = module[2]
            grade = module[3]
            count = len(get_exercises_by_module(module_id))
            subjects.setdefault(subject, []).append((module_id, title, grade, count))

        for subject, subject_modules in subjects.items():
            section_title = QLabel(subject)
            section_title.setStyleSheet("""
                font-size: 19px;
                font-weight: bold;
                color: #203653;
            """)
            self.modules_layout.addWidget(section_title)

            grid = QGridLayout()
            grid.setSpacing(15)

            for index, module in enumerate(subject_modules):
                module_id, title, grade, count = module
                card = QPushButton(f"{title}\n\n{count} exercises · {grade}")
                card.setMinimumHeight(105)
                card.setCursor(Qt.CursorShape.PointingHandCursor)
                card.setStyleSheet("""
                    QPushButton {
                        background-color: white;
                        border: 1px solid #DCE3EC;
                        border-radius: 12px;
                        padding: 15px;
                        text-align: left;
                        font-size: 14px;
                        font-weight: bold;
                    }
                    QPushButton:hover {
                        background-color: #E5EEE9;
                        border: 1px solid #37665C;
                    }
                """)
                card.clicked.connect(lambda checked=False, m=module: self.show_module(m))
                grid.addWidget(card, index // 2, index % 2)

            self.modules_layout.addLayout(grid)

        self.modules_layout.addStretch()

    # ==========================================
    # PAGE 2 : EXERCISES OF A MODULE
    # ==========================================

    def create_exercises_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(15)

        toolbar = QHBoxLayout()
        back_button = QPushButton("< Back to Modules")
        back_button.setCursor(Qt.CursorShape.PointingHandCursor)
        back_button.setStyleSheet("""
            QPushButton {
                background: transparent;
                color: #37665C;
                border: none;
                text-align: left;
                font-size: 14px;
                font-weight: bold;
            }
        """)
        back_button.clicked.connect(self.back_to_modules)
        toolbar.addWidget(back_button)
        toolbar.addStretch()

        self.add_exercise_button = QPushButton("+ Add Exercise")
        self.add_exercise_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_exercise_button.setStyleSheet("""
            QPushButton {
                background-color: #203653;
                color: white;
                border: none;
                border-radius: 8px;
                font-weight: bold;
                padding: 10px 16px;
            }
            QPushButton:hover {
                background-color: #304968;
            }
        """)
        self.add_exercise_button.clicked.connect(lambda: self.open_exercise_dialog())
        toolbar.addWidget(self.add_exercise_button)

        self.module_title = QLabel()
        self.module_title.setStyleSheet("font-size: 26px; font-weight: bold;")

        self.module_description = QLabel()
        self.module_description.setStyleSheet("color: #64748B; font-size: 14px;")

        layout.addLayout(toolbar)
        layout.addWidget(self.module_title)
        layout.addWidget(self.module_description)

        self.exercises_content = QVBoxLayout()
        self.exercises_content.setSpacing(12)

        self.exercises_container = QWidget()
        self.exercises_container.setLayout(self.exercises_content)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.exercises_container)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        layout.addWidget(scroll)
        self.pages.addWidget(page)

    def show_module(self, module):
        self.current_module_id = module[0]
        self.module_title.setText(module[1])
        self.module_description.setText(f"Exercises for {module[2]} · {module[3]}")

        while self.exercises_content.count():
            item = self.exercises_content.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        exercises = get_exercises_by_module(self.current_module_id)

        if not exercises:
            empty_label = QLabel("No exercises available in this module yet.")
            empty_label.setStyleSheet("""
                color: #64748B;
                font-size: 15px;
                padding: 25px;
                background-color: white;
                border-radius: 10px;
            """)
            self.exercises_content.addWidget(empty_label)
        else:
            for index, exercise in enumerate(exercises):
                card = QFrame()
                card.setStyleSheet("""
                    QFrame {
                        background-color: white;
                        border: 1px solid #DCE3EC;
                        border-radius: 10px;
                    }
                """)

                card_layout = QVBoxLayout(card)
                card_layout.setContentsMargins(18, 15, 18, 15)

                title = QLabel(f"{index + 1:02d} — {exercise[2]}")
                title.setStyleSheet("font-size: 16px; font-weight: bold; border: none;")

                meta = QLabel(f"Type: {exercise[3]} · Points: {exercise[10]}")
                meta.setStyleSheet("color: #64748B; font-size: 12px; border: none;")

                actions = QHBoxLayout()
                edit_btn = QPushButton("Edit")
                edit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
                edit_btn.clicked.connect(lambda checked=False, ex_id=exercise[0]: self.open_exercise_dialog(ex_id))

                delete_btn = QPushButton("Delete")
                delete_btn.setCursor(Qt.CursorShape.PointingHandCursor)
                delete_btn.setStyleSheet("QPushButton { color: #B42318; }")
                delete_btn.clicked.connect(lambda checked=False, ex_id=exercise[0]: self.delete_exercise(ex_id))

                export_btn = QPushButton("Export JSON")
                export_btn.setCursor(Qt.CursorShape.PointingHandCursor)
                export_btn.clicked.connect(lambda checked=False, ex_id=exercise[0]: self.export_exercise(ex_id))

                actions.addWidget(edit_btn)
                actions.addWidget(delete_btn)
                actions.addWidget(export_btn)
                actions.addStretch()

                card_layout.addWidget(title)
                card_layout.addWidget(meta)
                card_layout.addLayout(actions)
                self.exercises_content.addWidget(card)

        self.exercises_content.addStretch()
        self.pages.setCurrentIndex(1)

    def back_to_modules(self):
        self.load_modules()
        self.pages.setCurrentIndex(0)

    def open_exercise_dialog(self, exercise_id=None):
        dialog = QDialog(self)
        dialog.setWindowTitle("Add Exercise" if exercise_id is None else "Edit Exercise")
        dialog.resize(650, 580)

        form = QFormLayout(dialog)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)

        module_combo = QComboBox()
        modules = get_modules()
        for module in modules:
            module_combo.addItem(f"{module[1]} ({module[2]} · {module[3]})", module[0])

        if exercise_id is not None:
            exercise = get_exercise_by_id(exercise_id)
            if exercise is not None:
                index = module_combo.findData(exercise[1])
                if index >= 0:
                    module_combo.setCurrentIndex(index)
        elif self.current_module_id is not None:
            index = module_combo.findData(self.current_module_id)
            if index >= 0:
                module_combo.setCurrentIndex(index)

        title_field = QLineEdit()
        question_field = QTextEdit()
        question_field.setMaximumHeight(90)
        explanation_field = QTextEdit()
        explanation_field.setMaximumHeight(90)
        points_field = QSpinBox()
        points_field.setRange(1, 100)
        image_field = QLineEdit()
        image_field.setPlaceholderText("Optional image path")
        question_audio_field = QLineEdit()
        question_audio_field.setPlaceholderText("Optional question audio path")
        feedback_audio_field = QLineEdit()
        feedback_audio_field.setPlaceholderText("Optional feedback audio path")

        option_fields = []
        option_button_group = QButtonGroup(dialog)
        option_widgets = []
        for index in range(4):
            row_widget = QWidget()
            row_layout = QHBoxLayout(row_widget)
            row_layout.setContentsMargins(0, 0, 0, 0)
            radio = QRadioButton()
            radio.setChecked(index == 0)
            option_button_group.addButton(radio, index)
            text_field = QLineEdit()
            text_field.setPlaceholderText(f"Option {chr(65 + index)}")
            row_layout.addWidget(radio)
            row_layout.addWidget(text_field, 1)
            form.addRow(f"Option {chr(65 + index)}", row_widget)
            option_fields.append(text_field)
            option_widgets.append((radio, text_field))

        if exercise_id is not None:
            exercise = get_exercise_by_id(exercise_id)
            if exercise is not None:
                title_field.setText(exercise[2])
                question_field.setPlainText(exercise[5])
                explanation_field.setPlainText(exercise[9])
                points_field.setValue(exercise[10])
                image_field.setText(exercise[6] or "")
                question_audio_field.setText(exercise[7] or "")
                feedback_audio_field.setText(exercise[8] or "")
                options = get_exercise_options(exercise_id)
                correct_index = next((i for i, option in enumerate(options) if option[5] == 1), 0)
                for i, option in enumerate(options[:4]):
                    option_fields[i].setText(option[2])
                    if i == correct_index:
                        option_button_group.button(i).setChecked(True)
                if not options:
                    option_button_group.button(0).setChecked(True)

        form.addRow("Module", module_combo)
        form.addRow("Title", title_field)
        form.addRow("Question", question_field)
        form.addRow("Points", points_field)
        form.addRow("Explanation", explanation_field)
        form.addRow("Image path", image_field)
        form.addRow("Question audio", question_audio_field)
        form.addRow("Feedback audio", feedback_audio_field)

        buttons = QHBoxLayout()
        cancel_button = QPushButton("Cancel")
        cancel_button.clicked.connect(dialog.reject)

        save_button = QPushButton("Save Exercise")
        save_button.setStyleSheet("""
            QPushButton {
                background-color: #203653;
                color: white;
                border: none;
                border-radius: 8px;
                font-weight: bold;
                padding: 10px 16px;
            }
            QPushButton:hover {
                background-color: #304968;
            }
        """)

        def save_action():
            module_id = module_combo.currentData()
            title = title_field.text().strip()
            question = question_field.toPlainText().strip()
            explanation = explanation_field.toPlainText().strip()
            points = points_field.value()
            options = [field.text().strip() for field in option_fields]
            valid_options = [text for text in options if text]
            selected_correct = option_button_group.checkedId()
            if selected_correct is None:
                selected_correct = 0

            errors = validate_exercise_data(
                module_id,
                title,
                question,
                valid_options,
                selected_correct,
                points,
                explanation
            )
            if errors:
                QMessageBox.warning(dialog, "Validation error", "\n".join(errors))
                return

            if len(valid_options) < 2:
                QMessageBox.warning(dialog, "Validation error", "Add at least two valid answer options.")
                return

            if selected_correct not in [index for index, text in enumerate(options) if text.strip()]:
                QMessageBox.warning(dialog, "Validation error", "Select the correct answer from a filled option.")
                return

            payload = {
                "module_id": module_id,
                "title": title,
                "question": question,
                "options": [text for text in options if text.strip()],
                "correct_answer": selected_correct,
                "points": points,
                "explanation": explanation,
                "image_path": image_field.text().strip() or None,
                "audio_question_path": question_audio_field.text().strip() or None,
                "audio_feedback_path": feedback_audio_field.text().strip() or None,
            }

            try:
                if exercise_id is None:
                    created_id = add_exercise(
                        payload["module_id"],
                        payload["title"],
                        "mcq_single",
                        get_module_by_id(payload["module_id"])[3],
                        payload["question"],
                        payload["image_path"],
                        payload["audio_question_path"],
                        payload["audio_feedback_path"],
                        payload["explanation"],
                        payload["points"],
                        "teacher"
                    )
                    for index, option_text in enumerate(payload["options"]):
                        add_exercise_option(
                            created_id,
                            option_text,
                            is_correct=(payload["correct_answer"] == index),
                            option_order=index,
                            image_path=None,
                            audio_path=None,
                        )
                else:
                    update_exercise(
                        exercise_id,
                        payload["module_id"],
                        payload["title"],
                        "mcq_single",
                        get_module_by_id(payload["module_id"])[3],
                        payload["question"],
                        payload["image_path"],
                        payload["audio_question_path"],
                        payload["audio_feedback_path"],
                        payload["explanation"],
                        payload["points"],
                        "teacher"
                    )
                    delete_exercise_options(exercise_id)
                    for index, option_text in enumerate(payload["options"]):
                        add_exercise_option(
                            exercise_id,
                            option_text,
                            is_correct=(payload["correct_answer"] == index),
                            option_order=index,
                            image_path=None,
                            audio_path=None,
                        )
                self._refresh_dashboard()
                dialog.accept()
                self.load_modules()
                if self.current_module_id is not None:
                    module = get_module_by_id(self.current_module_id)
                    if module is not None:
                        self.show_module(module)
            except ValueError as exc:
                QMessageBox.warning(dialog, "Validation error", str(exc))

        save_button.clicked.connect(save_action)
        buttons.addWidget(cancel_button)
        buttons.addWidget(save_button)
        form.addRow("", buttons)

        dialog.exec()

    def delete_exercise(self, exercise_id):
        reply = QMessageBox.question(
            self,
            "Delete exercise",
            "Do you want to delete this exercise? This action cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            delete_exercise(exercise_id)
            self._refresh_dashboard()
            self.load_modules()
            if self.current_module_id is not None:
                module = get_module_by_id(self.current_module_id)
                if module is not None:
                    self.show_module(module)

    def export_exercise(self, exercise_id):
        try:
            payload = export_exercise_json(exercise_id)
            file_path, _ = QFileDialog.getSaveFileName(
                self,
                "Export exercise JSON",
                f"exercise_{exercise_id}.json",
                "JSON files (*.json)"
            )
            if not file_path:
                return
            import json
            with open(file_path, "w", encoding="utf-8") as file:
                json.dump(payload, file, ensure_ascii=False, indent=2)
            QMessageBox.information(self, "Export complete", "Exercise exported successfully.")
        except ValueError as exc:
            QMessageBox.warning(self, "Export error", str(exc))

    def retranslate(self):
        pass
