"""Headless UI tests (QT_QPA_PLATFORM=offscreen)."""
import json
import os
import re
import socket
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication

from teacher_portal.core.config import Settings
from teacher_portal.core.i18n import TRANSLATIONS, Translator
from teacher_portal.database import schema
from teacher_portal.database.repo import Repository
from teacher_portal.ui.context import AppContext
from teacher_portal.ui.main_window import MainWindow

UI_DIR = Path(__file__).resolve().parents[1] / "ui"


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def ctx(tmp_path, qapp):
    conn = schema.connect(str(tmp_path / "t.db")); schema.migrate(conn)
    return AppContext(Repository(conn), Settings(tmp_path), tmp_path)


def test_all_languages_have_identical_keys():
    assert set(TRANSLATIONS["fr"]) == set(TRANSLATIONS["en"]) == set(TRANSLATIONS["ar"])
    assert all(v.strip() for lang in TRANSLATIONS.values() for v in lang.values())


def test_every_key_used_in_ui_exists():
    used = set()
    for f in UI_DIR.glob("*.py"):
        src = f.read_text(encoding="utf-8")
        used |= set(re.findall(r"tr\(\"([a-z_]+)\"", src))
        used |= set(re.findall(r"\(\"([a-z_]+)\", (?:self\.[a-z_]+|\"?[a-z_]*\"?)\)", src))
    missing = {k for k in used if k not in TRANSLATIONS["en"]} - {"card", "nav", "secondary", "danger", "title", "file"}
    assert not missing, missing


def test_format_placeholders_match_across_languages():
    for key in TRANSLATIONS["en"]:
        fields = {lang: set(re.findall(r"{(\w+)}", TRANSLATIONS[lang][key])) for lang in TRANSLATIONS}
        assert fields["fr"] == fields["en"] == fields["ar"], key


def test_language_persists_across_restart(tmp_path):
    s = Settings(tmp_path); s.language = "ar"
    assert Settings(tmp_path).language == "ar"
    (tmp_path / "settings.json").write_text("{corrupt")
    assert Settings(tmp_path).language == "fr"       # corrupt file never crashes the app
    with pytest.raises(ValueError):
        s.language = "de"


def test_translator_fallback():
    t = Translator("ar")
    assert t("students") == "التلاميذ" and t("no_such_key") == "no_such_key"
    t.set_language("en")
    assert t("import_summary", imported=2, duplicates=1) == "2 imported, 1 duplicates skipped."


def test_main_window_builds_and_switches_language_with_rtl(ctx):
    win = MainWindow(ctx)
    assert QApplication.layoutDirection() == Qt.LeftToRight and win.nav.item(1).text() == "Élèves"
    ctx.set_language("ar")
    assert QApplication.layoutDirection() == Qt.RightToLeft
    assert win.nav.item(1).text() == "التلاميذ" and win.windowTitle() == TRANSLATIONS["ar"]["app_title"]
    assert win.pages[1].add_b.text() == "إضافة"
    ctx.set_language("en")
    assert QApplication.layoutDirection() == Qt.LeftToRight and win.nav.item(1).text() == "Students"
    assert Settings(ctx.data_dir).language == "en"


def test_dashboard_updates_after_data_change(ctx):
    win = MainWindow(ctx)
    dash = win.pages[0]
    assert dash.cards[0].value.text() == "0"
    ctx.repo.add_student("TEST", 1); ctx.notify()
    assert dash.cards[0].value.text() == "1"
    mid = ctx.repo.add_module("science", 1, "TEST"); ctx.notify()
    assert dash.cards[1].value.text() == "1"
    assert dash.sync_label.text().endswith(TRANSLATIONS["fr"]["never_synced"])


def test_students_page_search_and_table(ctx):
    win = MainWindow(ctx)
    for n in ("Amel", "Bilel"):
        ctx.repo.add_student(n, 1)
    ctx.notify()
    page = win.pages[1]
    assert page.table.rowCount() == 2
    page.search.setText("bil")
    assert page.table.rowCount() == 1 and page.table.item(0, 1).text() == "Bilel"


def test_results_page_shows_only_real_imported_results(ctx):
    win = MainWindow(ctx)
    assert win.pages[4].table.rowCount() == 0           # no fictitious data on a fresh install


