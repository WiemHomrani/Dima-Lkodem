import os
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

import serial
from serial.tools import list_ports
from teacher_portal.core import protocol as P
from teacher_portal.core import sync
from teacher_portal.core.serial_ports import enumerate_serial_ports
from teacher_portal.core.sync import SerialLink, SyncClient, SyncError
from teacher_portal.core.config import Settings
from teacher_portal.database import schema
from teacher_portal.database.repo import Repository
from teacher_portal.ui import pages
from teacher_portal.ui.context import AppContext


def test_serial_link_waits_for_device_boot_and_clears_startup_bytes(monkeypatch):
    events = []

    class FakeSerial:
        def reset_input_buffer(self):
            events.append("flush")

    def open_serial(port, baudrate, timeout):
        events.append(("open", port, baudrate, timeout))
        return FakeSerial()

    monkeypatch.setattr(serial, "Serial", open_serial)
    monkeypatch.setattr(sync.time, "sleep", lambda seconds: events.append(("sleep", seconds)))

    SerialLink("COM8")

    assert events == [
        ("open", "COM8", 115200, 5.0),
        ("sleep", sync.SERIAL_STARTUP_DELAY_SECONDS),
        "flush",
    ]


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def ctx(tmp_path, qapp):
    conn = schema.connect(str(tmp_path / "test.db"))
    schema.migrate(conn)
    context = AppContext(Repository(conn), Settings(tmp_path), tmp_path)
    context.set_language("en")
    return context


def test_serial_port_enumeration_uses_pyserial(monkeypatch):
    monkeypatch.setattr(
        list_ports,
        "comports",
        lambda: [
            SimpleNamespace(device="COM8", description="Silicon Labs CP210x USB to UART Bridge"),
            SimpleNamespace(device="COM3", description="USB-SERIAL CH340"),
        ],
    )

    assert enumerate_serial_ports() == [
        ("COM8", "Silicon Labs CP210x USB to UART Bridge"),
        ("COM3", "USB-SERIAL CH340"),
    ]


def test_refresh_updates_ports_and_auto_selects_single_device(ctx, monkeypatch):
    available = [("COM8", "Silicon Labs CP210x USB to UART Bridge")]
    monkeypatch.setattr(pages, "enumerate_serial_ports", lambda: available)
    page = pages.SyncPage(ctx)

    assert page.port.currentData() == "COM8"
    assert page.port.currentText() == "COM8 – Silicon Labs CP210x USB to UART Bridge"
    assert page.connection_status.text() == "Device detected – COM8"

    available[:] = [("COM3", "USB-SERIAL CH340")]
    page.refresh_ports_b.click()
    assert page.port.currentData() == "COM3"


def test_refresh_preserves_selected_port(ctx, monkeypatch):
    available = [("COM3", "USB-SERIAL CH340"), ("COM8", "CP210x")]
    monkeypatch.setattr(pages, "enumerate_serial_ports", lambda: available)
    page = pages.SyncPage(ctx)
    page.port.setCurrentIndex(page.port.findData("COM8"))

    available[1] = ("COM8", "Silicon Labs CP210x USB to UART Bridge")
    page.refresh_ports()

    assert page.port.currentData() == "COM8"
    assert page.port.currentText().endswith("Silicon Labs CP210x USB to UART Bridge")


def test_multiple_ports_require_explicit_selection(ctx, monkeypatch):
    monkeypatch.setattr(pages, "enumerate_serial_ports", lambda: [("COM3", "USB-SERIAL CH340"), ("COM8", "CP210x")])
    page = pages.SyncPage(ctx)

    assert page.port.currentData() is None
    assert page.port.currentText() == "Select a serial port"
    assert page.connection_status.text() == "Select a serial port"

    page.port.setCurrentIndex(page.port.findData("COM8"))
    assert page.connection_status.text() == "Device detected – COM8"


def test_no_ports_shows_no_device_state(ctx, monkeypatch):
    monkeypatch.setattr(pages, "enumerate_serial_ports", lambda: [])
    page = pages.SyncPage(ctx)

    assert page.port.currentData() is None
    assert page.port.currentText() == "No serial devices detected"
    assert page.connection_status.text() == "No device detected"


def test_disappeared_device_is_reported_as_disconnected(ctx, monkeypatch):
    available = [("COM8", "CP210x")]
    monkeypatch.setattr(pages, "enumerate_serial_ports", lambda: available)
    page = pages.SyncPage(ctx)
    page.connected_port = "COM8"

    available.clear()
    page.refresh_ports()

    assert page.connection_status.text() == "Disconnected"


