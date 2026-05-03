from PySide6.QtCore import QThread, Signal, QMutex

import serial

DEBUG = False


class SerialWorker(QThread):
    """Background thread for reading/writing serial port data."""

    data_received = Signal(bytes)
    error_occurred = Signal(str)

    def __init__(self, ser: serial.Serial, parent=None):
        super().__init__(parent)
        self._serial = ser
        self._running = False
        self._write_buffer = bytearray()
        self._write_mutex = QMutex()

    def stop(self):
        self._running = False

    def run(self):
        self._running = True
        if DEBUG:
            print(f"[Worker] Started, port={self._serial.port}, baud={self._serial.baudrate}")
        try:
            while self._running:
                self._flush_writes()
                if self._serial.in_waiting:
                    try:
                        data = self._serial.read(self._serial.in_waiting)
                        if data:
                            if DEBUG:
                                print(f"[Worker] RX {len(data)} bytes: {data.hex(' ')}")
                            self.data_received.emit(data)
                    except serial.SerialException as e:
                        if DEBUG:
                            print(f"[Worker] Read error: {e}")
                        self.error_occurred.emit(f"Read error: {e}")
                        break
                self.msleep(10)
        except Exception as e:
            if DEBUG:
                print(f"[Worker] Exception: {e}")
            self.error_occurred.emit(f"Worker error: {e}")
        if DEBUG:
            print("[Worker] Stopped")

    def _flush_writes(self):
        self._write_mutex.lock()
        if self._write_buffer:
            data = bytes(self._write_buffer)
            self._write_buffer.clear()
            self._write_mutex.unlock()
            try:
                n = self._serial.write(data)
                if DEBUG:
                    print(f"[Worker] TX {n} bytes: {data.hex(' ')}")
            except serial.SerialException as e:
                if DEBUG:
                    print(f"[Worker] Write error: {e}")
                self.error_occurred.emit(f"Write error: {e}")
        else:
            self._write_mutex.unlock()

    def enqueue_write(self, data: bytes):
        if DEBUG:
            print(f"[Worker] Enqueue {len(data)} bytes")
        self._write_mutex.lock()
        self._write_buffer.extend(data)
        self._write_mutex.unlock()
