import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from ui.connect_box import ConnectBoxPage


def test_connect_box_reports_hardware_not_available():
    app = QApplication.instance() or QApplication([])
    page = ConnectBoxPage()

    assert page.status_label.text() == "No hardware detected"
    assert page.port_label.text() == "USB Port: not detected — real hardware validation pending"
    assert "Waiting for hardware validation" in page.sync_status_label.text()
    assert page.upload_button.isEnabled() is False
    assert page.import_button.isEnabled() is False
    assert "USB CDC" in page.hardware_note.text()

    app.quit()