def test_selected_port_is_passed_to_existing_serial_link(ctx, monkeypatch):
    monkeypatch.setattr(pages, "enumerate_serial_ports", lambda: [("COM8", "CP210x")])
    opened_ports = []

    class FakeSerialLink:
        def __init__(self, port):
            opened_ports.append(port)

        def close(self):
            pass

    monkeypatch.setattr(pages, "SerialLink", FakeSerialLink)
    page = pages.SyncPage(ctx)

    client = page._client()

    assert isinstance(client, SyncClient)
    assert opened_ports == ["COM8"]


def test_serial_link_rejects_oversized_reply_before_reading_payload(monkeypatch):
    class FakeSerial:
        def __init__(self, data):
            self.read_sizes = []
            self.data = bytearray(data)
            self.timeout = 1

        def write(self, _data):
            pass

        def reset_input_buffer(self):
            pass

        def read(self, size):
            self.read_sizes.append(size)
            result = bytes(self.data[:size])
            del self.data[:size]
            return result

        def close(self):
            pass

    fake_serial = FakeSerial(
        P.HEADER.pack(P.MAGIC, P.ACK, 1, P.MAX_PAYLOAD + 1)
    )
    monkeypatch.setattr("serial.Serial", lambda *_args, **_kwargs: fake_serial)
    link = SerialLink("COM5")

    with pytest.raises(P.ProtocolError, match="bad reply header or payload length"):
        link.exchange(P.encode_frame(P.HELLO, 1, P.jdump({"protocol": P.PROTOCOL_VERSION})))

    assert fake_serial.read_sizes == [1, 1, P.HEADER.size - len(P.MAGIC)]


def test_serial_link_skips_boot_noise_before_reply(monkeypatch):
    class FakeSerial:
        def __init__(self, data):
            self.data = bytearray(data)
            self.timeout = 1

        def write(self, _data):
            pass

        def reset_input_buffer(self):
            pass

        def read(self, size):
            count = min(size, 2, len(self.data))
            result = bytes(self.data[:count])
            del self.data[:count]
            return result

        def close(self):
            pass

    reply = P.encode_frame(P.ACK, 1)
    fake_serial = FakeSerial(b"ESP32 boot log\r\n" + reply)
    monkeypatch.setattr("serial.Serial", lambda *_args, **_kwargs: fake_serial)
    link = SerialLink("COM5")

    assert P.decode_frame(
        link.exchange(P.encode_frame(P.HELLO, 1))
    ) == (P.ACK, 1, b"")


def test_unexpected_hello_response_is_a_connection_error(ctx, monkeypatch):
    monkeypatch.setattr(pages, "enumerate_serial_ports", lambda: [("COM8", "CP210x")])

    class UnexpectedSerialLink:
        def __init__(self, _port):
            pass

        def exchange(self, frame):
            _, sequence, _ = P.decode_frame(frame)
            return P.encode_frame(P.ACK, sequence, P.jdump({"protocol": P.PROTOCOL_VERSION}))

        def close(self):
            pass

    monkeypatch.setattr(pages, "SerialLink", UnexpectedSerialLink)
    page = pages.SyncPage(ctx)
    page.usb_pull()

    assert page.connection_status.text().startswith("Connection error:")
    assert page.connection_status.text() != "Connected"


def test_connected_status_follows_successful_hello_ok(ctx, monkeypatch):
    monkeypatch.setattr(pages, "enumerate_serial_ports", lambda: [("COM8", "CP210x")])

    class RespondingSerialLink:
        def __init__(self, _port):
            pass

        def exchange(self, frame):
            _, sequence, _ = P.decode_frame(frame)
            return P.encode_frame(
                P.HELLO_OK,
                sequence,
                P.jdump({"protocol": P.PROTOCOL_VERSION, "device_id": "BOX-TEST", "firmware": "test"}),
            )

        def close(self):
            pass

    monkeypatch.setattr(pages, "SerialLink", RespondingSerialLink)
    page = pages.SyncPage(ctx)
    client = page._begin_usb_operation()
    client.hello()
    page._finish_usb_operation(client)

    assert page.connection_status.text() == "Connected"


def test_hello_rejects_non_hello_ok_response(repo):
    class UnexpectedReply:
        def request(self, _msg_type, _payload):
            return P.ACK, P.jdump({"protocol": P.PROTOCOL_VERSION, "device_id": "BOX-TEST"})

    with pytest.raises(SyncError, match="unexpected response to HELLO"):
        SyncClient(UnexpectedReply(), repo).hello()
