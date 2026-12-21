from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
                               QHBoxLayout, QLabel, QLineEdit, QRadioButton, QButtonGroup, QSpinBox, QTextEdit,
                               QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget, QPushButton)

from teacher_portal.core import media
from teacher_portal.database.repo import ValidationError
from teacher_portal.ui.style import BORDER, GREY, NAVY, NAVY_DARK
from teacher_portal.ui.widgets import warn


def _buttons(dlg, ctx):
    bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    bb.button(QDialogButtonBox.Ok).setText(ctx.tr("save"))
    bb.button(QDialogButtonBox.Cancel).setText(ctx.tr("cancel"))
    bb.accepted.connect(dlg.accept); bb.rejected.connect(dlg.reject)
    return bb


def subject_name(ctx, row):
    return row["name_" + ctx.settings.language]


class StudentDialog(QDialog):
    def __init__(self, ctx, student=None, parent=None):
        super().__init__(parent)
        self.ctx, self.student = ctx, student
        self.setWindowTitle(ctx.tr("student"))
        form = QFormLayout(self)
        self.name = QLineEdit(student["display_name"] if student else ""); self.name.setMaxLength(30)
        self.grade = QSpinBox(); self.grade.setRange(1, 6); self.grade.setValue(student["grade"] if student else 1)
        self.cls = QLineEdit(student["class_name"] if student else "")
        self.pin = QLineEdit(); self.pin.setMaxLength(6); self.pin.setPlaceholderText(ctx.tr("pin_hint"))
        self.pin.setEchoMode(QLineEdit.Password)
        self.clear_pin = QPushButton(ctx.tr("remove_pin")); self.clear_pin.setCheckable(True)
        for label, w in (("name", self.name), ("grade", self.grade), ("class", self.cls), ("pin", self.pin)):
            form.addRow(ctx.tr(label), w)
        if student and student["pin_sha256"]:
            form.addRow("", self.clear_pin)
        form.addRow(_buttons(self, ctx))

    def accept(self):
        try:
            if self.student:
                pin = "" if self.clear_pin.isChecked() else (self.pin.text() or None)
                self.ctx.repo.update_student(self.student["student_id"], self.name.text(), self.grade.value(),
                                             self.cls.text(), pin)
            else:
                self.ctx.repo.add_student(self.name.text(), self.grade.value(), self.cls.text(), self.pin.text())
        except ValidationError as e:
            warn(self, self.ctx.tr("error"), str(e)); return
        super().accept()


class ModuleDialog(QDialog):
    def __init__(self, ctx, module=None, parent=None):
        super().__init__(parent)
        self.ctx, self.module = ctx, module
        self.setWindowTitle(ctx.tr("module"))
        form = QFormLayout(self)
        self.subject = QComboBox()
        for s in ctx.repo.list_subjects():
            self.subject.addItem(subject_name(ctx, s), s["code"])
        self.grade = QSpinBox(); self.grade.setRange(1, 6)
        self.title = QLineEdit(); self.title.setMaxLength(80)
        self.desc = QTextEdit(); self.desc.setFixedHeight(80)
        if module:
            self.subject.setCurrentIndex(self.subject.findData(module["subject_code"]))
            self.grade.setValue(module["grade"]); self.title.setText(module["title"])
            self.desc.setPlainText(module["description"])
        for label, w in (("subject", self.subject), ("grade", self.grade), ("title", self.title), ("description", self.desc)):
            form.addRow(ctx.tr(label), w)
        form.addRow(_buttons(self, ctx))

    def accept(self):
        try:
            args = (self.subject.currentData(), self.grade.value(), self.title.text(), self.desc.toPlainText())
            if self.module:
                self.ctx.repo.update_module(self.module["module_id"], *args)
            else:
                self.ctx.repo.add_module(*args)
        except ValidationError as e:
            warn(self, self.ctx.tr("error"), str(e)); return
        super().accept()


class MediaPicker(QWidget):
    """Choose an image/audio file; it is validated and copied into the portal media store."""

    def __init__(self, ctx, kind, value=None):
        super().__init__()
        self.ctx, self.kind, self.value = ctx, kind, value
        lay = QHBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0)
        self.label = QLabel(value or ctx.tr("none"))
        choose = QPushButton(ctx.tr("choose")); choose.setObjectName("secondary")
        clear = QPushButton("✕"); clear.setObjectName("secondary"); clear.setFixedWidth(34)
        choose.clicked.connect(self._choose); clear.clicked.connect(self._clear)
        lay.addWidget(self.label, 1); lay.addWidget(choose); lay.addWidget(clear)

    def _choose(self):
        flt = "WAV (*.wav)" if self.kind == "audio" else "JPEG (*.jpg *.jpeg)"
        path, _ = QFileDialog.getOpenFileName(self, self.ctx.tr("choose"), "", flt)
        if not path:
            return
        try:
            self.value = media.import_media(self.ctx.repo, self.ctx.media_root, path)
            self.label.setText(Path(path).name)
        except media.MediaError as e:
            warn(self, self.ctx.tr("error"), str(e))

    def _clear(self):
        self.value = None
        self.label.setText(self.ctx.tr("none"))


