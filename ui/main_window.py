from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QMainWindow, QMenuBar, QStatusBar, QSplitter, QMessageBox,
    QFileDialog, QWidget, QVBoxLayout,
)
from PySide6.QtGui import QAction, QFont

from core.serial_manager import SerialManager
from ui.config_panel import ConfigPanel
from ui.display_widget import DisplayWidget
from ui.send_panel import SendPanel


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Serial Debug Tool")
        self.resize(900, 750)

        self._manager = SerialManager(self)
        self._setup_ui()
        self._setup_menu()
        self._setup_status_bar()
        self._connect_signals()

    def _setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(4)

        # Horizontal splitter: left config | right content
        h_splitter = QSplitter(Qt.Orientation.Horizontal)

        self._config_panel = ConfigPanel(self._manager)
        self._config_panel.setMinimumWidth(220)
        self._config_panel.setMaximumWidth(300)

        # Right side: combined display + send panel
        v_splitter = QSplitter(Qt.Orientation.Vertical)

        self._display = DisplayWidget()
        self._send_panel = SendPanel()

        v_splitter.addWidget(self._display)
        v_splitter.addWidget(self._send_panel)
        v_splitter.setStretchFactor(0, 4)   # display: most space
        v_splitter.setStretchFactor(1, 1)   # send: compact
        v_splitter.setSizes([500, 140])

        h_splitter.addWidget(self._config_panel)
        h_splitter.addWidget(v_splitter)
        h_splitter.setStretchFactor(0, 0)   # config: fixed
        h_splitter.setStretchFactor(1, 1)   # right: stretches
        h_splitter.setSizes([240, 640])

        layout.addWidget(h_splitter)

    def _setup_menu(self):
        menubar = self.menuBar()

        # File menu
        file_menu = menubar.addMenu("&File")

        save_action = QAction("Save Received Data...", self)
        save_action.setShortcut("Ctrl+S")
        save_action.triggered.connect(self._save_received)
        file_menu.addAction(save_action)

        clear_action = QAction("Clear Display", self)
        clear_action.triggered.connect(self._clear_all)
        file_menu.addAction(clear_action)

        file_menu.addSeparator()
        exit_action = QAction("Exit", self)
        exit_action.setShortcut("Alt+F4")
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        # View menu
        view_menu = menubar.addMenu("&View")
        toggle_hex = QAction("Toggle HEX Display", self)
        toggle_hex.triggered.connect(self._display.toggle_mode)
        view_menu.addAction(toggle_hex)

        # Help menu
        help_menu = menubar.addMenu("&Help")
        about_action = QAction("About", self)
        about_action.triggered.connect(self._show_about)
        help_menu.addAction(about_action)

    def _setup_status_bar(self):
        self._status_bar = QStatusBar()
        self.setStatusBar(self._status_bar)
        self._status_bar.showMessage("Disconnected | Select a port and click Open")

    def _connect_signals(self):
        # Serial data flow: receive
        self._manager.data_received.connect(self._on_data_received)
        self._manager.connection_changed.connect(self._on_connection_changed)
        self._manager.error_occurred.connect(self._on_error)

        # DTR/RTS real-time control
        self._config_panel._dtr_check.toggled.connect(self._manager.set_dtr)
        self._config_panel._rts_check.toggled.connect(self._manager.set_rts)

        # Send panel → Serial manager + TX display
        self._send_panel.send_requested.connect(self._on_send)

    def _on_data_received(self, data: bytes):
        self._display.append_data(data, "rx")

    def _on_send(self, data: bytes):
        if not self._manager.is_open:
            QMessageBox.warning(self, "Warning", "Serial port is not open.")
            return
        self._manager.send(data)
        self._display.append_data(data, "tx")

    def _on_connection_changed(self, connected: bool):
        if connected:
            cfg = self._manager.config
            self._status_bar.showMessage(
                f"Connected | {cfg.port} @ {cfg.baudrate} | "
                f"{cfg.bytesize}{cfg.parity[0]}{cfg.stopbits}"
            )
        else:
            self._status_bar.showMessage("Disconnected")

    def _on_error(self, msg: str):
        self._status_bar.showMessage(f"Error: {msg}")
        QMessageBox.critical(self, "Serial Error", msg)

    def _save_received(self):
        text = self._display.get_text()
        if not text:
            QMessageBox.information(self, "Info", "No data to save.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Save Received Data", "serial_log.txt",
            "Text Files (*.txt);;All Files (*)"
        )
        if path:
            try:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(text)
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to save:\n{e}")

    def _clear_all(self):
        self._display.clear()

    def _show_about(self):
        QMessageBox.about(
            self, "About",
            "Serial Debug Tool v1.0\n\n"
            "A serial port debugging assistant.\n"
            "Built with Python + PySide6 + pyserial."
        )

    def closeEvent(self, event):
        if self._manager.is_open:
            self._manager.close()
        event.accept()
