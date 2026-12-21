from pathlib import Path

from PySide6.QtCore import QDate, QTimer, Qt
from PySide6.QtWidgets import (QApplication, QComboBox, QDateEdit, QDialog, QFileDialog, QGridLayout,
                               QHBoxLayout, QLabel, QLineEdit, QProgressDialog, QTextEdit, QVBoxLayout, QWidget)

from teacher_portal.core import packager
from teacher_portal.core import protocol as P
from teacher_portal.core.results_import import import_results
from teacher_portal.core.serial_ports import SerialPortEnumerationError, enumerate_serial_ports
from teacher_portal.core.sync import FrameTransport, SerialLink, SyncClient, SyncError
from teacher_portal.ui.dialogs import (ExerciseDialog, ModuleDialog, PackageSelectionDialog, StudentDialog,
                                       subject_name)
from teacher_portal.ui.widgets import (StatCard, button, confirm, fill_table, info, make_table, page_header,
                                       selected_key, warn)


class Page(QWidget):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self.title = QLabel(); self.title.setObjectName("title")
        self.title.setMinimumWidth(220)
        ctx.data_changed.connect(self.refresh)

    def tr(self, key, **kw):
        return self.ctx.tr(key, **kw)

    def retranslate(self):
        self.refresh()

    def refresh(self):
        pass


class DashboardPage(Page):
    def __init__(self, ctx):
        super().__init__(ctx)
        lay = QVBoxLayout(self)
        lay.addLayout(page_header(self.title))
        grid = QGridLayout()
        self.cards = [StatCard() for _ in range(5)]
        for i, c in enumerate(self.cards):
            grid.addWidget(c, 0, i)
        lay.addLayout(grid)
        self.sync_label = QLabel()
        self.recent_title = QLabel(); self.recent_title.setObjectName("title")
        self.table = make_table()
        lay.addWidget(self.sync_label); lay.addWidget(self.recent_title); lay.addWidget(self.table, 1)

    def refresh(self):
        s = self.ctx.repo.dashboard_stats()
        self.title.setText(self.tr("dashboard"))
        values = [s["students"], s["modules"], s["exercises"], s["completed"], f"{s['success_rate']:.0f}%"]
        labels = ["total_students", "total_modules", "total_exercises", "completed_activities", "success_rate"]
        for c, v, k in zip(self.cards, values, labels):
            c.value.setText(str(v)); c.label.setText(self.tr(k))
        ls = s["last_sync"]
        self.sync_label.setText(self.tr("sync_status") + ": " + (
            f"{ls['at'][:16].replace('T', ' ')} - {ls['status']}" if ls else self.tr("never_synced")))
        self.recent_title.setText(self.tr("recent_activity"))
        fill_table(self.table, [self.tr("student"), self.tr("exercise"), self.tr("score"), self.tr("date")],
                   [[r["display_name"], r["exercise_id"], f"{r['score']}/{r['max_points']}", r["completed_at"][:16].replace("T", " ")]
                    for r in s["recent"]])


