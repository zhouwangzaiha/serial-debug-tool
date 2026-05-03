from PySide6.QtCore import Signal, QTimer
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QPlainTextEdit, QPushButton, QCheckBox, QComboBox, QLabel,
    QSpinBox, QFileDialog, QMessageBox,
)

from core.formatter import text_to_bytes
from core.crc import crc16_modbus_bytes


SEND_HISTORY_MAX = 20


class SendPanel(QWidget):
    """Data send panel with ASCII/HEX input, timed send, and newline options."""

    send_requested = Signal(bytes)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._mode = "ascii"
        self._tx_count = 0
        self._send_history: list[bytes] = []
        self._setup_ui()
        self._setup_timed_sender()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # Toolbar
        toolbar = QHBoxLayout()
        self._mode_btn = QPushButton("ASCII")
        self._mode_btn.setCheckable(True)
        self._mode_btn.setFixedWidth(60)

        toolbar.addWidget(QLabel("Send Data"))
        toolbar.addStretch()
        toolbar.addWidget(QLabel("Newline:"))
        self._nl_combo = QComboBox()
        self._nl_combo.addItems(["None", "\\r\\n", "\\n", "\\r"])
        self._nl_combo.setCurrentText("None")
        self._nl_combo.setFixedWidth(70)
        toolbar.addWidget(self._nl_combo)
        self._crc_check = QCheckBox("CRC-16")
        self._crc_check.setFixedWidth(60)
        toolbar.addWidget(self._crc_check)
        toolbar.addWidget(self._mode_btn)
        layout.addLayout(toolbar)

        # Text input area
        self._text_edit = QPlainTextEdit()
        font = self._text_edit.font()
        font.setFamily("Consolas")
        font.setPointSize(10)
        self._text_edit.setFont(font)
        self._text_edit.setMaximumHeight(100)
        layout.addWidget(self._text_edit)

        # Action bar
        action_bar = QHBoxLayout()

        self._send_btn = QPushButton("Send")
        self._send_btn.setStyleSheet(
            "QPushButton { font-weight: bold; padding: 6px 24px; "
            "background-color: #2196F3; color: white; border-radius: 4px; }"
            "QPushButton:hover { background-color: #1976D2; }"
            "QPushButton:disabled { background-color: #cccccc; }"
        )
        action_bar.addWidget(self._send_btn)

        action_bar.addWidget(QLabel("  Interval(ms):"))
        self._interval_spin = QSpinBox()
        self._interval_spin.setRange(100, 60000)
        self._interval_spin.setValue(1000)
        self._interval_spin.setFixedWidth(80)
        action_bar.addWidget(self._interval_spin)

        self._timed_check = QCheckBox("Timed Send")
        action_bar.addWidget(self._timed_check)

        self._load_btn = QPushButton("Load File")
        action_bar.addWidget(self._load_btn)

        action_bar.addStretch()
        self._tx_label = QLabel("TX: 0 bytes")
        action_bar.addWidget(self._tx_label)
        layout.addLayout(action_bar)

        # Shortcuts
        self._send_btn.clicked.connect(self._do_send)
        self._mode_btn.toggled.connect(self._on_mode_toggled)
        self._load_btn.clicked.connect(self._load_file)

    def _setup_timed_sender(self):
        self._timed_timer = QTimer(self)
        self._timed_timer.timeout.connect(self._do_send)
        self._timed_check.toggled.connect(self._on_timed_toggled)
        self._interval_spin.valueChanged.connect(
            lambda v: self._timed_timer.setInterval(v)
        )

    def _on_timed_toggled(self, checked: bool):
        if checked:
            self._timed_timer.start(self._interval_spin.value())
            self._interval_spin.setEnabled(False)
            self._send_btn.setEnabled(False)
        else:
            self._timed_timer.stop()
            self._interval_spin.setEnabled(True)
            self._send_btn.setEnabled(True)

    def _do_send(self):
        text = self._text_edit.toPlainText()
        if not text:
            return

        try:
            data = text_to_bytes(text, self._mode)
        except ValueError as e:
            QMessageBox.warning(self, "Input Error", str(e))
            return

        # Append newline
        nl = self._nl_combo.currentText()
        if nl != "None":
            nl_map = {"\\r\\n": b"\r\n", "\\n": b"\n", "\\r": b"\r"}
            data += nl_map[nl]

        # Append CRC-16/Modbus
        if self._crc_check.isChecked() and len(data) > 0:
            data += crc16_modbus_bytes(data)

        self._tx_count += len(data)
        self._tx_label.setText(f"TX: {self._tx_count} bytes")
        self._send_history.append(data)
        if len(self._send_history) > SEND_HISTORY_MAX:
            self._send_history.pop(0)
        self.send_requested.emit(data)

    def _load_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Load File", "",
            "All Files (*);;Text Files (*.txt);;Binary Files (*.bin)"
        )
        if not path:
            return
        try:
            if self._mode == "hex":
                with open(path, "r", encoding="utf-8") as f:
                    content = f.read()
            else:
                with open(path, "rb") as f:
                    content = f.read().decode("utf-8", errors="replace")
            self._text_edit.setPlainText(content)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load file:\n{e}")

    def _on_mode_toggled(self, checked: bool):
        self._mode = "hex" if checked else "ascii"
        self._mode_btn.setText("HEX" if checked else "ASCII")
