from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QPlainTextEdit, QCheckBox, QPushButton, QLabel,
)
from PySide6.QtGui import QTextCursor, QTextCharFormat, QColor

from core.formatter import bytes_to_display, format_with_timestamp

MAX_LINES = 10000

RX_COLOR = QColor("#4CAF50")  # green
TX_COLOR = QColor("#2196F3")  # blue


class DisplayWidget(QWidget):
    """Combined RX/TX data display with color-coded output."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._mode = "ascii"
        self._show_timestamp = False
        self._auto_scroll = True
        self._buffer: list[tuple[bytes, str]] = []  # (data, "rx"|"tx")
        self._rx_bytes = 0
        self._tx_bytes = 0
        self._setup_ui()

        self._flush_timer = QTimer(self)
        self._flush_timer.setInterval(50)
        self._flush_timer.timeout.connect(self._flush)

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # Toolbar
        toolbar = QHBoxLayout()
        self._mode_btn = QPushButton("ASCII")
        self._mode_btn.setCheckable(True)
        self._mode_btn.setFixedWidth(60)

        self._ts_check = QCheckBox("Timestamp")
        self._wrap_check = QCheckBox("Auto-Wrap")
        self._wrap_check.setChecked(True)
        self._scroll_check = QCheckBox("Auto-Scroll")
        self._scroll_check.setChecked(True)

        toolbar.addWidget(QLabel("Data"))
        toolbar.addStretch()
        toolbar.addWidget(self._ts_check)
        toolbar.addWidget(self._wrap_check)
        toolbar.addWidget(self._scroll_check)
        toolbar.addWidget(self._mode_btn)

        self._clear_btn = QPushButton("Clear")
        self._clear_btn.setFixedWidth(60)
        toolbar.addWidget(self._clear_btn)
        layout.addLayout(toolbar)

        # Display area — fills all available space
        self._text_edit = QPlainTextEdit()
        self._text_edit.setReadOnly(True)
        self._text_edit.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self._text_edit.setMaximumBlockCount(MAX_LINES)
        font = self._text_edit.font()
        font.setFamily("Consolas")
        font.setPointSize(10)
        self._text_edit.setFont(font)
        layout.addWidget(self._text_edit, 1)

        # Status bar
        status = QHBoxLayout()
        self._rx_label = QLabel("RX: 0")
        self._tx_label = QLabel("TX: 0")
        self._rx_label.setStyleSheet("color: #4CAF50; font-weight: bold;")
        self._tx_label.setStyleSheet("color: #2196F3; font-weight: bold;")
        status.addWidget(self._rx_label)
        status.addSpacing(16)
        status.addWidget(self._tx_label)
        status.addStretch()
        layout.addLayout(status)

        # Connections
        self._mode_btn.toggled.connect(self._on_mode_toggled)
        self._ts_check.toggled.connect(self._on_ts_toggled)
        self._wrap_check.toggled.connect(self._on_wrap_toggled)
        self._scroll_check.toggled.connect(self._on_scroll_toggled)
        self._clear_btn.clicked.connect(self.clear)

    def append_data(self, data: bytes, tag: str = "rx"):
        self._buffer.append((data, tag))
        if tag == "rx":
            self._rx_bytes += len(data)
        else:
            self._tx_bytes += len(data)
        self._rx_label.setText(f"RX: {self._rx_bytes}")
        self._tx_label.setText(f"TX: {self._tx_bytes}")
        if not self._flush_timer.isActive():
            self._flush_timer.start()

    def _flush(self):
        if not self._buffer:
            self._flush_timer.stop()
            return

        cursor = self._text_edit.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)

        for chunk, tag in self._buffer:
            if self._show_timestamp:
                text = format_with_timestamp(chunk, self._mode)
            else:
                text = bytes_to_display(chunk, self._mode)
            text += "\n"

            fmt = QTextCharFormat()
            if tag == "rx":
                fmt.setForeground(RX_COLOR)
            else:
                fmt.setForeground(TX_COLOR)
            cursor.insertText(text, fmt)

        self._buffer.clear()
        self._flush_timer.stop()

        if self._auto_scroll:
            scrollbar = self._text_edit.verticalScrollBar()
            scrollbar.setValue(scrollbar.maximum())

    def clear(self):
        self._text_edit.clear()
        self._rx_bytes = 0
        self._tx_bytes = 0
        self._rx_label.setText("RX: 0")
        self._tx_label.setText("TX: 0")

    def toggle_mode(self):
        self._mode_btn.toggle()

    def get_text(self) -> str:
        return self._text_edit.toPlainText()

    def _on_mode_toggled(self, checked: bool):
        self._mode = "hex" if checked else "ascii"
        self._mode_btn.setText("HEX" if checked else "ASCII")

    def _on_ts_toggled(self, checked: bool):
        self._show_timestamp = checked

    def _on_wrap_toggled(self, checked: bool):
        mode = QPlainTextEdit.LineWrapMode.WidgetWidth if checked else QPlainTextEdit.LineWrapMode.NoWrap
        self._text_edit.setLineWrapMode(mode)

    def _on_scroll_toggled(self, checked: bool):
        self._auto_scroll = checked