class StudentsPage(Page):
    def __init__(self, ctx):
        super().__init__(ctx)
        self.keys = []
        lay = QVBoxLayout(self)
        self.add_b, self.edit_b = button(""), button("", secondary=True)
        self.prof_b, self.del_b = button("", secondary=True), button("", danger=True)
        lay.addLayout(page_header(self.title, self.add_b, self.edit_b, self.prof_b, self.del_b))
        self.search = QLineEdit(); self.search.textChanged.connect(self.refresh)
        self.table = make_table()
        lay.addWidget(self.search); lay.addWidget(self.table, 1)
        self.add_b.clicked.connect(self.add); self.edit_b.clicked.connect(self.edit)
        self.del_b.clicked.connect(self.delete); self.prof_b.clicked.connect(self.profile)
        self.table.doubleClicked.connect(self.profile)

    def refresh(self):
        self.title.setText(self.tr("students"))
        for b, k in ((self.add_b, "add"), (self.edit_b, "edit"), (self.prof_b, "profile"), (self.del_b, "delete")):
            b.setText(self.tr(k))
        self.search.setPlaceholderText(self.tr("search"))
        rows = self.ctx.repo.list_students(self.search.text())
        self.keys = [r["student_id"] for r in rows]
        fill_table(self.table, [self.tr("id"), self.tr("name"), self.tr("grade"), self.tr("class")],
                   [[r["student_id"], r["display_name"], r["grade"], r["class_name"]] for r in rows])

    def add(self):
        if StudentDialog(self.ctx, parent=self).exec():
            self.ctx.notify()

    def edit(self):
        sid = selected_key(self.table, self.keys)
        if sid and StudentDialog(self.ctx, self.ctx.repo.get_student(sid), self).exec():
            self.ctx.notify()

    def delete(self):
        sid = selected_key(self.table, self.keys)
        if sid and confirm(self, self.tr("delete"), self.tr("confirm_delete_student")):
            self.ctx.repo.delete_student(sid); self.ctx.notify()

    def profile(self):
        sid = selected_key(self.table, self.keys)
        if sid:
            ProfileDialog(self.ctx, sid, self).exec()


class ProfileDialog(QDialog):
    def __init__(self, ctx, student_id, parent=None):
        super().__init__(parent)
        self.setMinimumSize(640, 420)
        st = ctx.repo.get_student(student_id)
        prog = ctx.repo.student_progress(student_id)
        self.setWindowTitle(st["display_name"])
        lay = QVBoxLayout(self)
        head = QLabel(f"<b>{st['display_name']}</b> - {ctx.tr('id')}: {st['student_id']} - "
                      f"{ctx.tr('grade')} {st['grade']} {st['class_name']}")
        stats = QLabel(
            f"{ctx.tr('success_rate')}: {prog['success_rate']:.0f}%   |   {ctx.tr('average_score')}: {prog['average_score']:.1f}   |   "
            f"{ctx.tr('completion_rate')}: {prog['completion_rate']:.0f}% ({prog['exercises_done']}/{prog['exercises_available']})")
        table = make_table()
        rows = ctx.repo.list_results(student_id=student_id)
        fill_table(table, [ctx.tr("date"), ctx.tr("exercise"), ctx.tr("module"), ctx.tr("score"), ctx.tr("attempt")],
                   [[r["completed_at"][:16].replace("T", " "), r["exercise_title"] or r["exercise_id"],
                     r["module_title"] or r["module_id"], f"{r['score']}/{r['max_points']}", r["attempt"]] for r in rows])
        lay.addWidget(head); lay.addWidget(stats); lay.addWidget(table, 1)


