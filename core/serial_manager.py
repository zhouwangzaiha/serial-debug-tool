from dataclasses import dataclass
from typing import List, Optional

import serial
import serial.tools.list_ports
from PySide6.QtCore import QObject, Signal

from core.serial_worker import SerialWorker


@dataclass
class SerialConfig:
    port: str = ""
    baudrate: int = 9600
    bytesize: int = serial.EIGHTBITS
    parity: str = serial.PARITY_NONE
    stopbits: float = serial.STOPBITS_ONE
    flow_control: str = "none"
    dtr: bool = False
    rts: bool = False

    def to_pyserial(self) -> dict:
        flow_map = {
            "rts_cts": True,
            "xon_xoff": True,
            "none": False,
        }
        rtscts = self.flow_control == "rts_cts"
        xonxoff = self.flow_control == "xon_xoff"
        # Disable rtscts/xonxoff if flow is none (pyserial defaults)
        kwargs = {
            "baudrate": self.baudrate,
            "bytesize": self.bytesize,
            "parity": self.parity,
            "stopbits": self.stopbits,
            "rtscts": rtscts,
            "xonxoff": xonxoff,
            "timeout": 0,
        }
        return kwargs


class SerialManager(QObject):
    """Manages serial port enumeration, open/close, and worker lifecycle."""

    data_received = Signal(bytes)
    error_occurred = Signal(str)
    connection_changed = Signal(bool)  # True=connected, False=disconnected

    def __init__(self, parent=None):
        super().__init__(parent)
        self._serial: Optional[serial.Serial] = None
        self._worker: Optional[SerialWorker] = None
        self._config: Optional[SerialConfig] = None

    @property
    def is_open(self) -> bool:
        return self._serial is not None and self._serial.is_open

    @property
    def config(self) -> Optional[SerialConfig]:
        return self._config

    @staticmethod
    def available_ports() -> List[tuple]:
        """Return list of (port_name, description) tuples."""
        ports = serial.tools.list_ports.comports()
        return [(p.device, p.description) for p in ports]

    def open(self, config: SerialConfig) -> bool:
        """Open serial port with the given configuration."""
        if self.is_open:
            self.close()

        try:
            kwargs = config.to_pyserial()
            self._serial = serial.Serial(port=config.port, **kwargs)
            self._serial.dtr = config.dtr
            self._serial.rts = config.rts
            self._config = config

            self._worker = SerialWorker(self._serial)
            self._worker.data_received.connect(self.data_received.emit)
            self._worker.error_occurred.connect(self._on_worker_error)
            self._worker.start()

            self.connection_changed.emit(True)
            return True
        except serial.SerialException as e:
            self.error_occurred.emit(f"Open failed: {e}")
            self._serial = None
            return False

    def close(self):
        """Close the serial port and stop the worker thread."""
        if self._worker:
            self._worker.stop()
            self._worker.wait(1000)
            self._worker.data_received.disconnect()
            self._worker.error_occurred.disconnect()
            self._worker = None

        if self._serial and self._serial.is_open:
            self._serial.close()

        self._serial = None
        self._config = None
        self.connection_changed.emit(False)

    def send(self, data: bytes) -> int:
        """Send data via the worker's write queue. Returns byte count."""
        if not self._worker:
            return 0
        self._worker.enqueue_write(data)
        return len(data)

    def set_dtr(self, state: bool):
        if self._serial and self._serial.is_open:
            self._serial.dtr = state

    def set_rts(self, state: bool):
        if self._serial and self._serial.is_open:
            self._serial.rts = state

    def _on_worker_error(self, msg: str):
        self.error_occurred.emit(msg)
        self.close()
