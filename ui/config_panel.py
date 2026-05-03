import serial
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QGroupBox, QFormLayout,
    QComboBox, QPushButton, QCheckBox, QLabel, QMessageBox,
)
from PySide6.QtGui import QIntValidator

from core.serial_manager import SerialConfig, SerialManager

BAUD_RATES = [
    "300", "600", "1200", "2400", "4800", "9600",
    "14400", "19200", "38400", "57600", "115200",
    "230400", "256000", "460800", "921600",
]
DATA_BITS = {"5": serial.FIVEBITS, "6": serial.SIXBITS, "7": serial.SEVENBITS, "8": serial.EIGHTBITS}
STOP_BITS = {"1": serial.STOPBITS_ONE, "1.5": serial.STOPBITS_ONE_POINT_FIVE, "2": serial.STOPBITS_TWO}
PARITIES = {"None": serial.PARITY_NONE, "Even": serial.PARITY_EVEN, "Odd": serial.PARITY_ODD,
             "Mark": serial.PARITY_MARK, "Space": serial.PARITY_SPACE}
FLOW_CONTROLS = ["none", "rts_cts", "xon_xoff"]


class ConfigPanel(QGroupBox):
    """Serial port configuration panel."""

    open_clicked = Signal()
    close_clicked = Signal()

    def __init__(self, manager: SerialManager, parent=None):
        super().__init__("Serial Port Config", parent)
        self._manager = manager
        self._setup_ui()
        self._connect_signals()

    def _setup_ui(self):
        layout = QVBoxLayout(self)

        form = QFormLayout()
        form.setSpacing(6)

        # Port selection — stacked vertically for narrow sidebar
        port_layout = QVBoxLayout()
        port_layout.setSpacing(4)
        self._port_combo = QComboBox()
        self._port_combo.setMinimumWidth(160)
        port_layout.addWidget(self._port_combo)
        self._refresh_btn = QPushButton("Refresh")
        port_layout.addWidget(self._refresh_btn)
        form.addRow("Port:", port_layout)

        # Baud rate
        self._baud_combo = QComboBox()
        self._baud_combo.setEditable(True)
        self._baud_combo.addItems(BAUD_RATES)
        self._baud_combo.setCurrentText("9600")
        self._baud_combo.setValidator(QIntValidator(50, 4000000))
        form.addRow("Baud Rate:", self._baud_combo)

        # Data bits
        self._data_combo = QComboBox()
        self._data_combo.addItems(list(DATA_BITS.keys()))
        self._data_combo.setCurrentText("8")
        form.addRow("Data Bits:", self._data_combo)

        # Stop bits
        self._stop_combo = QComboBox()
        self._stop_combo.addItems(list(STOP_BITS.keys()))
        self._stop_combo.setCurrentText("1")
        form.addRow("Stop Bits:", self._stop_combo)

        # Parity
        self._parity_combo = QComboBox()
        self._parity_combo.addItems(list(PARITIES.keys()))
        self._parity_combo.setCurrentText("None")
        form.addRow("Parity:", self._parity_combo)

        # Flow control
        self._flow_combo = QComboBox()
        self._flow_combo.addItems(FLOW_CONTROLS)
        self._flow_combo.setCurrentText("none")
        form.addRow("Flow Ctrl:", self._flow_combo)

        layout.addLayout(form)

        # DTR/RTS — stacked vertically for narrow sidebar
        ctrl_layout = QVBoxLayout()
        ctrl_layout.setSpacing(4)
        self._dtr_check = QCheckBox("DTR")
        self._rts_check = QCheckBox("RTS")
        ctrl_layout.addWidget(self._dtr_check)
        ctrl_layout.addWidget(self._rts_check)
        layout.addLayout(ctrl_layout)

        # Open/Close button
        self._open_btn = QPushButton("Open")
        self._open_btn.setStyleSheet(
            "QPushButton { font-weight: bold; padding: 6px 20px; "
            "background-color: #4CAF50; color: white; border-radius: 4px; }"
            "QPushButton:hover { background-color: #45a049; }"
            "QPushButton:disabled { background-color: #cccccc; }"
        )
        layout.addWidget(self._open_btn)

        self.refresh_ports()

    def _connect_signals(self):
        self._refresh_btn.clicked.connect(self.refresh_ports)
        self._open_btn.clicked.connect(self._on_open_clicked)
        self._manager.connection_changed.connect(self._on_connection_changed)

    def refresh_ports(self):
        """Refresh the port list."""
        current = self._port_combo.currentText()
        self._port_combo.clear()
        ports = self._manager.available_ports()
        for name, desc in ports:
            self._port_combo.addItem(f"{name} - {desc}", name)
        if not ports:
            self._port_combo.addItem("(no ports found)", "")
        elif current:
            idx = self._port_combo.findText(current)
            if idx >= 0:
                self._port_combo.setCurrentIndex(idx)

    def selected_port(self) -> str:
        """Return the selected port device name."""
        data = self._port_combo.currentData()
        return data if data else ""

    def get_config(self) -> SerialConfig:
        """Build and return the current SerialConfig."""
        return SerialConfig(
            port=self.selected_port(),
            baudrate=int(self._baud_combo.currentText()),
            bytesize=DATA_BITS[self._data_combo.currentText()],
            parity=PARITIES[self._parity_combo.currentText()],
            stopbits=STOP_BITS[self._stop_combo.currentText()],
            flow_control=self._flow_combo.currentText(),
            dtr=self._dtr_check.isChecked(),
            rts=self._rts_check.isChecked(),
        )

    def _on_open_clicked(self):
        if self._manager.is_open:
            self._manager.close()
            self.close_clicked.emit()
            return

        port = self.selected_port()
        if not port:
            QMessageBox.warning(self, "Warning", "Please select a serial port.")
            return

        config = self.get_config()
        ok = self._manager.open(config)
        if ok:
            self.open_clicked.emit()
        else:
            QMessageBox.critical(self, "Error",
                f"Failed to open {port}.\nCheck if the port is already in use.")

    def _on_connection_changed(self, connected: bool):
        self._port_combo.setEnabled(not connected)
        self._baud_combo.setEnabled(not connected)
        self._data_combo.setEnabled(not connected)
        self._stop_combo.setEnabled(not connected)
        self._parity_combo.setEnabled(not connected)
        self._flow_combo.setEnabled(not connected)
        self._refresh_btn.setEnabled(not connected)

        if connected:
            self._open_btn.setText("Close")
            self._open_btn.setStyleSheet(
                "QPushButton { font-weight: bold; padding: 6px 20px; "
                "background-color: #f44336; color: white; border-radius: 4px; }"
                "QPushButton:hover { background-color: #d32f2f; }"
            )
        else:
            self._open_btn.setText("Open")
            self._open_btn.setStyleSheet(
                "QPushButton { font-weight: bold; padding: 6px 20px; "
                "background-color: #4CAF50; color: white; border-radius: 4px; }"
                "QPushButton:hover { background-color: #45a049; }"
            )