class ModulesPage(Page):
    def __init__(self, ctx):
        super().__init__(ctx)
        self.keys = []
        lay = QVBoxLayout(self)
        self.add_b, self.edit_b, self.del_b = button(""), button("", secondary=True), button("", danger=True)
        lay.addLayout(page_header(self.title, self.add_b, self.edit_b, self.del_b))
        row = QHBoxLayout()
        self.search = QLineEdit(); self.subject = QComboBox()
        row.addWidget(self.search, 2); row.addWidget(self.subject, 1)
        self.table = make_table()
        lay.addLayout(row); lay.addWidget(self.table, 1)
        self.search.textChanged.connect(self.refresh); self.subject.currentIndexChanged.connect(self.refresh)
        self.add_b.clicked.connect(self.add); self.edit_b.clicked.connect(self.edit); self.del_b.clicked.connect(self.delete)
        self._filling = False

    def refresh(self):
        if self._filling:
            return
        self._filling = True
        cur = self.subject.currentData()
        self.subject.clear(); self.subject.addItem(self.tr("all_subjects"), "")
        for s in self.ctx.repo.list_subjects():
            self.subject.addItem(subject_name(self.ctx, s), s["code"])
        self.subject.setCurrentIndex(max(0, self.subject.findData(cur or "")))
        self._filling = False
        self.title.setText(self.tr("modules"))
        for b, k in ((self.add_b, "add"), (self.edit_b, "edit"), (self.del_b, "delete")):
            b.setText(self.tr(k))
        self.search.setPlaceholderText(self.tr("search"))
        rows = self.ctx.repo.list_modules(self.search.text(), self.subject.currentData() or "")
        self.keys = [r["module_id"] for r in rows]
        names = {s["code"]: subject_name(self.ctx, s) for s in self.ctx.repo.list_subjects()}
        fill_table(self.table, [self.tr("subject"), self.tr("grade"), self.tr("title"), self.tr("exercises"), self.tr("version")],
                   [[names[r["subject_code"]], r["grade"], r["title"], r["exercise_count"], r["module_version"]] for r in rows])

    def add(self):
        if ModuleDialog(self.ctx, parent=self).exec():
            self.ctx.notify()

    def edit(self):
        mid = selected_key(self.table, self.keys)
        if mid and ModuleDialog(self.ctx, self.ctx.repo.get_module(mid), self).exec():
            self.ctx.notify()

    def delete(self):
        mid = selected_key(self.table, self.keys)
        if mid and confirm(self, self.tr("delete"), self.tr("confirm_delete_module")):
            self.ctx.repo.delete_module(mid); self.ctx.notify()


class ExercisesPage(Page):
    def __init__(self, ctx):
        super().__init__(ctx)
        self.keys = []
        lay = QVBoxLayout(self)
        self.add_b, self.edit_b, self.del_b = button(""), button("", secondary=True), button("", danger=True)
        lay.addLayout(page_header(self.title, self.add_b, self.edit_b, self.del_b))
        row = QHBoxLayout()
        self.search = QLineEdit(); self.module = QComboBox()
        row.addWidget(self.search, 2); row.addWidget(self.module, 2)
        self.table = make_table()
        lay.addLayout(row); lay.addWidget(self.table, 1)
        self.search.textChanged.connect(self.refresh); self.module.currentIndexChanged.connect(self.refresh)
        self.add_b.clicked.connect(self.add); self.edit_b.clicked.connect(self.edit); self.del_b.clicked.connect(self.delete)
        self.table.doubleClicked.connect(self.edit)
        self._filling = False

    def refresh(self):
        if self._filling:
            return
        self._filling = True
        cur = self.module.currentData()
        self.module.clear(); self.module.addItem(self.tr("all_modules"), "")
        for m in self.ctx.repo.list_modules():
            self.module.addItem(m["title"], m["module_id"])
        self.module.setCurrentIndex(max(0, self.module.findData(cur or "")))
        self._filling = False
        self.title.setText(self.tr("exercises"))
        for b, k in ((self.add_b, "add"), (self.edit_b, "edit"), (self.del_b, "delete")):
            b.setText(self.tr(k))
        self.search.setPlaceholderText(self.tr("search"))
        rows = self.ctx.repo.list_exercises(self.module.currentData() or "", self.search.text())
        self.keys = [r["exercise_id"] for r in rows]
        fill_table(self.table, [self.tr("module"), self.tr("title"), self.tr("question"), self.tr("points")],
                   [[r["module_title"], r["title"], r["question"], r["points"]] for r in rows])

    def add(self):
        if not self.ctx.repo.list_modules():
            warn(self, self.tr("error"), self.tr("need_module_first")); return
        if ExerciseDialog(self.ctx, module_id=self.module.currentData() or None, parent=self).exec():
            self.ctx.notify()

    def edit(self):
        eid = selected_key(self.table, self.keys)
        if eid and ExerciseDialog(self.ctx, exercise_id=eid, parent=self).exec():
            self.ctx.notify()

    def delete(self):
        eid = selected_key(self.table, self.keys)
        if eid and confirm(self, self.tr("delete"), self.tr("confirm_delete_exercise")):
            self.ctx.repo.delete_exercise(eid); self.ctx.notify()