class ExerciseDialog(QDialog):
    def __init__(self, ctx, exercise_id=None, module_id=None, parent=None):
        super().__init__(parent)
        self.ctx, self.exercise_id = ctx, exercise_id
        self.setWindowTitle(ctx.tr("exercise")); self.setMinimumWidth(560)
        ex, opts = (ctx.repo.get_exercise(exercise_id) if exercise_id else (None, []))
        form = QFormLayout(self)
        self.module = QComboBox()
        for m in ctx.repo.list_modules():
            self.module.addItem(f"{m['title']} ({m['subject_code']}, {m['grade']})", m["module_id"])
        target = ex["module_id"] if ex else module_id
        if target:
            self.module.setCurrentIndex(max(0, self.module.findData(target)))
        self.title = QLineEdit(ex["title"] if ex else ""); self.title.setMaxLength(80)
        self.question = QTextEdit(ex["question"] if ex else ""); self.question.setFixedHeight(70)
        self.points = QSpinBox(); self.points.setRange(1, 100); self.points.setValue(ex["points"] if ex else 1)
        self.explanation = QTextEdit(ex["explanation"] if ex else ""); self.explanation.setFixedHeight(60)
        form.addRow(ctx.tr("module"), self.module)
        form.addRow(ctx.tr("title"), self.title)
        form.addRow(ctx.tr("question"), self.question)
        self.group, self.opt_text, self.opt_audio = QButtonGroup(self), [], []
        for i in range(4):
            row = QHBoxLayout()
            radio = QRadioButton(); self.group.addButton(radio, i)
            text = QLineEdit(opts[i]["text"] if i < len(opts) else ""); text.setMaxLength(80)
            audio = MediaPicker(ctx, "audio", opts[i]["audio_path"] if i < len(opts) else None)
            row.addWidget(radio); row.addWidget(text, 2); row.addWidget(audio, 2)
            form.addRow(f"{ctx.tr('option')} {chr(65 + i)}", row)
            self.opt_text.append(text); self.opt_audio.append(audio)
        self.group.button(ex["correct_answer"] if ex else 0).setChecked(True)
        form.addRow("", QLabel(ctx.tr("correct_hint")))
        form.addRow(ctx.tr("points"), self.points)
        form.addRow(ctx.tr("explanation"), self.explanation)
        self.image = MediaPicker(ctx, "image", ex["image_path"] if ex else None)
        self.q_audio = MediaPicker(ctx, "audio", ex["question_audio"] if ex else None)
        self.ok_audio = MediaPicker(ctx, "audio", ex["feedback_correct_audio"] if ex else None)
        self.bad_audio = MediaPicker(ctx, "audio", ex["feedback_wrong_audio"] if ex else None)
        form.addRow(ctx.tr("image"), self.image)
        form.addRow(ctx.tr("question_audio"), self.q_audio)
        form.addRow(ctx.tr("feedback_correct_audio"), self.ok_audio)
        form.addRow(ctx.tr("feedback_wrong_audio"), self.bad_audio)
        form.addRow(_buttons(self, ctx))

    def accept(self):
        options = [{"text": t.text(), "audio": a.value} for t, a in zip(self.opt_text, self.opt_audio) if t.text().strip()]
        correct = self.group.checkedId()
        # correct index must refer to a non-empty option; map it after dropping empty ones
        kept = [i for i, t in enumerate(self.opt_text) if t.text().strip()]
        if correct not in kept:
            warn(self, self.ctx.tr("error"), self.ctx.tr("correct_hint")); return
        try:
            self.ctx.repo.save_exercise(
                exercise_id=self.exercise_id, module_id=self.module.currentData(), title=self.title.text(),
                question=self.question.toPlainText(), options=options, correct_answer=kept.index(correct),
                points=self.points.value(), explanation=self.explanation.toPlainText(),
                image_path=self.image.value, question_audio=self.q_audio.value,
                feedback_correct_audio=self.ok_audio.value, feedback_wrong_audio=self.bad_audio.value)
        except ValidationError as e:
            warn(self, self.ctx.tr("error"), str(e)); return
        super().accept()


