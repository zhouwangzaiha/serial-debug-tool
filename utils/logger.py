import os
from datetime import datetime
from core.formatter import bytes_to_hex


class DataLogger:
    """Logs serial communication data to a file."""

    def __init__(self):
        self._file = None
        self._enabled = False

    @property
    def enabled(self) -> bool:
        return self._enabled

    def start(self, path: str = ""):
        if not path:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            path = f"serial_log_{ts}.log"
        self._file = open(path, "a", encoding="utf-8")
        self._enabled = True
        self._write_header()

    def stop(self):
        if self._file:
            self._write_footer()
            self._file.close()
            self._file = None
        self._enabled = False

    def log_rx(self, data: bytes):
        if self._enabled and self._file:
            ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
            self._file.write(f"[{ts}] RX: {bytes_to_hex(data)}\n")
            self._file.flush()

    def log_tx(self, data: bytes):
        if self._enabled and self._file:
            ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
            self._file.write(f"[{ts}] TX: {bytes_to_hex(data)}\n")
            self._file.flush()

    def _write_header(self):
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._file.write(f"=== Serial Log Started at {ts} ===\n")

    def _write_footer(self):
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._file.write(f"=== Serial Log Ended at {ts} ===\n")