class ResultsPage(Page):
    def __init__(self, ctx):
        super().__init__(ctx)
        lay = QVBoxLayout(self)
        self.import_b = button("")
        lay.addLayout(page_header(self.title, self.import_b))
        f = QHBoxLayout()
        self.student, self.subject, self.module = QComboBox(), QComboBox(), QComboBox()
        self.use_dates = QComboBox()
        self.d_from, self.d_to = QDateEdit(QDate.currentDate().addMonths(-12)), QDateEdit(QDate.currentDate())
        for d in (self.d_from, self.d_to):
            d.setCalendarPopup(True)
        self.use_dates.addItem("", False); self.use_dates.addItem("", True)
        for w in (self.student, self.subject, self.module, self.use_dates, self.d_from, self.d_to):
            f.addWidget(w)
        self.summary = QLabel()
        self.table = make_table()
        lay.addLayout(f); lay.addWidget(self.summary); lay.addWidget(self.table, 1)
        for w in (self.student, self.subject, self.module, self.use_dates):
            w.currentIndexChanged.connect(self.refresh)
        for d in (self.d_from, self.d_to):
            d.dateChanged.connect(self.refresh)
        self.import_b.clicked.connect(self.import_file)
        self._filling = False

    def _fill_combo(self, combo, all_label, items):
        cur = combo.currentData()
        combo.clear(); combo.addItem(all_label, "")
        for label, data in items:
            combo.addItem(label, data)
        combo.setCurrentIndex(max(0, combo.findData(cur or "")))

    def refresh(self):
        if self._filling:
            return
        self._filling = True
        repo = self.ctx.repo
        self._fill_combo(self.student, self.tr("all_students"), [(s["display_name"], s["student_id"]) for s in repo.list_students()])
        self._fill_combo(self.subject, self.tr("all_subjects"), [(subject_name(self.ctx, s), s["code"]) for s in repo.list_subjects()])
        self._fill_combo(self.module, self.tr("all_modules"), [(m["title"], m["module_id"]) for m in repo.list_modules()])
        self.use_dates.setItemText(0, self.tr("all_dates")); self.use_dates.setItemText(1, self.tr("date_range"))
        self._filling = False
        self.title.setText(self.tr("results")); self.import_b.setText(self.tr("import_results"))
        dated = bool(self.use_dates.currentData())
        self.d_from.setEnabled(dated); self.d_to.setEnabled(dated)
        rows = repo.list_results(self.student.currentData() or "", self.subject.currentData() or "",
                                 self.module.currentData() or "",
                                 self.d_from.date().toString("yyyy-MM-dd") if dated else "",
                                 self.d_to.date().toString("yyyy-MM-dd") if dated else "")
        s = repo.summarize(rows)
        self.summary.setText(f"{self.tr('attempts')}: {s['count']}   |   {self.tr('success_rate')}: {s['success_rate']:.0f}%   |   "
                             f"{self.tr('average_score')}: {s['average_score']:.1f}")
        names = {x["code"]: subject_name(self.ctx, x) for x in repo.list_subjects()}
        letter = lambda i: chr(65 + i)
        fill_table(self.table,
                   [self.tr("student"), self.tr("exercise"), self.tr("module"), self.tr("subject"), self.tr("selected_answer"),
                    self.tr("correct_answer"), self.tr("score"), self.tr("max_points"), self.tr("date"), self.tr("attempt")],
                   [[r["student_name"], r["exercise_title"] or r["exercise_id"], r["module_title"] or r["module_id"],
                     names.get(r["subject_code"], r["subject_code"]), letter(r["selected_answer"]), letter(r["correct_answer"]),
                     r["score"], r["max_points"], r["completed_at"][:16].replace("T", " "), r["attempt"]] for r in rows])

    def import_file(self):
        path, _ = QFileDialog.getOpenFileName(self, self.tr("import_results"), "", "JSONL (*.jsonl);;All (*)")
        if path:
            show_import_report(self, self.ctx, import_results(self.ctx.repo, path), "file")


