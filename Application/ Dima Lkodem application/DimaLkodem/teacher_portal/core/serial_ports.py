"""Serial-port discovery for the Teacher Portal."""


class SerialPortEnumerationError(RuntimeError):
    pass


def enumerate_serial_ports():
    try:
        from serial.tools import list_ports
    except ImportError as exc:
        raise SerialPortEnumerationError(
            "PySerial is unavailable. Install the portal requirements to enable USB."
        ) from exc

    return [
        (port.device, port.description or "Serial device")
        for port in list_ports.comports()
    ]
