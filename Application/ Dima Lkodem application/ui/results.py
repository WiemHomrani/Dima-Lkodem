from PySide6.QtCore import Qt, QDate
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QFrame, QTableWidget,
    QTableWidgetItem, QHeaderView,
    QComboBox, QDateEdit, QSizePolicy
)

from core.database import get_filtered_results, get_result_statistics, get_students, get_modules


class ResultsPage(QWidget):

    def __init__(self):
        super().__init__()

        self.setStyleSheet("""
            QWidget {
                background-color: #F7F9FC;
                color: #263248;
                font-family: Arial;
            }

            QFrame#card {
                background-color: white;
                border: 1px solid #E8EDF4;
                border-radius: 12px;
            }

            QTableWidget {
                background-color: white;
                border: none;
                gridline-color: #EDF0F5;
                border-radius: 8px;
            }

            QHeaderView::section {
                background-color: #F3F6FA;
                color: #53627A;
                padding: 12px;
                border: none;
                font-weight: bold;
            }

            QComboBox, QDateEdit {
                background-color: white;
                border: 1px solid #D9E2EC;
                border-radius: 8px;
                padding: 6px 10px;
            }
        """)

        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(25, 25, 25, 25)
        self.main_layout.setSpacing(20)

        title = QLabel("Student Results")
        title.setStyleSheet("font-size: 25px; font-weight: bold;")

        subtitle = QLabel("Track students' exercise performance and progress.")
        subtitle.setStyleSheet("color: #8793A5; font-size: 13px;")

        self.main_layout.addWidget(title)
        self.main_layout.addWidget(subtitle)

        self.create_filters()
        self._is_updating_filters = False
        self.create_summary()
        self.create_results_table()
        self._populate_filters()
        self.refresh_results()

    def create_filters(self):
        filter_bar = QHBoxLayout()
        filter_bar.setSpacing(12)

        self.student_filter = QComboBox()
        self.subject_filter = QComboBox()
        self.date_from_filter = QDateEdit(QDate.currentDate().addMonths(-1))
        self.date_to_filter = QDateEdit(QDate.currentDate())
        self.date_from_filter.setCalendarPopup(True)
        self.date_to_filter.setCalendarPopup(True)

        self.student_filter.setPlaceholderText("Student")
        self.subject_filter.setPlaceholderText("Subject")

        self.student_filter.currentIndexChanged.connect(self.refresh_results)
        self.subject_filter.currentIndexChanged.connect(self.refresh_results)
        self.date_from_filter.dateChanged.connect(self.refresh_results)
        self.date_to_filter.dateChanged.connect(self.refresh_results)

        self.student_filter.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.subject_filter.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.date_from_filter.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.date_to_filter.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        filter_bar.addWidget(QLabel("Student"))
        filter_bar.addWidget(self.student_filter)
        filter_bar.addWidget(QLabel("Subject"))
        filter_bar.addWidget(self.subject_filter)
        filter_bar.addWidget(QLabel("From"))
        filter_bar.addWidget(self.date_from_filter)
        filter_bar.addWidget(QLabel("To"))
        filter_bar.addWidget(self.date_to_filter)
        filter_bar.addStretch()

        self.main_layout.addLayout(filter_bar)

    def create_summary(self):
        self.summary_layout = QHBoxLayout()
        self.summary_layout.setSpacing(15)

        self.total_label = self.create_stat_card("Total Attempts", "0")
        self.correct_label = self.create_stat_card("Correct Answers", "0")
        self.success_label = self.create_stat_card("Success Rate", "0%")
        self.performance_label = self.create_stat_card("Student Performance", "0%")

        for card in (self.total_label, self.correct_label, self.success_label, self.performance_label):
            self.summary_layout.addWidget(card)

        self.main_layout.addLayout(self.summary_layout)

    def create_stat_card(self, title, value):
        card = QFrame()
        card.setObjectName("card")

        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 15, 18, 15)

        title_label = QLabel(title)
        title_label.setStyleSheet("color: #8793A5; font-size: 12px;")

        value_label = QLabel(value)
        value_label.setStyleSheet("font-size: 25px; font-weight: bold;")

        layout.addWidget(title_label)
        layout.addWidget(value_label)

        card.value_label = value_label
        return card

    def create_results_table(self):
        card = QFrame()
        card.setObjectName("card")

        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 18, 18, 18)

        heading = QLabel("Recent Exercise Results")
        heading.setStyleSheet("font-size: 16px; font-weight: bold;")

        self.table = QTableWidget()
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels([
            "Student",
            "Exercise",
            "Subject",
            "Score",
            "Max Score",
            "Status",
            "Date",
        ])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.verticalHeader().setVisible(False)

        layout.addWidget(heading)
        layout.addWidget(self.table)
        self.main_layout.addWidget(card)

    def _populate_filters(self):
        self._is_updating_filters = True
        try:
            students = get_students()
            subjects = sorted({module[2] for module in get_modules()})

            self.student_filter.clear()
            self.student_filter.addItem("All students", "")
            for student in students:
                display = f"{student[1]} {student[2]}".strip()
                self.student_filter.addItem(display, student[0])

            self.subject_filter.clear()
            self.subject_filter.addItem("All subjects", "")
            for subject in subjects:
                self.subject_filter.addItem(subject, subject)
        finally:
            self._is_updating_filters = False

    def refresh_results(self):
        if self._is_updating_filters:
            return

        student_id = self.student_filter.currentData() or ""
        subject = self.subject_filter.currentData() or ""
        date_from = self.date_from_filter.date().toString("yyyy-MM-dd")
        date_to = self.date_to_filter.date().toString("yyyy-MM-dd")

        rows = get_filtered_results(
            student_id=student_id,
            subject=subject,
            date_from=date_from,
            date_to=date_to,
        )
        stats = get_result_statistics(rows)

        self.total_label.value_label.setText(str(stats["total_attempts"]))
        self.correct_label.value_label.setText(str(stats["correct_answers"]))
        self.success_label.value_label.setText(f"{stats['success_rate']:.1f}%")
        self.performance_label.value_label.setText(f"{stats['student_performance']:.1f}%")

        if not rows:
            self.table.setRowCount(1)
            self.table.setColumnCount(7)
            self.table.clearContents()
            self.table.setSpan(0, 0, 1, 7)
            empty_item = QTableWidgetItem("No results available for the selected filters.")
            empty_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(0, 0, empty_item)
            return

        self.table.setRowCount(len(rows))

        for row_index, row in enumerate(rows):
            student_name = f"{row[2]} {row[3]}".strip()
            exercise_name = row[5] or "Unknown exercise"
            subject_name = row[7] or "Unknown subject"
            score = row[9] or 0
            max_score = row[10] or 0
            is_correct = bool(row[8])
            completed_at = str(row[11]).split(" ")[0] if row[11] else "-"

            values = [
                student_name,
                exercise_name,
                subject_name,
                str(score),
                str(max_score),
                "Correct" if is_correct else "Incorrect",
                completed_at,
            ]

            for col_index, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(row_index, col_index, item)