class PackageSelectionDialog(QDialog):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.setWindowTitle(ctx.tr("export_package"))
        self.setObjectName("packageSelectionDialog")
        self.setMinimumSize(520, 460)
        self.setStyleSheet(f"""
            QDialog#packageSelectionDialog {{
                background-color: {GREY};
            }}
            QLabel#packageSelectionTitle {{
                color: {NAVY};
                font-size: 20px;
                font-weight: 700;
            }}
            QLabel#packageSelectionDescription {{
                color: {NAVY};
                font-size: 14px;
            }}
            QTreeWidget#packageSelectionTree {{
                background-color: white;
                color: {NAVY};
                border: 1px solid {BORDER};
                border-radius: 8px;
                padding: 6px;
                outline: none;
            }}
            QTreeWidget#packageSelectionTree::item {{
                color: {NAVY};
                padding: 8px 10px;
                border-bottom: 1px solid {GREY};
            }}
            QTreeWidget#packageSelectionTree::item:selected {{
                background-color: {GREY};
                color: {NAVY};
            }}
            QPushButton#packageSelectionExport {{
                background-color: {NAVY};
                color: white;
                border: none;
                border-radius: 6px;
                padding: 8px 18px;
                font-weight: 600;
            }}
            QPushButton#packageSelectionExport:hover {{
                background-color: {NAVY_DARK};
            }}
            QPushButton#packageSelectionExport:disabled {{
                background-color: #9aa1bd;
                color: white;
            }}
            QPushButton#packageSelectionCancel {{
                background-color: white;
                color: {NAVY};
                border: 1px solid {NAVY};
                border-radius: 6px;
                padding: 8px 18px;
            }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(12)
        title = QLabel(ctx.tr("export_package"))
        title.setObjectName("packageSelectionTitle")
        layout.addWidget(title)
        description = QLabel(ctx.tr("export_selection_help"))
        description.setObjectName("packageSelectionDescription")
        description.setWordWrap(True)
        layout.addWidget(description)
        self.tree = QTreeWidget()
        self.tree.setObjectName("packageSelectionTree")
        self.tree.setHeaderLabels([ctx.tr("module")])
        self.tree.setHeaderHidden(True)
        self.tree.setUniformRowHeights(True)
        self.tree.setIndentation(24)
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        for module in ctx.repo.list_modules():
            module_item = QTreeWidgetItem(self.tree, [module["title"]])
            module_item.setFlags(
                module_item.flags() | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsAutoTristate
            )
            module_item.setCheckState(0, Qt.CheckState.Unchecked)
            module_item.setData(0, Qt.ItemDataRole.UserRole, module["module_id"])
            module_item.setBackground(0, QColor(GREY))
            module_font = QFont(module_item.font(0))
            module_font.setBold(True)
            module_item.setFont(0, module_font)
            for exercise in ctx.repo.list_exercises(module_id=module["module_id"]):
                exercise_item = QTreeWidgetItem(module_item, [exercise["title"]])
                exercise_item.setFlags(exercise_item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                exercise_item.setCheckState(0, Qt.CheckState.Unchecked)
                exercise_item.setData(0, Qt.ItemDataRole.UserRole, exercise["exercise_id"])
        layout.addWidget(self.tree, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.export_button = buttons.button(QDialogButtonBox.Ok)
        self.export_button.setObjectName("packageSelectionExport")
        self.export_button.setText(ctx.tr("export_selection_action"))
        cancel_button = buttons.button(QDialogButtonBox.Cancel)
        cancel_button.setObjectName("packageSelectionCancel")
        cancel_button.setText(ctx.tr("cancel"))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.tree.itemChanged.connect(self._selection_changed)
        self._selection_changed()

    def exercise_ids_by_module(self):
        selection = {}
        for index in range(self.tree.topLevelItemCount()):
            module_item = self.tree.topLevelItem(index)
            exercise_ids = [
                module_item.child(child_index).data(0, Qt.ItemDataRole.UserRole)
                for child_index in range(module_item.childCount())
                if module_item.child(child_index).checkState(0) == Qt.CheckState.Checked
            ]
            if exercise_ids:
                selection[module_item.data(0, Qt.ItemDataRole.UserRole)] = exercise_ids
        return selection

    def _selection_changed(self, *_):
        self.export_button.setEnabled(bool(self.exercise_ids_by_module()))

    def accept(self):
        if not self.exercise_ids_by_module():
            warn(self, self.ctx.tr("error"), self.ctx.tr("export_selection_empty"))
            return
        super().accept()