def show_import_report(parent, ctx, report, transport):
    ctx.repo.log_sync("from_box", transport, "ok" if report.ok else "rejected", None,
                      f"{report.imported} imported, {report.duplicates} duplicates, {len(report.rejected)} rejected")
    ctx.notify()
    if report.ok:
        info(parent, ctx.tr("import_results"), ctx.tr("import_summary", imported=report.imported, duplicates=report.duplicates))
    else:
        lines = "\n".join(f"#{n}: {why}" for n, why in report.rejected[:8])
        warn(parent, ctx.tr("import_results"), ctx.tr("import_rejected") + "\n" + lines)


class SyncPage(Page):
    def __init__(self, ctx):
        super().__init__(ctx)
        lay = QVBoxLayout(self)
        lay.addLayout(page_header(self.title))
        self.export_b, self.validate_b = button(""), button("", secondary=True)
        self.import_b = button("", secondary=True)
        row = QHBoxLayout()
        for b in (self.export_b, self.validate_b, self.import_b):
            row.addWidget(b)
        row.addStretch(1)
        self.usb_label = QLabel(); self.usb_label.setWordWrap(True)
        self.port = QComboBox()
        self.port.setMinimumWidth(240)
        self.refresh_ports_b = button("", secondary=True)
        self.send_b, self.pull_b = button("", secondary=True), button("", secondary=True)
        self.student_label = QLabel()
        self.student_label.setText(self.tr("student_for_box"))
        self.student_combo = QComboBox()
        self.student_combo.setMinimumWidth(280)
        self.last_pkg = None
        self.client = None
        self.client_port = None
        self.connected_port = None
        self._connection_status_key = None
        self._connection_status_values = {}
        self._port_placeholder_key = None
        urow = QHBoxLayout()
        urow.addWidget(self.port, 1); urow.addWidget(self.refresh_ports_b)
        urow.addWidget(self.send_b); urow.addWidget(self.pull_b)
        student_row = QHBoxLayout()
        student_row.addWidget(self.student_label)
        student_row.addWidget(self.student_combo, 1)
        self.connection_status = QLabel(); self.connection_status.setWordWrap(True)
        self.status = QLabel(); self.status.setWordWrap(True)
        self.table = make_table()
        lay.addLayout(row); lay.addWidget(self.usb_label); lay.addLayout(student_row); lay.addLayout(urow)
        lay.addWidget(self.connection_status); lay.addWidget(self.status); lay.addWidget(self.table, 1)
        self.export_b.clicked.connect(self.export_package); self.validate_b.clicked.connect(self.validate_folder)
        self.import_b.clicked.connect(self.import_file)
        self.send_b.clicked.connect(self.usb_send); self.pull_b.clicked.connect(self.usb_pull)
        self.refresh_ports_b.clicked.connect(self.refresh_ports)
        self.port.currentIndexChanged.connect(self._port_changed)
        self.port_timer = QTimer(self)
        self.port_timer.setInterval(2000)
        self.port_timer.timeout.connect(self.refresh_ports)
        self.port_timer.start()
        self._refresh_students()
        self.refresh_ports()

    def _set_connection_status(self, key, **values):
        self._connection_status_key = key
        self._connection_status_values = values
        self.connection_status.setText(self.tr(key, **values))

    def refresh_ports(self):
        previous = self.port.currentData()
        was_connected = self.connected_port
        try:
            ports = enumerate_serial_ports()
        except SerialPortEnumerationError as exc:
            self._close_client()
            self.port.clear()
            self._port_placeholder_key = "serial_dependency_missing"
            self.port.addItem(self.tr(self._port_placeholder_key), None)
            self._set_connection_status("connection_error", error=str(exc))
            return
        except Exception as exc:
            self._close_client()
            self.port.clear()
            self._port_placeholder_key = "no_serial_devices"
            self.port.addItem(self.tr(self._port_placeholder_key), None)
            self._set_connection_status("connection_error", error=str(exc))
            return

        available = {device for device, _ in ports}
        self._port_placeholder_key = "no_serial_devices" if not ports else (
            "select_serial_port" if len(ports) > 1 else None)
        self.port.blockSignals(True)
        self.port.clear()
        if len(ports) > 1:
            self.port.addItem(self.tr("select_serial_port"), None)
        for device, description in ports:
            self.port.addItem(f"{device} – {description}", device)
        if not ports:
            self.port.addItem(self.tr(self._port_placeholder_key), None)
        if previous in available:
            selected = previous
        elif len(ports) == 1:
            selected = ports[0][0]
        else:
            selected = None
        if selected is not None:
            self.port.setCurrentIndex(self.port.findData(selected))
        self.port.blockSignals(False)

        if was_connected and was_connected not in available:
            self._close_client()
            self._set_connection_status("disconnected")
        elif previous and previous not in available:
            self._close_client()
            self._set_connection_status("disconnected")
        elif self.connected_port and self.connected_port in available:
            self._set_connection_status("connected")
        elif not ports:
            self._close_client()
            self._set_connection_status("no_device_detected")
        elif len(ports) > 1 and not selected:
            self._set_connection_status("select_serial_port")
        elif selected:
            self._set_connection_status("device_detected", port=selected)

    def _port_changed(self):
        selected = self.port.currentData()
        if self.client_port and selected != self.client_port:
            self._close_client()
        if selected:
            self.connected_port = None
            self._set_connection_status("device_detected", port=selected)
        else:
            self.connected_port = None
            key = "select_serial_port" if self._port_placeholder_key == "select_serial_port" else "no_device_detected"
            self._set_connection_status(key)

    def _close_client(self):
        client, self.client = self.client, None
        self.client_port = None
        self.connected_port = None
        if client:
            try:
                client.close()
            except Exception as exc:
                self._set_connection_status("connection_error", error=str(exc))

    def closeEvent(self, event):
        self.port_timer.stop()
        self._close_client()
        super().closeEvent(event)

    def refresh(self):
        self.title.setText(self.tr("sync"))
        self.export_b.setText(self.tr("export_package")); self.validate_b.setText(self.tr("validate_package"))
        self.import_b.setText(self.tr("import_results"))
        self.refresh_ports_b.setText(self.tr("refresh_ports"))
        self.send_b.setText(self.tr("usb_send")); self.pull_b.setText(self.tr("usb_pull"))
        self.usb_label.setText(self.tr("usb_untested"))
        self.student_label.setText(self.tr("student_for_box"))
        self._refresh_students()
        if self._connection_status_key:
            self.connection_status.setText(
                self.tr(self._connection_status_key, **self._connection_status_values)
            )
        if self._port_placeholder_key and self.port.count() and self.port.itemData(0) is None:
            self.port.setItemText(0, self.tr(self._port_placeholder_key))
        rows = self.ctx.repo.conn.execute("SELECT * FROM sync_history ORDER BY id DESC LIMIT 100").fetchall()
        fill_table(self.table, [self.tr("date"), self.tr("direction"), self.tr("transport"), self.tr("device"), self.tr("status"), self.tr("details")],
                   [[r["at"][:16].replace("T", " "), r["direction"], r["transport"], r["device_id"] or "", r["status"], r["details"]] for r in rows])

    def _refresh_students(self):
        selected_id = self.student_combo.currentData()
        students = self.ctx.repo.list_students()
        self.student_combo.blockSignals(True)
        self.student_combo.clear()
        self.student_combo.addItem(self.tr("select_student"), None)
        for student in students:
            label = f"{student['display_name']} ({student['student_id']})"
            self.student_combo.addItem(label, student["student_id"])
        if selected_id is not None:
            index = self.student_combo.findData(selected_id)
            if index >= 0:
                self.student_combo.setCurrentIndex(index)
        self.student_combo.setEnabled(bool(students))
        self.student_combo.blockSignals(False)

    def export_package(self):
        student_id = self.student_combo.currentData()
        if not student_id:
            warn(self, self.tr("error"), self.tr("select_student_required"))
            return
        selection_dialog = PackageSelectionDialog(self.ctx, self)
        if selection_dialog.exec() != QDialog.DialogCode.Accepted:
            return
        exercise_ids_by_module = selection_dialog.exercise_ids_by_module()
        if not any(exercise_ids_by_module.values()):
            warn(self, self.tr("error"), self.tr("export_selection_empty"))
            return

        self.status.setText(self.tr("transfer_preparing"))
        QApplication.processEvents()
        try:
            nxt = self.ctx.repo.next_package_version()
            packages_dir = self.ctx.data_dir / "outgoing_packages"
            target = packages_dir / f"dima_package_v{nxt}"
            suffix = 1
            while target.exists():
                target = packages_dir / f"dima_package_v{nxt}_{suffix}"
                suffix += 1
            packager.build_package(
                self.ctx.repo, self.ctx.media_root, target,
                exercise_ids_by_module=exercise_ids_by_module)
        except (packager.PackageError, OSError) as e:
            message = "\n".join(e.problems[:8]) if isinstance(e, packager.PackageError) else str(e)
            warn(self, self.tr("error"), message)
            return
        self.last_pkg = target
        self.refresh_ports()
        if not self.port.currentData():
            message = self.tr("transfer_device_unavailable_saved",
                              error=self.connection_status.text(), path=str(target))
            self.status.setText(message)
            warn(self, self.tr("error"), message)
            return
        client = self._begin_usb_operation()
        if client is None:
            message = self.tr("transfer_device_unavailable_saved",
                              error=self.connection_status.text(), path=str(target))
            self.status.setText(message)
            warn(self, self.tr("error"), message)
            return
        error = self._send_package_with_progress(client, target, student_id)
        self._finish_usb_operation(client, error)
        self.ctx.notify()
        if error:
            warn(self, self.tr("sync_failed"), str(error))
        else:
            info(self, self.tr("export_package"), self.tr("transfer_success", path=str(target)))

    def _send_package_with_progress(self, client, package, student_id):
        progress = QProgressDialog(self.tr("transfer_connecting"), self.tr("cancel"), 0, 0, self)
        progress.setWindowTitle(self.tr("export_package"))
        progress.setWindowModality(Qt.WindowModality.WindowModal)
        progress.setMinimumDuration(0)
        progress.setAutoClose(False)
        progress.setAutoReset(False)
        progress.show()

        def update(phase, completed, total, current_file):
            if phase == "connecting":
                message = self.tr("transfer_connecting")
                progress.setRange(0, 0)
            elif phase == "sending":
                percent = int(completed * 100 / total) if total else 100
                filename = Path(current_file).name if current_file else ""
                message = self.tr("transfer_sending", file=filename, percent=percent)
                progress.setRange(0, 100)
                progress.setValue(percent)
            else:
                message = self.tr("transfer_verifying")
                progress.setRange(0, 1)
                progress.setValue(0)
                if phase == "complete":
                    progress.setValue(1)
            self.status.setText(message)
            progress.setLabelText(message)
            QApplication.processEvents()
            if phase != "complete" and progress.wasCanceled():
                raise SyncError(self.tr("transfer_cancelled"))

        error = None
        try:
            client.send_package(package, progress_callback=update)
            progress.setRange(0, 0)
            message = self.tr("assigning_student")
            self.status.setText(message)
            progress.setLabelText(message)
            QApplication.processEvents()
            client.select_student(student_id)
            self.status.setText(self.tr("sync_ok"))
        except Exception as exc:
            error = exc
            self.status.setText(self.tr("sync_failed") + f": {exc}")
        finally:
            progress.close()
        return error

    def validate_folder(self):
        d = QFileDialog.getExistingDirectory(self, self.tr("validate_package"))
        if d:
            problems = packager.validate_package(d)
            (info if not problems else warn)(self, self.tr("validate_package"),
                                             self.tr("package_valid") if not problems else "\n".join(problems[:10]))

    def import_file(self):
        path, _ = QFileDialog.getOpenFileName(self, self.tr("import_results"), "", "JSONL (*.jsonl);;All (*)")
        if path:
            show_import_report(self, self.ctx, import_results(self.ctx.repo, path), "file")

    def _client(self):
        port = self.port.currentData()
        if not port:
            self._set_connection_status("no_device_detected")
            return None
        if self.client and self.client_port == port:
            return self.client
        self._close_client()
        try:
            self.client = SyncClient(FrameTransport(SerialLink(port)), self.ctx.repo)
            self.client_port = port
            return self.client
        except Exception as e:
            self._set_connection_status("connection_error", error=str(e))
            return None

    def _begin_usb_operation(self):
        self._set_connection_status("connecting")
        QApplication.processEvents()
        client = self._client()
        if client:
            client.device = None
            client.handshake_attempted = False
        return client

    def _finish_usb_operation(self, client, error=None):
        port = self.client_port
        if client.device and (error is None or isinstance(error, SyncError)):
            self.connected_port = port
            self._set_connection_status("connected")
            return
        self._close_client()
        if error is None:
            self._set_connection_status("connection_error", error="HELLO_OK handshake was not completed")
            return
        if isinstance(error, SyncError) and not client.handshake_attempted:
            if port:
                self._set_connection_status("device_detected", port=port)
            else:
                self._set_connection_status("no_device_detected")
        elif isinstance(error, (OSError, P.ProtocolError, ImportError)) or client.handshake_attempted:
            self._set_connection_status("connection_error", error=str(error))
        elif port:
            self.connected_port = port
            self._set_connection_status("connected")

    def usb_send(self):
        student_id = self.student_combo.currentData()
        if not student_id:
            warn(self, self.tr("error"), self.tr("select_student_required"))
            return
        if self.last_pkg is None:
            d = QFileDialog.getExistingDirectory(self, self.tr("validate_package"))
            if not d:
                return
            self.last_pkg = Path(d)
        client = self._begin_usb_operation()
        if client:
            error = self._send_package_with_progress(client, self.last_pkg, student_id)
            self._finish_usb_operation(client, error)
            if error:
                warn(self, self.tr("sync_failed"), str(error))
            self.ctx.notify()

    def usb_pull(self):
        client = self._begin_usb_operation()
        if client:
            error = None
            try:
                report = client.pull_results()
                self.status.setText(self.tr("import_summary", imported=report.imported, duplicates=report.duplicates)
                                    if report.ok else self.tr("import_rejected"))
            except Exception as e:
                error = e
                self.status.setText(self.tr("sync_failed") + f": {e}")
            self._finish_usb_operation(client, error)
            self.ctx.notify()


class SettingsPage(Page):
    def __init__(self, ctx):
        super().__init__(ctx)
        lay = QVBoxLayout(self)
        lay.addLayout(page_header(self.title))
        self.lang_label = QLabel(); self.combo = QComboBox()
        for code, name in (("fr", "Français"), ("en", "English"), ("ar", "العربية")):
            self.combo.addItem(name, code)
        self.combo.setCurrentIndex(self.combo.findData(ctx.settings.language))
        self.combo.currentIndexChanged.connect(lambda: ctx.set_language(self.combo.currentData())
                                               if self.combo.currentData() != ctx.settings.language else None)
        self.data_label = QLabel()
        lay.addWidget(self.lang_label); lay.addWidget(self.combo); lay.addWidget(self.data_label); lay.addStretch(1)

    def refresh(self):
        self.title.setText(self.tr("settings")); self.lang_label.setText(self.tr("language"))
        self.data_label.setText(f"{self.tr('data_folder')}: {self.ctx.data_dir}")