def test_app_makes_no_network_calls(ctx, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("network access attempted")
    monkeypatch.setattr(socket.socket, "connect", boom)
    win = MainWindow(ctx)
    for i in range(win.stack.count()):
        win.nav.setCurrentRow(i)
    ctx.set_language("ar"); ctx.set_language("fr")


def test_exercise_dialog_creates_exercise(ctx):
    from teacher_portal.ui.dialogs import ExerciseDialog
    mid = ctx.repo.add_module("mathematics", 1, "TEST")
    dlg = ExerciseDialog(ctx, module_id=mid)
    dlg.title.setText("T"); dlg.question.setPlainText("Q?")
    dlg.opt_text[0].setText("a"); dlg.opt_text[2].setText("c")      # option B left empty
    dlg.group.button(2).setChecked(True)                             # correct = C -> index 1 after dropping empty B
    dlg.accept()
    ex, opts = ctx.repo.get_exercise(ctx.repo.list_exercises()[0]["exercise_id"])
    assert [o["text"] for o in opts] == ["a", "c"] and ex["correct_answer"] == 1


def test_exercise_dialog_rejects_correct_answer_on_empty_option(ctx, monkeypatch):
    from teacher_portal.ui import dialogs
    monkeypatch.setattr(dialogs, "warn", lambda *a: None)
    mid = ctx.repo.add_module("mathematics", 1, "TEST")
    dlg = dialogs.ExerciseDialog(ctx, module_id=mid)
    dlg.title.setText("T"); dlg.question.setPlainText("Q?")
    dlg.opt_text[0].setText("a"); dlg.opt_text[1].setText("b")
    dlg.group.button(3).setChecked(True)
    dlg.accept()
    assert ctx.repo.list_exercises() == []


def test_package_selection_dialog_tracks_module_and_exercise_checkboxes(ctx):
    from teacher_portal.ui.dialogs import PackageSelectionDialog

    module_id = ctx.repo.add_module("mathematics", 1, "TEST module")
    exercise_ids = [
        ctx.repo.save_exercise(
            exercise_id=None, module_id=module_id, title=f"TEST {index}", question="Question?",
            options=[{"text": "a"}, {"text": "b"}], correct_answer=0, points=1,
        )
        for index in (1, 2)
    ]
    dlg = PackageSelectionDialog(ctx)
    module_item = dlg.tree.topLevelItem(0)
    assert module_item.data(0, Qt.ItemDataRole.UserRole) == module_id

    module_item.setCheckState(0, Qt.CheckState.Checked)
    assert [module_item.child(i).checkState(0) for i in range(2)] == [
        Qt.CheckState.Checked, Qt.CheckState.Checked
    ]
    assert dlg.exercise_ids_by_module() == {module_id: exercise_ids}
    assert dlg.export_button.isEnabled()

    module_item.child(0).setCheckState(0, Qt.CheckState.Unchecked)
    assert module_item.checkState(0) == Qt.CheckState.PartiallyChecked
    assert dlg.exercise_ids_by_module() == {module_id: [exercise_ids[1]]}

    module_item.setCheckState(0, Qt.CheckState.Unchecked)
    assert dlg.exercise_ids_by_module() == {}
    assert not dlg.export_button.isEnabled()
    dlg.close()


def _add_export_test_content(ctx):
    ctx.repo.add_student("TEST Student", 1)
    module_id = ctx.repo.add_module("mathematics", 1, "TEST export module")
    exercise_ids = [
        ctx.repo.save_exercise(
            exercise_id=None, module_id=module_id, title=f"TEST export {index}", question="Question?",
            options=[{"text": "a"}, {"text": "b"}], correct_answer=0, points=1,
        )
        for index in (1, 2)
    ]
    return module_id, exercise_ids


def test_sync_export_opens_selection_then_transfers_selected_exercises(ctx, tmp_path, monkeypatch, qapp):
    from teacher_portal.ui import pages
    from teacher_portal.ui.dialogs import PackageSelectionDialog
    from educational_box.simulator.box_sim import SimulatedBox

    module_id, exercise_ids = _add_export_test_content(ctx)
    events = []
    box = SimulatedBox()
    monkeypatch.setattr(pages, "enumerate_serial_ports", lambda: [("COM7", "ESP32 test device")])
    monkeypatch.setattr(pages, "SerialLink", lambda port: events.append(("serial", port)) or box)
    monkeypatch.setattr(pages.QFileDialog, "getExistingDirectory",
                        lambda *args: pytest.fail("Export must not ask for a destination folder"))
    monkeypatch.setattr(pages, "info", lambda *args: None)
    page = pages.SyncPage(ctx)
    student_id = ctx.repo.list_students()[0]["student_id"]
    page.student_combo.setCurrentIndex(page.student_combo.findData(student_id))

    def send_with_progress(client, package, selected_student_id):
        client.send_package(package, progress_callback=lambda *event: events.append(("progress", event[0])))
        client.select_student(selected_student_id)
        return None

    monkeypatch.setattr(page, "_send_package_with_progress", send_with_progress)

    def select_and_confirm():
        dialog = QApplication.activeModalWidget()
        assert isinstance(dialog, PackageSelectionDialog)
        events.append("selection")
        dialog.tree.topLevelItem(0).child(1).setCheckState(0, Qt.CheckState.Checked)
        dialog.export_button.click()

    QTimer.singleShot(0, select_and_confirm)
    page.export_b.click()

    assert events[0] == "selection"
    assert events[1] == ("serial", "COM7")
    assert any(event == ("progress", "complete") for event in events)
    package = page.last_pkg
    assert package is not None
    manifest = json.loads((package / "manifest.json").read_text(encoding="utf-8"))
    assert [entry["module_id"] for entry in manifest["modules"]] == [module_id]
    module_doc = json.loads((package / manifest["modules"][0]["path"]).read_text(encoding="utf-8"))
    assert [exercise["exercise_id"] for exercise in module_doc["exercises"]] == [exercise_ids[1]]
    assert box.active["manifest"]["package_id"] == manifest["package_id"]
    assert set(box.active["files"]) == {entry["path"] for entry in manifest["files"]}
    assert box.selected_student == student_id
    page.close()


def test_sync_export_cancelled_selection_does_not_create_a_package(ctx, tmp_path, monkeypatch):
    from teacher_portal.ui import pages
    from teacher_portal.ui.dialogs import PackageSelectionDialog

    _add_export_test_content(ctx)
    events = []
    monkeypatch.setattr(pages, "enumerate_serial_ports", lambda: [])
    monkeypatch.setattr(pages.QFileDialog, "getExistingDirectory",
                        lambda *args: pytest.fail("Cancelled selection must not open a folder dialog"))
    page = pages.SyncPage(ctx)
    student_id = ctx.repo.list_students()[0]["student_id"]
    page.student_combo.setCurrentIndex(page.student_combo.findData(student_id))

    def interact_with_selection():
        dialog = QApplication.activeModalWidget()
        assert isinstance(dialog, PackageSelectionDialog)
        events.append("selection")
        dialog.reject()

    QTimer.singleShot(0, interact_with_selection)
    page.export_b.click()

    assert events == ["selection"]
    assert page.last_pkg is None
    assert not (tmp_path / "outgoing_packages").exists()
    page.close()


def test_sync_export_requires_a_selected_student(ctx, monkeypatch, qapp):
    from teacher_portal.ui import pages

    _add_export_test_content(ctx)
    warnings = []
    monkeypatch.setattr(pages, "enumerate_serial_ports", lambda: [])
    monkeypatch.setattr(pages, "warn", lambda _parent, _title, message: warnings.append(message))
    page = pages.SyncPage(ctx)

    page.export_b.click()

    assert warnings == [ctx.tr("select_student_required")]
    assert page.last_pkg is None
    page.close()


def test_sync_export_without_device_keeps_package_for_manual_retry(ctx, tmp_path, monkeypatch, qapp):
    from teacher_portal.ui import pages
    from teacher_portal.ui.dialogs import PackageSelectionDialog

    _add_export_test_content(ctx)
    warnings = []
    monkeypatch.setattr(pages, "enumerate_serial_ports", lambda: [])
    monkeypatch.setattr(pages, "warn", lambda _parent, _title, message: warnings.append(message))
    page = pages.SyncPage(ctx)
    student_id = ctx.repo.list_students()[0]["student_id"]
    page.student_combo.setCurrentIndex(page.student_combo.findData(student_id))

    def select_and_confirm():
        dialog = QApplication.activeModalWidget()
        assert isinstance(dialog, PackageSelectionDialog)
        dialog.tree.topLevelItem(0).child(0).setCheckState(0, Qt.CheckState.Checked)
        dialog.export_button.click()

    QTimer.singleShot(0, select_and_confirm)
    page.export_b.click()

    assert len(warnings) == 1
    assert ctx.tr("no_device_detected") in warnings[0]
    assert page.last_pkg is not None
    assert page.last_pkg.exists()
    assert str(page.last_pkg) in warnings[0]
    page.close()


def test_usb_transfer_progress_dialog_reports_sending_and_verification(ctx, tmp_path, monkeypatch):
    from educational_box.simulator.box_sim import SimulatedBox
    from teacher_portal.core import packager
    from teacher_portal.core.sync import FrameTransport, SyncClient
    from teacher_portal.ui import pages

    ctx.set_language("en")
    labels = []

    class ProgressDialogStub:
        def __init__(self, *_args):
            self.cancelled = False

        def setWindowTitle(self, _title):
            pass

        def setWindowModality(self, _modality):
            pass

        def setMinimumDuration(self, _duration):
            pass

        def setAutoClose(self, _enabled):
            pass

        def setAutoReset(self, _enabled):
            pass

        def setRange(self, _minimum, _maximum):
            pass

        def setValue(self, _value):
            pass

        def setLabelText(self, text):
            labels.append(text)

        def show(self):
            pass

        def close(self):
            pass

        def wasCanceled(self):
            return self.cancelled

    monkeypatch.setattr(pages, "QProgressDialog", ProgressDialogStub)
    monkeypatch.setattr(pages, "enumerate_serial_ports", lambda: [])
    module_id = ctx.repo.add_module("english", 1, "TEST progress module")
    student_id = ctx.repo.add_student("TEST Student", 1)
    ctx.repo.save_exercise(
        exercise_id=None, module_id=module_id, title="TEST progress", question="Question?",
        options=[{"text": "a"}, {"text": "b"}], correct_answer=0, points=1,
    )
    package = tmp_path / "progress_package"
    packager.build_package(ctx.repo, ctx.media_root, package)
    page = pages.SyncPage(ctx)
    box = SimulatedBox()
    client = SyncClient(FrameTransport(box), ctx.repo, "sim")

    error = page._send_package_with_progress(client, package, student_id)

    assert error is None
    assert any("Sending" in label for label in labels)
    assert any("Verifying" in label for label in labels)
    assert page.status.text() == ctx.tr("sync_ok")
    assert box.selected_student == student_id
    page.close()
