import os
import json
import threading
import time
from PyQt5.QtWidgets import (
    QMainWindow, QCheckBox, QVBoxLayout, QWidget, QPushButton,
    QTableWidget, QTableWidgetItem, QHBoxLayout,
    QMessageBox, QHeaderView, QLineEdit, QLabel, QTabWidget, QTextEdit,
    QGroupBox, QFormLayout, QDialog, QDialogButtonBox, QInputDialog, QFileDialog,
    QGridLayout
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtGui import QFont
from utils.cb_helper import RealPhone, ADB
from app.worker import Worker
from PyQt5.QtWidgets import QComboBox
import requests
import os


class MainApp(QMainWindow):
    proxy_cell_update = pyqtSignal(str, str)  # (serial, ip) – thread-safe UI update
    def __init__(self):
        super().__init__()
        self.config_file = "config.json"
        self.selected_devices = []   # list of {serial, model}
        self.active_threads = {}
        self.devices = []
        self.device_config = {}
        self.loadConfig()
        self.applyStyles()
        self.initUI()
        self.proxy_cell_update.connect(self._updateProxyCell)
        self._pushGpsCoordsToHelper()

    # ─────────────────────────────────────────────────────────────────
    #  STYLES
    # ─────────────────────────────────────────────────────────────────
    def applyStyles(self):
        self.setStyleSheet("""
            QMainWindow, QDialog { background-color: #1e1e2e; }
            QTabWidget::pane { border: 1px solid #313244; background: #1e1e2e; border-radius: 5px; }
            QTabBar::tab { background: #313244; color: #cdd6f4; padding: 10px 20px;
                           border-top-left-radius: 5px; border-top-right-radius: 5px; margin-right: 2px; }
            QTabBar::tab:selected { background: #45475a; color: #89b4fa; border-bottom: 2px solid #89b4fa; }
            QGroupBox { border: 2px solid #313244; border-radius: 8px; margin-top: 20px;
                        font-weight: bold; color: #89b4fa; }
            QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 5px; }
            QLabel { color: #cdd6f4; font-size: 13px; }
            QLineEdit, QComboBox { background-color: #313244; color: #cdd6f4; border: 1px solid #45475a;
                                   border-radius: 4px; padding: 5px; }
            QLineEdit:focus, QComboBox:focus { border: 1px solid #89b4fa; }
            QComboBox::drop-down { border: none; }
            QComboBox QAbstractItemView { background-color: #1e1e2e; color: #cdd6f4; selection-background-color: #45475a; }
            QTextEdit { background-color: #313244; color: #cdd6f4; border: 1px solid #45475a; border-radius: 4px; }
            QPushButton { background-color: #89b4fa; color: #1e1e2e; border-radius: 5px;
                          padding: 8px 15px; font-weight: bold; }
            QPushButton:hover { background-color: #b4befe; }
            QPushButton:pressed { background-color: #74c7ec; }
            QPushButton#dangerBtn { background-color: #f38ba8; }
            QPushButton#dangerBtn:hover { background-color: #eba0ac; }
            QPushButton#warnBtn { background-color: #fab387; color: #1e1e2e; }
            QPushButton#warnBtn:hover { background-color: #f9e2af; }
            QTableWidget { background-color: #181825; color: #cdd6f4; gridline-color: #313244;
                           border: 1px solid #313244; border-radius: 5px;
                           selection-background-color: #45475a; selection-color: #89b4fa; outline: none; }
            QTableWidget QWidget#cellContainer { background-color: transparent; }
            QTableWidget::item { padding: 5px; }
            QAbstractItemView { background-color: #181825; alternate-background-color: #1e1e2e; }
            QHeaderView { background-color: #181825; }
            QHeaderView::section { background-color: #313244; color: #89b4fa; padding: 5px;
                                   border: 1px solid #1e1e2e; font-weight: bold; }
            QTableCornerButton::section { background-color: #313244; border: 1px solid #1e1e2e; }
            QCheckBox { color: #cdd6f4; }
            QCheckBox::indicator { width: 18px; height: 18px; }
            QMessageBox { background-color: #1e1e2e; }
            QMessageBox QLabel { color: #cdd6f4; }
            QMessageBox QPushButton { background-color: #89b4fa; color: #1e1e2e;
                                      border-radius: 4px; padding: 5px 15px; }
        """)

    # ─────────────────────────────────────────────────────────────────
    #  CONFIG
    # ─────────────────────────────────────────────────────────────────
    def loadConfig(self):
        self.stay_time = "60"
        self.data_list = ""
        self.xpath_timeout = "20"
        self.repeat_count = "1"
        self.use_tmproxy = False
        self.reset_3g = False
        self.reset_3g_wait = "8"
        self.clear_chrome = True
        self.gps_use_random = False
        self.gps_coords_text = "21.0285,105.8542\n10.7769,106.7009\n16.0544,108.2022"
        self.gmail_list = ""
        self.device_config = {}

        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, "r", encoding="utf-8") as f:
                    cfg = json.load(f)
                self.stay_time = cfg.get("stay_time", "60")
                self.data_list = cfg.get("data_list", "")
                self.xpath_timeout = cfg.get("xpath_timeout", "20")
                self.repeat_count = cfg.get("repeat_count", "1")
                self.use_tmproxy = cfg.get("use_tmproxy", False)
                self.reset_3g = cfg.get("reset_3g", False)
                self.reset_3g_wait = cfg.get("reset_3g_wait", "8")
                self.clear_chrome = cfg.get("clear_chrome", True)
                self.gps_use_random = cfg.get("gps_use_random", False)
                self.gps_coords_text = cfg.get("gps_coords_text", self.gps_coords_text)
                self.gmail_list = cfg.get("gmail_list", "")
                self.device_config = cfg.get("device_config", {})
            except Exception:
                pass
        else:
            self.saveConfig()

    def saveConfig(self):
        cfg = {
            "stay_time": self.stayTimeInput.text() if hasattr(self, 'stayTimeInput') else self.stay_time,
            "data_list": self.dataInputArea.toPlainText() if hasattr(self, 'dataInputArea') else self.data_list,
            "xpath_timeout": self.xpathTimeoutInput.text() if hasattr(self, 'xpathTimeoutInput') else self.xpath_timeout,
            "repeat_count": self.repeatCountInput.text() if hasattr(self, 'repeatCountInput') else self.repeat_count,
            "use_tmproxy": self.useTmProxyCb.isChecked() if hasattr(self, 'useTmProxyCb') else self.use_tmproxy,
            "reset_3g": self.reset3gCb.isChecked() if hasattr(self, 'reset3gCb') else self.reset_3g,
            "reset_3g_wait": self.reset3gWaitInput.text() if hasattr(self, 'reset3gWaitInput') else self.reset_3g_wait,
            "clear_chrome": self.clearChromeCb.isChecked() if hasattr(self, 'clearChromeCb') else self.clear_chrome,
            "gps_use_random": self.gpsRandomCb.isChecked() if hasattr(self, 'gpsRandomCb') else self.gps_use_random,
            "gps_coords_text": self.gpsCoordsArea.toPlainText() if hasattr(self, 'gpsCoordsArea') else self.gps_coords_text,
            "gmail_list": self.gmailInputArea.toPlainText() if hasattr(self, 'gmailInputArea') else self.gmail_list,
            "device_config": self._getDeviceConfigs(),
        }
        with open(self.config_file, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=4, ensure_ascii=False)

    def _getDeviceConfigs(self):
        configs = self.device_config.copy()
        for row in range(self.tableWidget.rowCount()):
            serial_item = self.tableWidget.item(row, 1)
            if not serial_item:
                continue
            serial = serial_item.text()
            data_col = self.tableWidget.item(row, 4).text() if self.tableWidget.item(row, 4) else ""
            gmail_col = self.tableWidget.item(row, 5).text() if self.tableWidget.item(row, 5) else ""
            
            if serial not in configs:
                configs[serial] = {}
            configs[serial]["data"] = data_col
            configs[serial]["gmail"] = gmail_col
        return configs

    # ─────────────────────────────────────────────────────────────────
    #  UI INIT
    # ─────────────────────────────────────────────────────────────────
    def initUI(self):
        self.setWindowTitle("Auto Phone - @huyit32")
        self.setGeometry(100, 100, 1250, 820)
        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)

        self.devicesTab = QWidget()
        self.tabs.addTab(self.devicesTab, "Thiết bị")
        self.initDevicesTab()

        self.clickAdsTab = QWidget()
        self.tabs.addTab(self.clickAdsTab, "Click Ads")
        self.initClickAdsTab()

        self.gmailTab = QWidget()
        self.tabs.addTab(self.gmailTab, "Account Gmail")
        self.initGmailTab()

        self.settingTab = QWidget()
        self.tabs.addTab(self.settingTab, "Cài đặt")
        self.initSettingTab()

    # ─────────────────────────────────────────────────────────────────
    #  TAB: DEVICES
    # ─────────────────────────────────────────────────────────────────
    def initDevicesTab(self):
        layout = QVBoxLayout()
        self.devicesTab.setLayout(layout)

        # Top bar
        topLayout = QHBoxLayout()
        self.selectAllCb = QCheckBox("Chọn tất cả")
        self.selectAllCb.stateChanged.connect(self.toggleSelectAll)

        scanBtn = QPushButton("Quét Phone")
        scanBtn.clicked.connect(self.refreshDevices)

        connectWifiBtn = QPushButton("Ket noi WiFi ADB")
        connectWifiBtn.clicked.connect(self.connectWifiDialog)

        bulkProxyBtn = QPushButton("Bulk Add Proxy")
        bulkProxyBtn.clicked.connect(self.bulkAddProxy)

        topLayout.addWidget(self.selectAllCb)
        topLayout.addStretch()
        topLayout.addWidget(bulkProxyBtn)
        topLayout.addWidget(connectWifiBtn)
        topLayout.addWidget(scanBtn)
        layout.addLayout(topLayout)

        # Table: Chọn | Serial | Model | Proxy/IP | Dữ liệu | Gmail | Trạng thái | Hành động
        self.tableWidget = QTableWidget()
        self.tableWidget.setColumnCount(8)
        self.tableWidget.setHorizontalHeaderLabels([
            "Chọn", "Serial", "Model",
            "Proxy / IP", "Dữ liệu (Key|Domain)", "Gmail (Email|Pass)", "Trạng thái", "Hành động"
        ])
        self.tableWidget.horizontalHeader().setDefaultAlignment(Qt.AlignCenter)
        self.tableWidget.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tableWidget.verticalHeader().setDefaultSectionSize(45) # Tăng chiều cao dòng để fit nút Set Proxy
        layout.addWidget(self.tableWidget)

        # Button panel
        self.button_panel = ButtonPanel(self)
        layout.addWidget(self.button_panel)

        # Load devices
        self.refreshDevices()

    # ─────────────────────────────────────────────────────────────────
    #  TAB: CLICK ADS
    # ─────────────────────────────────────────────────────────────────
    def initClickAdsTab(self):
        layout = QVBoxLayout()
        self.clickAdsTab.setLayout(layout)

        dataGroupBox = QGroupBox("Cấu hình dữ liệu mục tiêu")
        dataLayout = QVBoxLayout()
        dataGroupBox.setLayout(dataLayout)
        dataLayout.addWidget(QLabel("Danh sách Keyword|Domain (Mỗi dòng một mục):"))
        self.dataInputArea = QTextEdit()
        self.dataInputArea.setPlaceholderText("diệt mối|dietmoigiare24h.com\nmuỗi|dietmuoi.com")
        self.dataInputArea.setPlainText(self.data_list)
        dataLayout.addWidget(self.dataInputArea)
        layout.addWidget(dataGroupBox)

        btnLayout = QHBoxLayout()
        applyBtn = QPushButton("Áp dụng Data cho hàng đã chọn")
        applyBtn.clicked.connect(self.applyDataToDevices)
        saveBtn = QPushButton("Lưu cấu hình")
        saveBtn.clicked.connect(self.saveConfig)
        
        # Tự động lưu khi sửa text
        self.dataInputArea.textChanged.connect(self.saveConfig)
        btnLayout.addWidget(applyBtn)
        btnLayout.addWidget(saveBtn)
        layout.addLayout(btnLayout)
        
        # Add Execution buttons for this tab
        exec_layout = QHBoxLayout()
        exec_layout.addStretch()
        self.startAdsBtn = QPushButton("Bắt đầu Click Ads")
        self.startAdsBtn.setMinimumHeight(40)
        self.startAdsBtn.setMinimumWidth(160)
        self.startAdsBtn.setStyleSheet("background-color: #a6e3a1; color: #11111b; font-weight: bold; font-size: 14px; border-radius: 4px;")
        self.stopAdsBtn = QPushButton("Dừng")
        self.stopAdsBtn.setMinimumHeight(40)
        self.stopAdsBtn.setMinimumWidth(160)
        self.stopAdsBtn.setStyleSheet("background-color: #f38ba8; color: #11111b; font-weight: bold; font-size: 14px; border-radius: 4px;")
        self.startAdsBtn.clicked.connect(lambda: self.startAutomation(mode="search"))
        self.stopAdsBtn.clicked.connect(self.stopAutomation)
        exec_layout.addWidget(self.startAdsBtn)
        exec_layout.addWidget(self.stopAdsBtn)
        layout.addLayout(exec_layout)

        layout.addStretch()

    # ─────────────────────────────────────────────────────────────────
    #  TAB: GMAIL
    # ─────────────────────────────────────────────────────────────────
    def initGmailTab(self):
        layout = QVBoxLayout()
        self.gmailTab.setLayout(layout)

        gmailGroupBox = QGroupBox("Danh sách tài khoản Gmail")
        gmailLayout = QVBoxLayout()
        gmailGroupBox.setLayout(gmailLayout)
        gmailLayout.addWidget(QLabel("Mỗi dòng một mục (Định dạng: Email|Pass|2FA hoặc Email|Pass|Recovery|2FA):"))
        self.gmailInputArea = QTextEdit()
        self.gmailInputArea.setPlaceholderText("hquynhtuyet@gmail.com|MatKhau123|Secret2FA")
        self.gmailInputArea.setPlainText(self.gmail_list)
        gmailLayout.addWidget(self.gmailInputArea)
        layout.addWidget(gmailGroupBox)

        btnLayout = QHBoxLayout()
        applyGmailBtn = QPushButton("Áp dụng Gmail cho hàng đã chọn")
        applyGmailBtn.clicked.connect(self.applyGmailToDevices)
        saveGmailBtn = QPushButton("Lưu cấu hình")
        saveGmailBtn.clicked.connect(self.saveConfig)
        
        # Tự động lưu khi sửa text
        self.gmailInputArea.textChanged.connect(self.saveConfig)

        btnLayout.addWidget(applyGmailBtn)
        btnLayout.addWidget(saveGmailBtn)
        layout.addLayout(btnLayout)

        layout.addStretch()

    # ─────────────────────────────────────────────────────────────────
    #  TAB: SETTINGS
    # ─────────────────────────────────────────────────────────────────
    def initSettingTab(self):
        layout = QVBoxLayout()
        self.settingTab.setLayout(layout)

        # ── Thông số automation ────────────────────────────────────
        optGroup = QGroupBox("Thông số cấu hình")
        optLayout = QFormLayout()
        optGroup.setLayout(optLayout)

        self.stayTimeInput = QLineEdit(str(self.stay_time))
        self.stayTimeInput.setFixedWidth(80)
        optLayout.addRow(QLabel("Thời gian ở lại (giây):"), self.stayTimeInput)

        self.xpathTimeoutInput = QLineEdit(str(self.xpath_timeout))
        self.xpathTimeoutInput.setFixedWidth(80)
        optLayout.addRow(QLabel("Timeout XPath (giây):"), self.xpathTimeoutInput)

        self.repeatCountInput = QLineEdit(str(self.repeat_count))
        self.repeatCountInput.setFixedWidth(80)
        optLayout.addRow(QLabel("Số lần lặp lại:"), self.repeatCountInput)

        layout.addWidget(optGroup)

        # ── TMProxy ────────────────────────────────────────────────
        tmGroup = QGroupBox("Cấu hình TMProxy (Xoay IP qua API)")
        tmLayout = QFormLayout()
        tmGroup.setLayout(tmLayout)

        self.useTmProxyCb = QCheckBox("Sử dụng TMProxy (tự động xoay IP)")
        self.useTmProxyCb.setChecked(bool(self.use_tmproxy))
        tmLayout.addRow(QLabel("Kích hoạt:"), self.useTmProxyCb)
        tmLayout.addRow(QLabel("Lưu ý:"), QLabel("Nhập API Key vào cột 'TMProxy Key' trong bảng thiết bị."))

        layout.addWidget(tmGroup)

        # ── Reset 3G ───────────────────────────────────────────────
        r3gGroup = QGroupBox("Reset 3G (Đổi IP qua Mobile Data)")
        r3gLayout = QFormLayout()
        r3gGroup.setLayout(r3gLayout)

        self.reset3gCb = QCheckBox("Tự động Reset 3G sau mỗi lần chạy (tắt/bật data)")
        self.reset3gCb.setChecked(bool(self.reset_3g))
        r3gLayout.addRow(QLabel("Kích hoạt:"), self.reset3gCb)

        self.reset3gWaitInput = QLineEdit(str(self.reset_3g_wait))
        self.reset3gWaitInput.setFixedWidth(60)
        r3gLayout.addRow(QLabel("Thời gian chờ sau Reset (giây):"), self.reset3gWaitInput)
        r3gLayout.addRow(QLabel("Lưu ý:"), QLabel("Tắt TMProxy nếu dùng Reset 3G. Yêu cầu SIM Data."))

        layout.addWidget(r3gGroup)

        # ── Dọn dẹp trình duyệt ──────────────────────────────────────
        clearGroup = QGroupBox("Xoá dữ liệu Chrome")
        clearLayout = QFormLayout()
        clearGroup.setLayout(clearLayout)
        self.clearChromeCb = QCheckBox("Dọn dẹp Chrome trước mỗi lượt chạy (Xóa đăng nhập cũ)")
        self.clearChromeCb.setChecked(bool(self.clear_chrome))
        clearLayout.addRow(QLabel("Click Ads:"), self.clearChromeCb)
        clearLayout.addRow(QLabel("⚠ Lưu ý:"), QLabel(
            "Bật option này sẽ XOÁ luôn quyền vị trí của Chrome → mỗi lượt phải chạy\n"
            "🌍 Setup Chrome Location lại. Tắt option này để setup chỉ cần làm 1 lần."
        ))
        layout.addWidget(clearGroup)

        # ── GPS Mode ─────────────────────────────────────────────────
        gpsGroup = QGroupBox("Fake GPS (Lexa)")
        gpsLayout = QVBoxLayout()
        gpsGroup.setLayout(gpsLayout)

        self.gpsRandomCb = QCheckBox("Dùng toạ độ random từ list bên dưới (bỏ tick = theo IP của proxy)")
        self.gpsRandomCb.setChecked(bool(self.gps_use_random))
        gpsLayout.addWidget(self.gpsRandomCb)

        gpsLayout.addWidget(QLabel("Danh sách toạ độ (mỗi dòng 1 cặp lat,lng):"))
        self.gpsCoordsArea = QTextEdit()
        self.gpsCoordsArea.setPlaceholderText(
            "21.0285,105.8542\n10.7769,106.7009\n16.0544,108.2022\n..."
        )
        self.gpsCoordsArea.setPlainText(self.gps_coords_text)
        self.gpsCoordsArea.setMinimumHeight(120)
        gpsLayout.addWidget(self.gpsCoordsArea)

        gpsHint = QLabel(
            "Khi bật random: mỗi phone sẽ random 1 toạ độ riêng từ list này.\n"
            "Lưu Cài Đặt sau khi sửa để áp dụng."
        )
        gpsHint.setStyleSheet("color: #a6adc8; font-size: 11px;")
        gpsHint.setWordWrap(True)
        gpsLayout.addWidget(gpsHint)

        layout.addWidget(gpsGroup)

        # ── Nút Lưu Cài Đặt ─────────────────────────────────────────
        saveBtnLayout = QHBoxLayout()
        saveBtn = QPushButton("Lưu Cài Đặt")
        saveBtn.setFixedWidth(150)
        saveBtn.clicked.connect(self.saveSettings)
        saveBtnLayout.addStretch()
        saveBtnLayout.addWidget(saveBtn)
        saveBtnLayout.addStretch()
        
        layout.addLayout(saveBtnLayout)
        layout.addStretch()

    def saveSettings(self):
        self.saveConfig()
        coords = self._pushGpsCoordsToHelper()
        QMessageBox.information(
            self, "Thành công",
            f"Đã lưu cài đặt thành công!\nGPS list: {len(coords)} toạ độ."
        )

    # ─────────────────────────────────────────────────────────────────
    #  DEVICE MANAGEMENT
    # ─────────────────────────────────────────────────────────────────
    def refreshDevices(self):
        """Scan ADB for connected real phones."""
        self.devices = RealPhone.get_devices()
        self.selected_devices = []
        if hasattr(self, 'selectAllCb'):
            self.selectAllCb.setChecked(False)
        self.populateTable()
        if not self.devices:
            QMessageBox.information(self, "Thông báo",
                "Không tìm thấy thiết bị nào.\n"
                "• Đảm bảo đã bật USB Debugging\n"
                "• Kết nối cáp USB hoặc dùng ADB WiFi")

    def populateTable(self):
        self.tableWidget.setRowCount(len(self.devices))
        for row, dev in enumerate(self.devices):
            serial = dev["serial"]
            model = dev["model"]
            saved = self.device_config.get(serial, {})

            # Col 0: checkbox
            container = QWidget()
            container.setObjectName("cellContainer")
            c_layout = QHBoxLayout(container)
            cb = QCheckBox()
            c_layout.addWidget(cb)
            c_layout.setAlignment(Qt.AlignCenter)
            c_layout.setContentsMargins(0, 0, 0, 0)
            cb.stateChanged.connect(self.deviceSelected)
            self.tableWidget.setCellWidget(row, 0, container)

            # Col 1: Serial
            self._setReadOnly(row, 1, serial, center=True)
            # Col 2: Model
            self._setReadOnly(row, 2, model, center=True)
            # Col 3: Proxy/IP
            proxy_display = saved.get("proxy", "")
            if proxy_display:
                p_type = saved.get("proxy_type", "http").upper()
                proxy_display = f"[{p_type}] {proxy_display}"
            else:
                proxy_display = "None"
            self._setReadOnly(row, 3, proxy_display, center=True)
            # Col 4: Data
            item_data = QTableWidgetItem(saved.get("data", ""))
            item_data.setTextAlignment(Qt.AlignCenter)
            self.tableWidget.setItem(row, 4, item_data)
            # Col 5: Gmail
            item_gmail = QTableWidgetItem(saved.get("gmail", ""))
            item_gmail.setTextAlignment(Qt.AlignCenter)
            self.tableWidget.setItem(row, 5, item_gmail)
            # Col 6: Status
            self._setReadOnly(row, 6, "Chưa khởi động", center=True)
            # Col 7: Action Button
            action_widget = QWidget()
            action_widget.setObjectName("cellContainer")
            action_layout = QHBoxLayout(action_widget)
            action_layout.setContentsMargins(4, 4, 4, 4)
            btn_proxy = QPushButton("Set Proxy")
            btn_proxy.clicked.connect(lambda checked, s=serial: self.openProxyDialog(s))
            action_layout.addWidget(btn_proxy)
            action_layout.setAlignment(Qt.AlignCenter)
            self.tableWidget.setCellWidget(row, 7, action_widget)

    def _setReadOnly(self, row, col, text, center=False):
        item = QTableWidgetItem(text)
        item.setFlags(item.flags() & ~Qt.ItemIsEditable)
        if center:
            item.setTextAlignment(Qt.AlignCenter)
        self.tableWidget.setItem(row, col, item)

    def deviceSelected(self, state):
        sender = self.sender()
        for row in range(self.tableWidget.rowCount()):
            widget = self.tableWidget.cellWidget(row, 0)
            if widget and widget.findChild(QCheckBox) == sender:
                dev = self.devices[row]
                if state == Qt.Checked:
                    if not any(d["serial"] == dev["serial"] for d in self.selected_devices):
                        self.selected_devices.append(dev)
                else:
                    self.selected_devices = [d for d in self.selected_devices
                                             if d["serial"] != dev["serial"]]
                return

    def toggleSelectAll(self, state):
        for row in range(self.tableWidget.rowCount()):
            w = self.tableWidget.cellWidget(row, 0)
            if w:
                cb = w.findChild(QCheckBox)
                if cb:
                    cb.setChecked(state == Qt.Checked)

    def updateDeviceStatus(self, serial, status):
        for row, dev in enumerate(self.devices):
            if dev["serial"] == serial:
                item = self.tableWidget.item(row, 6) # Column 6 is Trạng thái
                if item:
                    item.setText(status)
                    item.setTextAlignment(Qt.AlignCenter)
                return

    # ─────────────────────────────────────────────────────────────────
    #  ACTIONS
    # ─────────────────────────────────────────────────────────────────
    def reset3GSelected(self):
        """Reset 3G (mobile data toggle) on selected devices."""
        if not self.selected_devices:
            QMessageBox.warning(self, "Lỗi", "Chưa chọn thiết bị nào.")
            return
        for dev in self.selected_devices:
            serial = dev["serial"]
            self.updateDeviceStatus(serial, "Resetting 3G...")
            def do_reset(s=serial):
                try:
                    wait = int(self.reset3gWaitInput.text().strip() if hasattr(self, 'reset3gWaitInput') else "8")
                except:
                    wait = 8
                RealPhone.reset_3g(s, wait)
                self.updateDeviceStatus(s, "3G Reset ✓")
            t = threading.Thread(target=do_reset, daemon=True)
            t.start()

    def rebootSelected(self):
        """Reboot selected devices."""
        if not self.selected_devices:
            QMessageBox.warning(self, "Lỗi", "Chưa chọn thiết bị nào.")
            return
        reply = QMessageBox.question(self, "Xác nhận", 
            f"Reboot {len(self.selected_devices)} thiết bị?",
            QMessageBox.Yes | QMessageBox.No)
        if reply != QMessageBox.Yes:
            return
        for dev in self.selected_devices:
            serial = dev["serial"]
            self.updateDeviceStatus(serial, "Rebooting...")
            def do_reboot(s=serial):
                RealPhone.reboot(s)
                RealPhone.wait_for_boot(s)
                self.updateDeviceStatus(s, "Reboot ✓")
            t = threading.Thread(target=do_reboot, daemon=True)
            t.start()

    def clearChromeSelected(self):
        """Clear Chrome data on selected devices."""
        if not self.selected_devices:
            QMessageBox.warning(self, "Lỗi", "Chưa chọn thiết bị nào.")
            return
        for dev in self.selected_devices:
            serial = dev["serial"]
            self.updateDeviceStatus(serial, "Clearing Chrome...")
            def do_clear(s=serial):
                RealPhone.app_stop(s, "com.android.chrome")
                RealPhone.app_clear(s, "com.android.chrome")
                self.updateDeviceStatus(s, "Chrome Cleared ✓")
            t = threading.Thread(target=do_clear, daemon=True)
            t.start()

    def checkIPSelected(self):
        """Check current public IP of selected devices."""
        if not self.selected_devices:
            QMessageBox.warning(self, "Lỗi", "Chưa chọn thiết bị nào.")
            return
        for dev in self.selected_devices:
            serial = dev["serial"]
            self.updateDeviceStatus(serial, "Checking IP...")
            def do_check(s=serial):
                # 1. Wake screen
                RealPhone.wake_up(s)
                time.sleep(0.5)
                # 2. Mở Chrome vào trang check IP để user thấy trực quan
                ADB.run(s, 'shell am start -a android.intent.action.VIEW -d "https://api.ipify.org" com.android.chrome', timeout=10)
                time.sleep(4)  # Chờ Chrome load xong
                # 3. Lấy IP qua shell
                ip = RealPhone.check_ip(s)
                self.updateDeviceStatus(s, f"IP: {ip}")
                # Emit signal → _updateProxyCell chạy trên main thread (thread-safe)
                self.proxy_cell_update.emit(s, ip)
            t = threading.Thread(target=do_check, daemon=True)
            t.start()


    def _updateProxyCell(self, serial: str, ip: str):
        """Cập nhật cột Proxy/IP (col 3) trên main thread – thread-safe."""
        for row, d in enumerate(self.devices):
            if d["serial"] == serial:
                item = self.tableWidget.item(row, 3)
                if item:
                    item.setText(ip)
                    item.setTextAlignment(Qt.AlignCenter)
                break

    def setProxySelected(self):
        """
        Set system proxy + mở Chrome + auto-fill popup Proxy Authentication.
        Flow:
          1. RealPhone.change_proxy (ADB system settings)
          2. Force-stop Chrome, mở lại với URL blank
          3. Chrome hiện popup 'Proxy requires authentication' → handle_proxy_auth
             tự điền user/pass + click Sign in
        """
        if not self.selected_devices:
            QMessageBox.warning(self, "Lỗi", "Chưa chọn thiết bị nào.")
            return
        for dev in self.selected_devices:
            serial = dev["serial"]
            cfg = self.device_config.get(serial, {})
            proxy_val = cfg.get("proxy", "")
            proxy_type = cfg.get("proxy_type", "http")
            if not proxy_val:
                self.updateDeviceStatus(serial, "Chua co proxy trong config")
                continue
            self.updateDeviceStatus(serial, f"Set Proxy [{proxy_type.upper()}]...")
            t = threading.Thread(
                target=self._do_set_proxy_with_chrome_auth,
                args=(serial, proxy_val, proxy_type),
                daemon=True,
            )
            t.start()

    def _do_set_proxy_with_chrome_auth(self, serial, proxy_val, proxy_type):
        """Worker: set system proxy → open Chrome → auto fill proxy auth popup."""
        import uiautomator2 as u2
        from app.automation.chrome_utils import handle_proxy_auth

        CHROME_PKG = "com.android.chrome"

        # 1. Set system proxy qua ADB
        try:
            RealPhone.change_proxy(serial, proxy_val, proxy_type)
            self.proxy_cell_update.emit(serial, f"[SYS-{proxy_type.upper()}] {proxy_val}")
            self.updateDeviceStatus(serial, "Proxy set -> mo Chrome...")
            print(f"[{serial}] System proxy set: {proxy_val}")
        except Exception as e:
            print(f"[{serial}] change_proxy err: {e}")
            self.updateDeviceStatus(serial, "Proxy fail")
            return

        time.sleep(1.0)

        # 2. Force-stop Chrome rồi mở lại để trigger proxy auth popup
        try:
            ADB.run(serial, f"shell am force-stop {CHROME_PKG}")
            time.sleep(0.8)
            url = "https://www.google.com"
            ADB.run(serial, f'shell am start -a android.intent.action.VIEW '
                            f'-d "{url}" -n {CHROME_PKG}/com.google.android.apps.chrome.Main')
            time.sleep(4)
        except Exception as e:
            print(f"[{serial}] open Chrome err: {e}")
            self.updateDeviceStatus(serial, "Chrome open err")
            return

        # 3. Connect u2 + auto fill proxy auth popup (nếu proxy có user:pass)
        try:
            d = u2.connect(serial)
        except Exception as e:
            print(f"[{serial}] u2 connect err: {e}")
            self.updateDeviceStatus(serial, "u2 connect err")
            return

        if proxy_val.count(":") >= 3:
            self.updateDeviceStatus(serial, "Fill Proxy Auth...")
            try:
                handle_proxy_auth(d, proxy_val, emulator_name=serial)
                self.updateDeviceStatus(serial, f"Proxy OK [{proxy_type.upper()}] - auth filled")
            except Exception as e:
                print(f"[{serial}] handle_proxy_auth err: {e}")
                self.updateDeviceStatus(serial, "Auth fill err")
        else:
            self.updateDeviceStatus(serial, f"Proxy OK [{proxy_type.upper()}] - no auth")

    def removeProxySelected(self):
        """Remove proxy from selected devices."""
        if not self.selected_devices:
            QMessageBox.warning(self, "Lỗi", "Chưa chọn thiết bị nào.")
            return
        for dev in self.selected_devices:
            serial = dev["serial"]
            self.updateDeviceStatus(serial, "Removing proxy...")
            def do_remove(s=serial):
                RealPhone.remove_proxy(s)
                # Xóa proxy khỏi config
                if s in self.device_config:
                    self.device_config[s]["proxy"] = ""
                self.proxy_cell_update.emit(s, "None")
                self.updateDeviceStatus(s, "Proxy Removed ✓")
            t = threading.Thread(target=do_remove, daemon=True)
            t.start()

    def resetToNormalSelected(self):
        """Reset thiết bị về trạng thái bình thường: gỡ proxy, khôi phục bàn phím, kill app, về home."""
        if not self.selected_devices:
            QMessageBox.warning(self, "Lỗi", "Chưa chọn thiết bị nào.")
            return
        for dev in self.selected_devices:
            serial = dev["serial"]
            self.updateDeviceStatus(serial, "Đang reset device...")
            def do_reset(s=serial):
                # 1. Gỡ proxy
                RealPhone.remove_proxy(s)
                if s in self.device_config:
                    self.device_config[s]["proxy"] = ""
                self.proxy_cell_update.emit(s, "None")
                print(f"[{s}] Reset: Proxy removed")
                # 2. Khôi phục bàn phím
                RealPhone.restore_keyboard(s)
                print(f"[{s}] Reset: Keyboard restored")
                # 3. Kill Chrome
                RealPhone.app_stop(s, "com.android.chrome")
                # 4. Về Home
                ADB.run(s, "shell input keyevent KEYCODE_HOME")
                self.updateDeviceStatus(s, "Đã reset về device ✓")
            t = threading.Thread(target=do_reset, daemon=True)
            t.start()

    def killAppsSelected(self):
        """Kill all running apps on selected devices."""
        if not self.selected_devices:
            QMessageBox.warning(self, "Lỗi", "Chưa chọn thiết bị nào.")
            return
        for dev in self.selected_devices:
            serial = dev["serial"]
            self.updateDeviceStatus(serial, "Killing apps...")
            def do_kill(s=serial):
                RealPhone.kill_all_apps(s)
                self.updateDeviceStatus(s, "Apps Killed ✓")
            t = threading.Thread(target=do_kill, daemon=True)
            t.start()

    def screenshotSelected(self):
        """Take screenshot from selected devices and open."""
        if not self.selected_devices:
            QMessageBox.warning(self, "Lỗi", "Chưa chọn thiết bị nào.")
            return
        for dev in self.selected_devices:
            serial = dev["serial"]
            self.updateDeviceStatus(serial, "Screenshot...")
            def do_screenshot(s=serial):
                path = RealPhone.screenshot(s)
                self.updateDeviceStatus(s, f"Screenshot ✓")
                # Open the screenshot
                try:
                    os.startfile(path)
                except Exception:
                    pass
            t = threading.Thread(target=do_screenshot, daemon=True)
            t.start()

    def findPhoneSelected(self):
        """Find the selected phones by playing sound and waking screen."""
        if not self.selected_devices:
            QMessageBox.warning(self, "Lỗi", "Chưa chọn thiết bị nào.")
            return
        for dev in self.selected_devices:
            serial = dev["serial"]
            self.updateDeviceStatus(serial, "Tìm điện thoại...")
            def do_find(s=serial):
                RealPhone.find_phone(s)
                self.updateDeviceStatus(s, "Đang chuông 🔊")
            t = threading.Thread(target=do_find, daemon=True)
            t.start()

    def wakeUpAllSelected(self):
        """Wake up ALL devices in the table."""
        if not self.devices:
            QMessageBox.warning(self, "Lỗi", "Không có thiết bị nào trong danh sách.")
            return
        for dev in self.devices:
            serial = dev["serial"]
            self.updateDeviceStatus(serial, "Waking up...")
            def do_wake(s=serial):
                RealPhone.wake_up(s)
                self.updateDeviceStatus(s, "Đã sáng màn hình")
            t = threading.Thread(target=do_wake, daemon=True)
            t.start()

    def bulkTypeSelected(self):
        """Send generic text to selected devices via AdbIME."""
        if not self.selected_devices:
            QMessageBox.warning(self, "Lỗi", "Chưa chọn thiết bị nào.")
            return
        text, ok = QInputDialog.getText(self, "Nhập văn bản hàng loạt", "Nhập chuỗi / Link (Hỗ trợ tiếng Việt):")
        if ok and text:
            for dev in self.selected_devices:
                serial = dev["serial"]
                self.updateDeviceStatus(serial, "Đang nhập text...")
                def do_type(s=serial, txt=text):
                    RealPhone.send_text_vn(s, txt)
                    self.updateDeviceStatus(s, "Đã dán Text ✓")
                t = threading.Thread(target=do_type, daemon=True)
                t.start()

    def installApkSelected(self):
        """Auto install tất cả APK trong folder ./apk/ lên các device đã chọn."""
        if not self.selected_devices:
            QMessageBox.warning(self, "Lỗi", "Chưa chọn thiết bị nào.")
            return

        # Scan folder apk/
        apk_folder = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "apk")
        if not os.path.isdir(apk_folder):
            os.makedirs(apk_folder, exist_ok=True)

        apk_files = [f for f in os.listdir(apk_folder)
                     if f.lower().endswith((".apk", ".apkm", ".xapk", ".apks"))]
        if not apk_files:
            QMessageBox.warning(
                self, "Folder APK trống",
                f"Không tìm thấy file .apk nào trong:\n{apk_folder}\n\n"
                "Hãy bỏ APK Postern (com.tunnelworkshop.postern) vào folder này rồi bấm lại.\n"
                "Postern là app proxy chính dùng để auto auth proxy thay cho Chrome popup."
            )
            return

        # Lấy package name của từng APK 1 lần (cache)
        apk_info = []  # list of (path, package_name)
        for f in apk_files:
            path = os.path.join(apk_folder, f)
            pkg = RealPhone.get_apk_package_name(path)
            apk_info.append((path, pkg))

        for dev in self.selected_devices:
            serial = dev["serial"]
            self.updateDeviceStatus(serial, f"Check {len(apk_info)} APK...")
            def do_install(s=serial, infos=apk_info):
                ok_count = 0
                skip_count = 0
                fail_count = 0
                installed_lexa = False
                for path, pkg in infos:
                    try:
                        # Đã cài rồi → skip
                        if pkg and RealPhone.is_package_installed(s, pkg):
                            skip_count += 1
                            # Vẫn re-grant quyền cho Lexa nếu đã cài (idempotent)
                            if pkg == "com.lexa.fakegps":
                                installed_lexa = True
                            print(f"[{s}] Skip {os.path.basename(path)} (đã cài: {pkg})")
                            continue
                        if RealPhone.install_apk(s, path):
                            ok_count += 1
                            if pkg == "com.lexa.fakegps":
                                installed_lexa = True
                        else:
                            fail_count += 1
                    except Exception as e:
                        fail_count += 1
                        print(f"[{s}] Install {path} err: {e}")

                # Auto setup Lexa mock location nếu vừa cài hoặc đã có
                if installed_lexa:
                    try:
                        from app.automation.gps_helper import grant_mock_location
                        grant_mock_location(s)
                        print(f"[{s}] Lexa mock location granted")
                    except Exception as e:
                        print(f"[{s}] Lexa grant err: {e}")

                total = len(infos)
                if fail_count == 0:
                    if ok_count == 0:
                        self.updateDeviceStatus(s, f"APK đã cài đủ ✓ (skip {skip_count}/{total})")
                    else:
                        self.updateDeviceStatus(s, f"Cài APK ✓ (mới {ok_count}, skip {skip_count})")
                else:
                    self.updateDeviceStatus(s, f"Lỗi: ok {ok_count}, skip {skip_count}, fail {fail_count}")
            t = threading.Thread(target=do_install, daemon=True)
            t.start()

    def syncTimezoneSelected(self):
        """Sync timezone of selected devices based on their current public IP."""
        if not self.selected_devices:
            QMessageBox.warning(self, "Lỗi", "Chưa chọn thiết bị nào.")
            return
        for dev in self.selected_devices:
            serial = dev["serial"]
            self.updateDeviceStatus(serial, "Sync Timezone...")
            def do_sync(s=serial):
                tz = RealPhone.sync_timezone(s)
                status = f"Timezone: {tz}" if tz else "Đồng bộ Timezone lỗi"
                self.updateDeviceStatus(s, status)
            t = threading.Thread(target=do_sync, daemon=True)
            t.start()

    def grantPermissionsSelected(self):
        """Grant common permissions to a specific app on selected devices."""
        if not self.selected_devices:
            QMessageBox.warning(self, "Lỗi", "Chưa chọn thiết bị nào.")
            return
        pkg, ok = QInputDialog.getText(self, "Cấp full quyền", "Nhập Package Name:", QLineEdit.Normal, "com.android.chrome")
        if ok and pkg:
            for dev in self.selected_devices:
                serial = dev["serial"]
                self.updateDeviceStatus(serial, f"Đang cấp quyền {pkg}...")
                def do_grant(s=serial, p=pkg):
                    RealPhone.grant_permissions(s, p)
                    self.updateDeviceStatus(s, "Đã cấp full quyền ✓")
                t = threading.Thread(target=do_grant, daemon=True)
                t.start()
                
    def _currentGpsMode(self):
        """Đọc global checkbox 'Dùng toạ độ random' từ Setting tab."""
        if hasattr(self, 'gpsRandomCb') and self.gpsRandomCb.isChecked():
            return "random_file"
        return "ip"

    def _pushGpsCoordsToHelper(self):
        """Push text từ gpsCoordsArea (hoặc cấu hình đã load) vào gps_helper cache."""
        from app.automation.gps_helper import set_coords_from_text
        text = self.gpsCoordsArea.toPlainText() if hasattr(self, 'gpsCoordsArea') else self.gps_coords_text
        return set_coords_from_text(text)

    def lockRotationSelected(self):
        """Khoá xoay portrait native — tắt cả overlay của ahapps để Chrome popup geolocation hiện được."""
        if not self.selected_devices:
            QMessageBox.warning(self, "Lỗi", "Chưa chọn thiết bị nào.")
            return
        for dev in self.selected_devices:
            serial = dev["serial"]
            self.updateDeviceStatus(serial, "Khoá xoay...")
            def do_lock(s=serial):
                ADB.run(s, "shell appops set ahapps.controlthescreenorientation SYSTEM_ALERT_WINDOW deny")
                ADB.run(s, "shell settings put system accelerometer_rotation 0")
                ADB.run(s, "shell settings put system user_rotation 0")
                self.updateDeviceStatus(s, "🔒 Đã khoá portrait")
            t = threading.Thread(target=do_lock, daemon=True)
            t.start()

    def unlockRotationSelected(self):
        """Mở lại auto-rotate."""
        if not self.selected_devices:
            QMessageBox.warning(self, "Lỗi", "Chưa chọn thiết bị nào.")
            return
        for dev in self.selected_devices:
            serial = dev["serial"]
            self.updateDeviceStatus(serial, "Mở xoay...")
            def do_unlock(s=serial):
                ADB.run(s, "shell settings put system accelerometer_rotation 1")
                self.updateDeviceStatus(s, "🔓 Auto-rotate ON")
            t = threading.Thread(target=do_unlock, daemon=True)
            t.start()

    def setupChromeLocationSelected(self):
        """
        Pre-grant Chrome geolocation cho google.com — chạy 1 lần sau khi clear Chrome.
        Sau khi setup xong, Chrome lưu vĩnh viễn → các lần sau Lexa đổi tọa độ là
        Chrome tự pickup, không hỏi popup nữa (miễn là không pm clear lại).
        """
        if not self.selected_devices:
            QMessageBox.warning(self, "Lỗi", "Chưa chọn thiết bị nào.")
            return

        # Cảnh báo trước nếu user đang bật auto clear Chrome
        if hasattr(self, 'clearChromeCb') and self.clearChromeCb.isChecked():
            ret = QMessageBox.question(
                self, "Cảnh báo",
                "Bạn đang bật 'Dọn dẹp Chrome trước mỗi lượt chạy'.\n\n"
                "Mỗi lần dọn dẹp sẽ XOÁ luôn quyền vị trí của Chrome → bạn sẽ phải "
                "chạy Setup Location lại sau mỗi lượt.\n\n"
                "Nên TẮT option đó trong tab Cài Đặt để setup chỉ cần chạy 1 lần.\n\n"
                "Vẫn tiếp tục setup?",
                QMessageBox.Yes | QMessageBox.No
            )
            if ret != QMessageBox.Yes:
                return

        self._pushGpsCoordsToHelper()
        for dev in self.selected_devices:
            serial = dev["serial"]
            self.updateDeviceStatus(serial, "🌍 Setup Chrome Location...")
            t = threading.Thread(target=self._do_setup_chrome_location,
                                 args=(serial,), daemon=True)
            t.start()

    def _do_setup_chrome_location(self, serial):
        """Worker — pre-grant Chrome geolocation cho 1 phone."""
        try:
            import uiautomator2 as u2
            from app.automation.chrome_utils import dismiss_location_popup
            from app.automation.gps_helper import setup_fake_gps_smart

            CHROME_PKG = "com.android.chrome"

            # 0. Set fake GPS qua Lexa trước (auto Play/Go) — theo mode global ở Setting
            cfg = self.device_config.get(serial, {})
            proxy = cfg.get("proxy", "")
            gps_mode = self._currentGpsMode()
            # Fallback: mode=ip mà chưa có proxy → tự chuyển sang random list
            if gps_mode == "ip" and not proxy:
                gps_mode = "random_file"
                self.updateDeviceStatus(serial, "🎲 Không có proxy → dùng random list")
            label = "🎲 Set fake GPS random..." if gps_mode == "random_file" else "📍 Lookup IP location..."
            self.updateDeviceStatus(serial, label)
            gps_ok, gps_loc = setup_fake_gps_smart(serial, proxy, gps_mode=gps_mode)
            if gps_ok and gps_loc:
                src = "🎲" if gps_mode == "random_file" else "📍"
                self.updateDeviceStatus(
                    serial,
                    f"{src} GPS ✓ {gps_loc.get('city','?')} → setup Chrome..."
                )
            else:
                self.updateDeviceStatus(serial, "⚠ Lexa GPS fail → vẫn tiếp tục Chrome")

            # 0.5. Set system proxy qua ADB TRƯỚC khi mở Chrome.
            #      Chrome sẽ hiện popup auth nếu proxy có user:pass → auto fill
            #      bằng handle_proxy_auth() sau khi mở Chrome.
            proxy_type = cfg.get("proxy_type", "http")
            if proxy:
                self.updateDeviceStatus(serial, f"Set Proxy [{proxy_type.upper()}]...")
                try:
                    RealPhone.change_proxy(serial, proxy, proxy_type)
                    self.proxy_cell_update.emit(serial, f"[SYS-{proxy_type.upper()}] {proxy}")
                    self.updateDeviceStatus(serial, f"Proxy OK -> mo Chrome...")
                    print(f"[{serial}] System proxy set OK")
                    time.sleep(1.0)
                except Exception as e:
                    print(f"[{serial}] change_proxy err: {e}")
                    self.updateDeviceStatus(serial, "Proxy err -> van tiep tuc Chrome")
            else:
                print(f"[{serial}] Khong co proxy -> bo qua Set Proxy")

            # 1. Tắt overlay block (Lexa + ahapps) để Android không chặn permission popup
            ADB.run(serial, "shell appops set com.lexa.fakegps SYSTEM_ALERT_WINDOW deny")
            ADB.run(serial, "shell appops set ahapps.controlthescreenorientation SYSTEM_ALERT_WINDOW deny")

            # 2. Grant Android-level location permission cho Chrome (cần thiết)
            ADB.run(serial, f"shell pm grant {CHROME_PKG} android.permission.ACCESS_FINE_LOCATION")
            ADB.run(serial, f"shell pm grant {CHROME_PKG} android.permission.ACCESS_COARSE_LOCATION")
            ADB.run(serial, f"shell appops set {CHROME_PKG} android:fine_location allow")
            ADB.run(serial, f"shell appops set {CHROME_PKG} android:coarse_location allow")

            # 3. Bật location service native
            ADB.run(serial, "shell settings put secure location_mode 3")
            ADB.run(serial, "shell cmd location set-location-enabled true")

            # 4. Force-stop Chrome rồi mở lại với URL trigger geolocation
            ADB.run(serial, f"shell am force-stop {CHROME_PKG}")
            time.sleep(0.8)

            # URL google search "thoi tiet" → Google Search trigger geolocation request
            url = "https://www.google.com/search?q=thoi+tiet+gan+day&hl=vi"
            ADB.run(serial, f'shell am start -a android.intent.action.VIEW '
                            f'-d "{url}" -n {CHROME_PKG}/com.google.android.apps.chrome.Main')
            time.sleep(5)

            # 5. Connect uiautomator2 và auto-click "Cho phép" trên popup
            d = u2.connect(serial)

            # 5pre. Auto-fill popup Proxy Authentication của Chrome nếu proxy
            #       có user:pass (chrome_utils.handle_proxy_auth xử lý sẵn).
            if proxy and proxy.count(":") >= 3:
                self.updateDeviceStatus(serial, "Fill Proxy Auth...")
                try:
                    from app.automation.chrome_utils import handle_proxy_auth
                    handle_proxy_auth(d, proxy, emulator_name=serial)
                except Exception as e:
                    print(f"[{serial}] handle_proxy_auth err: {e}")

            # 5a. Chrome welcome screen — BẮT BUỘC dismiss trước khi search.
            #     dismiss_chrome_setup() xử lý cả 2 flow:
            #       - Flow A (Chrome mới): "Đồng ý và tiếp tục" → No thanks sync
            #       - Flow B (Chrome có sign-in): "Sử dụng mà không cần tài khoản"
            #         → "Xem thêm" x2 → "Tôi hiểu"
            self.updateDeviceStatus(serial, "Dismiss Chrome welcome...")
            try:
                from app.automation.chrome_utils import dismiss_chrome_setup
                dismiss_chrome_setup(d)
            except Exception as e:
                print(f"[{serial}] dismiss_chrome_setup err: {e}")

            # Backup: nút "Sử dụng mà không cần tài khoản" / "Use without an account"
            # phòng trường hợp dismiss_chrome_setup miss
            for txt in ["Sử dụng mà không cần tài khoản", "Use without an account",
                        "Không, cảm ơn", "No thanks", "Skip"]:
                try:
                    el = d(textContains=txt)
                    if el.wait(timeout=1.0):
                        el.click()
                        time.sleep(0.8)
                except Exception:
                    pass

            time.sleep(2)

            # 5.5. Scroll xuống bottom của trang Google → click "Cập nhật vị trí"
            #      → đây là cách trigger popup geolocation chuẩn nhất
            #      Dùng `adb shell input swipe` thay cho d.swipe() vì shell user có
            #      INJECT_EVENTS permission, tránh SecurityException khi có overlay.
            self.updateDeviceStatus(serial, "Scroll -> Cap nhat vi tri...")
            UPDATE_LOC_TEXTS = ["Cập nhật vị trí", "Update location", "Cập nhật"]
            try:
                w, h = d.window_size()
                x_mid = w // 2
                y1 = int(h * 0.8)
                y2 = int(h * 0.2)

                def _shell_swipe():
                    try:
                        d.shell(f"input swipe {x_mid} {y1} {x_mid} {y2} 200")
                    except Exception:
                        try:
                            d.swipe(x_mid, y1, x_mid, y2, duration=0.2)
                        except Exception as _e:
                            print(f"[{serial}] swipe fallback err: {_e}")

                def _find_update_el():
                    for txt in UPDATE_LOC_TEXTS:
                        try:
                            el = d(textContains=txt)
                            if el.exists:
                                return el, txt
                        except Exception:
                            pass
                    return None, None

                # Scroll-until-found: tối đa 12 lần swipe, dừng ngay khi thấy text
                clicked_update = False
                for i in range(12):
                    el, txt = _find_update_el()
                    if el is not None:
                        try:
                            el.click()
                            clicked_update = True
                            print(f"[{serial}] Clicked '{txt}' → trigger geolocation popup (sau {i} swipe)")
                            time.sleep(2)
                            break
                        except Exception as e:
                            print(f"[{serial}] click '{txt}' err: {e}")
                    _shell_swipe()
                    time.sleep(0.4)

                # Sau loop: thử lần cuối bằng wait
                if not clicked_update:
                    for txt in UPDATE_LOC_TEXTS:
                        try:
                            el = d(textContains=txt)
                            if el.wait(timeout=2):
                                el.click()
                                clicked_update = True
                                print(f"[{serial}] Clicked '{txt}' (final attempt)")
                                time.sleep(2)
                                break
                        except Exception:
                            pass

                if not clicked_update:
                    print(f"[{serial}] ⚠ Không thấy 'Cập nhật vị trí' sau khi scroll — có thể trang chưa load xong")
            except Exception as e:
                print(f"[{serial}] Scroll/click Cập nhật vị trí err: {e}")

            # 6. Click popup geolocation — thử 3 lần vì Chrome có thể chậm
            granted = False
            for attempt in range(3):
                # Check dialog overlay-block (báo có overlay khác)
                blocked = False
                for txt in ["không thể yêu cầu bạn cấp quyền", "cannot request permission",
                            "Đóng mọi cửa sổ chú giải"]:
                    try:
                        el = d(textContains=txt)
                        if el.exists:
                            blocked = True
                            break
                    except Exception:
                        pass
                if blocked:
                    self.updateDeviceStatus(serial, "❌ Còn app khác overlay - check log")
                    print(f"[{serial}] Setup Loc: bị block bởi overlay app khác. "
                          f"Chạy: adb shell cmd appops query-op SYSTEM_ALERT_WINDOW allow")
                    return

                # Click "Cho phép" (sẽ click cả Chrome popup lẫn Android system popup)
                if dismiss_location_popup(d, emulator_name=serial):
                    granted = True
                    break

                for txt in ["Cho phép lần này", "Cho phép mỗi khi truy cập trang web",
                            "Cho phép khi dùng ứng dụng", "Allow this time", "Allow",
                            "While using the app"]:
                    try:
                        el = d(text=txt)
                        if el.wait(timeout=1.0):
                            el.click()
                            granted = True
                            time.sleep(0.8)
                    except Exception:
                        pass

                if granted:
                    break
                time.sleep(2)

            time.sleep(1.5)

            # 7. Dismiss "Bạn có muốn xem kết quả gần vị trí của mình hơn?" nếu hiện
            for txt in ["Có", "Yes", "OK"]:
                try:
                    el = d(text=txt)
                    if el.wait(timeout=1.0):
                        el.click()
                        time.sleep(0.5)
                        break
                except Exception:
                    pass

            time.sleep(1.5)

            if granted:
                self.updateDeviceStatus(serial, "✅ Chrome Location đã setup")
                print(f"[{serial}] ✅ Chrome geolocation pre-granted cho google.com")
            else:
                self.updateDeviceStatus(serial, "⚠ Setup không thấy popup - có thể đã grant từ trước")
                print(f"[{serial}] ⚠ Không thấy popup geolocation - có thể đã grant rồi")

            # 8. Force-stop Chrome để lưu Preferences chắc chắn
            time.sleep(1.0)
            ADB.run(serial, f"shell am force-stop {CHROME_PKG}")

        except Exception as e:
            self.updateDeviceStatus(serial, f"Setup err: {str(e)[:30]}")
            print(f"[{serial}] Setup Chrome Location err: {e}")

    def clearGoogleServicesSelected(self):
        """Clear cache and force stop Google Play Services & Vending on selected devices."""
        if not self.selected_devices:
            QMessageBox.warning(self, "Lỗi", "Chưa chọn thiết bị nào.")
            return
        for dev in self.selected_devices:
            serial = dev["serial"]
            self.updateDeviceStatus(serial, "Đang dọn hệ thống Play...")
            def do_clear(s=serial):
                RealPhone.clear_google_services(s)
                self.updateDeviceStatus(s, "Đã dọn dẹp Google ✓")
            t = threading.Thread(target=do_clear, daemon=True)
            t.start()

    def connectWifiDialog(self):
        """Custom styled dialog to connect WiFi ADB device."""
        dlg = StyledDialog("Ket noi WiFi ADB",
                           "Nhap IP:Port (VD: 192.168.1.5:5555):",
                           placeholder="192.168.1.100:5555",
                           parent=self)
        dlg.setStyleSheet(self.styleSheet())
        if dlg.exec_() == QDialog.Accepted:
            text = dlg.getValue().strip()
            if text:
                parts = text.split(":")
                ip = parts[0]
                port = int(parts[1]) if len(parts) > 1 else 5555
                result = RealPhone.connect_wifi(ip, port)
                msg = QMessageBox(self)
                msg.setWindowTitle("Ket qua ADB")
                msg.setText(result)
                msg.setStyleSheet(self.styleSheet())
                msg.exec_()
                self.refreshDevices()

    def openProxyDialog(self, serial):
        if serial not in self.device_config:
            self.device_config[serial] = {}
        cfg = self.device_config[serial]
        dlg = ProxyDialog(
            serial,
            proxy=cfg.get("proxy", ""),
            proxy_type=cfg.get("proxy_type", "http"),
            tm_key=cfg.get("tm_key", ""),
            tm_loc=cfg.get("tm_loc", "0"),
            tm_isp=cfg.get("tm_isp", "0"),
            parent=self
        )
        if dlg.exec_() == QDialog.Accepted:
            new_data = dlg.get_data()
            cfg.update(new_data)
            self.saveConfig()
            
            # Áp dụng proxy vào thiết bị ngay lập tức (system proxy qua ADB)
            proxy_val = new_data.get("proxy", "")
            proxy_type = new_data.get("proxy_type", "http")
            if proxy_val:
                self.updateDeviceStatus(serial, f"Setting Proxy [{proxy_type.upper()}]: {proxy_val}")
                def do_set_proxy(s=serial, p=proxy_val, pt=proxy_type):
                    try:
                        RealPhone.change_proxy(s, p, pt)
                        self.proxy_cell_update.emit(s, f"[SYS-{pt.upper()}] {p}")
                        self.updateDeviceStatus(s, f"Proxy OK [{pt.upper()}]")
                    except Exception as e:
                        print(f"[{s}] change_proxy err: {e}")
                        self.updateDeviceStatus(s, "Proxy lỗi - check log")
                t = threading.Thread(target=do_set_proxy, daemon=True)
                t.start()
            else:
                # Nếu để trống proxy thì xóa
                RealPhone.remove_proxy(serial)
                self.proxy_cell_update.emit(serial, "None")
            
            self.refreshDevices()
            QMessageBox.information(self, "Lưu thành công", f"Đã cập nhật Proxy cho {serial}")

    def bulkAddProxy(self):
        """Gán proxy hàng loạt: mỗi dòng proxy cho 1 thiết bị theo thứ tự."""
        if not self.devices:
            QMessageBox.warning(self, "Lỗi", "Không có thiết bị nào. Hãy quét phone trước.")
            return

        dlg = BulkProxyDialog(self.devices, parent=self)
        if dlg.exec_() == QDialog.Accepted:
            proxy_lines = dlg.getProxyLines()
            proxy_type = dlg.getProxyType()
            if not proxy_lines:
                QMessageBox.warning(self, "Lỗi", "Danh sách proxy trống.")
                return

            self._pushGpsCoordsToHelper()
            count = min(len(proxy_lines), len(self.devices))
            for i in range(count):
                serial = self.devices[i]["serial"]
                proxy_val = proxy_lines[i]
                if serial not in self.device_config:
                    self.device_config[serial] = {}
                self.device_config[serial]["proxy"] = proxy_val
                self.device_config[serial]["proxy_type"] = proxy_type

                # Áp dụng proxy: system proxy qua ADB + sync GPS theo global mode (Setting tab)
                gps_mode = self._currentGpsMode()
                def do_set_proxy(s=serial, p=proxy_val, pt=proxy_type, m=gps_mode):
                    from app.automation.gps_helper import setup_fake_gps_smart

                    # 1. Set proxy (system)
                    try:
                        RealPhone.change_proxy(s, p, pt)
                        self.proxy_cell_update.emit(s, f"[SYS-{pt.upper()}] {p}")
                        self.updateDeviceStatus(s, f"Proxy OK")
                    except Exception as e:
                        print(f"[{s}] change_proxy err: {e}")
                        self.updateDeviceStatus(s, "Proxy lỗi")
                        return

                    # 2. Sync fake GPS theo gps_mode (ip / random_file)
                    label = "Random từ file..." if m == "random_file" else "Sync GPS theo IP..."
                    self.updateDeviceStatus(s, label)
                    gps_ok, loc = setup_fake_gps_smart(s, p, gps_mode=m)
                    if gps_ok and loc:
                        src = "🎲" if m == "random_file" else "✓"
                        self.updateDeviceStatus(
                            s, f"{src} Proxy+GPS ({loc.get('city','?')}, {loc.get('country','?')})"
                        )
                    elif loc:
                        self.updateDeviceStatus(s, f"Proxy ✓, GPS lỗi (cài Lexa?)")
                    else:
                        self.updateDeviceStatus(s, "Proxy ✓, GPS skip (lookup fail)")

                t = threading.Thread(target=do_set_proxy, daemon=True)
                t.start()

            self.saveConfig()
            self.refreshDevices()
            msg = f"Đã gán proxy cho {count} thiết bị."
            if len(proxy_lines) > len(self.devices):
                msg += f"\n⚠ Dư {len(proxy_lines) - len(self.devices)} proxy (không đủ thiết bị)."
            elif len(proxy_lines) < len(self.devices):
                msg += f"\n⚠ Còn {len(self.devices) - len(proxy_lines)} thiết bị chưa có proxy."
            QMessageBox.information(self, "Thành công", msg)

    def applyDataToDevices(self):
        lines = self.dataInputArea.toPlainText().strip().split("\n")
        if not lines or lines == [""]:
            QMessageBox.warning(self, "Lỗi", "Danh sách dữ liệu trống.")
            return
        if not self.selected_devices:
            QMessageBox.warning(self, "Lỗi", "Chưa chọn thiết bị nào.")
            return
        for i, dev in enumerate(self.selected_devices):
            row = next((r for r in range(self.tableWidget.rowCount())
                        if self.tableWidget.item(r, 1) and
                        self.tableWidget.item(r, 1).text() == dev["serial"]), None)
            if row is not None:
                pair = lines[i % len(lines)].strip()
                item = QTableWidgetItem(pair)
                item.setTextAlignment(Qt.AlignCenter)
                self.tableWidget.setItem(row, 4, item) # Dữ liệu is Col 4
                
        # Tự động save sau khi áp dụng để update config.json
        self.saveConfig()
        QMessageBox.information(self, "Thành công", "Đã áp dụng dữ liệu Data.")

    def applyGmailToDevices(self):
        lines = self.gmailInputArea.toPlainText().strip().split("\n")
        if not lines or lines == [""]:
            QMessageBox.warning(self, "Lỗi", "Danh sách Gmail trống.")
            return
        if not self.selected_devices:
            QMessageBox.warning(self, "Lỗi", "Chưa chọn thiết bị nào ở Tab Thiết bị.")
            return
        for i, dev in enumerate(self.selected_devices):
            row = next((r for r in range(self.tableWidget.rowCount())
                        if self.tableWidget.item(r, 1) and
                        self.tableWidget.item(r, 1).text() == dev["serial"]), None)
            if row is not None:
                pair = lines[i % len(lines)].strip()
                item = QTableWidgetItem(pair)
                item.setTextAlignment(Qt.AlignCenter)
                self.tableWidget.setItem(row, 5, item) # Gmail is Col 5

        # Tự động save sau khi áp dụng để update config.json
        self.saveConfig()
        QMessageBox.information(self, "Thành công", "Đã phân bổ Gmail cho các thiết bị.")

    # ─────────────────────────────────────────────────────────────────
    #  AUTOMATION
    # ─────────────────────────────────────────────────────────────────
    def startAutomation(self, mode="search"):
        if not self.selected_devices:
            QMessageBox.warning(self, "Lỗi", "Vui lòng chọn ít nhất một thiết bị.")
            return

        try:
            stay_time = int(self.stayTimeInput.text().strip())
            xpath_timeout = int(self.xpathTimeoutInput.text().strip())
            repeat_count = int(self.repeatCountInput.text().strip())
        except:
            stay_time, xpath_timeout, repeat_count = 60, 20, 1

        use_tmproxy = self.useTmProxyCb.isChecked()
        do_reset_3g = self.reset3gCb.isChecked()
        try:
            reset_wait = int(self.reset3gWaitInput.text().strip())
        except:
            reset_wait = 8
            
        do_clear_chrome = self.clearChromeCb.isChecked() if hasattr(self, 'clearChromeCb') else True

        for dev in self.selected_devices:
            serial = dev["serial"]

            row = next((r for r in range(self.tableWidget.rowCount())
                        if self.tableWidget.item(r, 1) and
                        self.tableWidget.item(r, 1).text() == serial), None)
            if row is None:
                continue

            cfg = self.device_config.get(serial, {})
            proxy = cfg.get("proxy", "")
            proxy_type = cfg.get("proxy_type", "http")
            tm_key = cfg.get("tm_key", "")
            try:
                tm_loc = int(cfg.get("tm_loc", 0))
                tm_isp = int(cfg.get("tm_isp", 0))
            except:
                tm_loc = tm_isp = 0

            data_list = []
            if mode == "search":
                item_data = self.tableWidget.item(row, 4) # Col 4
                table_data = item_data.text().strip() if item_data else ""
                if table_data:
                    data_list = [table_data]
                else:
                    global_data = self.dataInputArea.toPlainText().strip().split("\n")
                    data_list = [x.strip() for x in global_data if x.strip()]
            elif mode == "login_gmail":
                item_gmail = self.tableWidget.item(row, 5) # Col 5
                table_gmail = item_gmail.text().strip() if item_gmail else ""
                if table_gmail:
                    data_list = [table_gmail]

            if not data_list:
                self.updateDeviceStatus(serial, "Thiếu dữ liệu")
                continue

            # Skip if already running
            if serial in self.active_threads:
                entry = self.active_threads[serial]
                thread = entry[0] if isinstance(entry, tuple) else entry
                if thread.isRunning():
                    continue
                self.active_threads.pop(serial)

            thread = QThread()
            worker = Worker(
                serial=serial,
                mode=mode,
                proxy=proxy,
                stay_time=stay_time,
                xpath_timeout=xpath_timeout,
                use_tmproxy=use_tmproxy,
                tmproxy_key=tm_key,
                data_list=data_list,
                repeat_count=repeat_count,
                tm_location=tm_loc,
                tm_isp=tm_isp,
                reset_3g=do_reset_3g,
                reset_3g_wait=reset_wait,
                clear_chrome=do_clear_chrome,
                proxy_type=proxy_type
            )
            worker.moveToThread(thread)
            self.active_threads[serial] = (thread, worker)

            def make_finished_handler(s, t, w):
                def on_finished():
                    try:
                        t.quit()
                        t.wait(3000)
                    except Exception:
                        pass
                    self.active_threads.pop(s, None)
                    self.updateDeviceStatus(s, "Đã dừng")
                return on_finished

            thread.started.connect(worker.run)
            worker.finished.connect(make_finished_handler(serial, thread, worker))
            worker.status_update.connect(self.updateDeviceStatus)
            worker.proxy_update.connect(self._updateProxyCell)

            thread.start()
            print(f"[{serial}] Automation started.")

    def stopAutomation(self):
        if not self.selected_devices:
            QMessageBox.warning(self, "Lỗi", "Vui lòng chọn thiết bị cần dừng.")
            return
        count = 0
        for dev in self.selected_devices:
            serial = dev["serial"]
            if serial in self.active_threads:
                entry = self.active_threads[serial]
                if isinstance(entry, tuple):
                    thread, worker = entry
                    if thread.isRunning():
                        worker.stop()
                        self.updateDeviceStatus(serial, "Đang dừng...")
                        count += 1
                    else:
                        # Thread đã dừng nhưng chưa được cleanup
                        self.active_threads.pop(serial, None)
        if count == 0:
            QMessageBox.information(self, "Thông báo", "Không có tiến trình nào đang chạy.")


# ─────────────────────────────────────────────────────────────────────────────
#  BUTTON PANEL
# ─────────────────────────────────────────────────────────────────────────────
class ButtonPanel(QWidget):
    def __init__(self, main_app):
        super().__init__()
        self.main_app = main_app
        self.initUI()

    def initUI(self):
        main_layout = QVBoxLayout()
        main_layout.setSpacing(10)

        grid = QGridLayout()
        grid.setSpacing(8)

        # ── Row 0 ─────────────────────────────────────────────────
        self.wakeAllBtn = QPushButton("Wake All (Bật Sáng)")
        self.wakeAllBtn.setObjectName("warnBtn")
        self.killAppsBtn = QPushButton("Kill Apps (Về Home)")
        self.clearChromeBtn = QPushButton("Xóa Chrome")
        self.clearChromeBtn.setObjectName("warnBtn")
        self.installApkBtn = QPushButton("Cài APK")

        grid.addWidget(self.wakeAllBtn, 0, 0)
        grid.addWidget(self.killAppsBtn, 0, 1)
        grid.addWidget(self.clearChromeBtn, 0, 2)
        grid.addWidget(self.installApkBtn, 0, 3)

        # ── Row 1 ─────────────────────────────────────────────────
        self.setProxyBtn = QPushButton("Set Proxy (Postern)")
        self.setProxyBtn.setStyleSheet(
            "background-color: #fab387; color: #11111b; font-weight: bold; border-radius: 4px; padding: 8px;"
        )
        self.removeProxyBtn = QPushButton("Xóa Proxy HTTP")
        self.reset3gBtn = QPushButton("Reset 3G")
        self.reset3gBtn.setObjectName("warnBtn")
        self.rebootBtn = QPushButton("Reboot")
        self.rebootBtn.setObjectName("warnBtn")

        grid.addWidget(self.setProxyBtn, 1, 0)
        grid.addWidget(self.removeProxyBtn, 1, 1)
        grid.addWidget(self.reset3gBtn, 1, 2)
        grid.addWidget(self.rebootBtn, 1, 3)

        # ── Row 2 ─ Khoá / Mở xoay màn hình (native, không overlay) ─
        self.lockRotationBtn = QPushButton("🔒 Khoá xoay (Portrait)")
        self.lockRotationBtn.setStyleSheet(
            "background-color: #b4befe; color: #11111b; font-weight: bold; border-radius: 4px; padding: 8px;"
        )
        self.unlockRotationBtn = QPushButton("🔓 Mở xoay (Auto)")
        self.unlockRotationBtn.setStyleSheet(
            "background-color: #cba6f7; color: #11111b; font-weight: bold; border-radius: 4px; padding: 8px;"
        )
        grid.addWidget(self.lockRotationBtn, 2, 0, 1, 2)
        grid.addWidget(self.unlockRotationBtn, 2, 2, 1, 2)

        # ── Row 3 ─ Setup Chrome geolocation (chạy 1 lần / sau khi clear) ─
        self.setupChromeLocBtn = QPushButton("🌍 Setup Chrome Location (chạy 1 lần)")
        self.setupChromeLocBtn.setStyleSheet(
            "background-color: #f9e2af; color: #11111b; font-weight: bold; border-radius: 4px; padding: 8px;"
        )
        grid.addWidget(self.setupChromeLocBtn, 3, 0, 1, 4)

        # ── Row 4 ─────────────────────────────────────────────────
        self.resetNormalBtn = QPushButton("⟲ Reset device")
        self.resetNormalBtn.setStyleSheet(
            "background-color: #94e2d5; color: #11111b; font-weight: bold; font-size: 13px; border-radius: 4px; padding: 8px;"
        )
        grid.addWidget(self.resetNormalBtn, 4, 0, 1, 4)

        for col in range(4):
            grid.setColumnStretch(col, 1)

        main_layout.addLayout(grid)

        # ── Action Buttons ───────────────────────────────────────
        exec_layout = QHBoxLayout()
        exec_layout.addStretch()
        
        self.startBtn = QPushButton("Bắt đầu Click Ads")
        self.startBtn.setMinimumHeight(40)
        self.startBtn.setMinimumWidth(160)
        self.startBtn.setStyleSheet("background-color: #a6e3a1; color: #11111b; font-weight: bold; font-size: 14px; border-radius: 4px;")

        self.startGmailBtn = QPushButton("Bắt đầu Login Gmail")
        self.startGmailBtn.setMinimumHeight(40)
        self.startGmailBtn.setMinimumWidth(160)
        self.startGmailBtn.setStyleSheet("background-color: #89b4fa; color: #11111b; font-weight: bold; font-size: 14px; border-radius: 4px;")
        
        self.stopBtn = QPushButton("Dừng Tất cả")
        self.stopBtn.setMinimumHeight(40)
        self.stopBtn.setMinimumWidth(150)
        self.stopBtn.setStyleSheet("background-color: #f38ba8; color: #11111b; font-weight: bold; font-size: 14px; border-radius: 4px;")

        exec_layout.addWidget(self.startBtn)
        exec_layout.addWidget(self.startGmailBtn)
        exec_layout.addWidget(self.stopBtn)
        
        main_layout.addLayout(exec_layout)
        self.setLayout(main_layout)

        # ── Connect signals ────────────────────────────────────
        self.wakeAllBtn.clicked.connect(self.main_app.wakeUpAllSelected)
        self.installApkBtn.clicked.connect(self.main_app.installApkSelected)
        self.killAppsBtn.clicked.connect(self.main_app.killAppsSelected)
        self.clearChromeBtn.clicked.connect(self.main_app.clearChromeSelected)

        self.setProxyBtn.clicked.connect(self.main_app.setProxySelected)
        self.removeProxyBtn.clicked.connect(self.main_app.removeProxySelected)
        self.reset3gBtn.clicked.connect(self.main_app.reset3GSelected)
        self.rebootBtn.clicked.connect(self.main_app.rebootSelected)
        self.resetNormalBtn.clicked.connect(self.main_app.resetToNormalSelected)
        self.lockRotationBtn.clicked.connect(self.main_app.lockRotationSelected)
        self.unlockRotationBtn.clicked.connect(self.main_app.unlockRotationSelected)
        self.setupChromeLocBtn.clicked.connect(self.main_app.setupChromeLocationSelected)
        
        self.startBtn.clicked.connect(lambda: self.main_app.startAutomation(mode="search"))
        self.startGmailBtn.clicked.connect(lambda: self.main_app.startAutomation(mode="login_gmail"))
        self.stopBtn.clicked.connect(self.main_app.stopAutomation)


# ─────────────────────────────────────────────────────────────────────────────
#  STYLED DIALOG  –  dark-theme input dialog (replaces QInputDialog)
# ─────────────────────────────────────────────────────────────────────────────
class StyledDialog(QDialog):
    def __init__(self, title, label, placeholder="", parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(380)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)

        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(18, 18, 18, 14)

        lbl = QLabel(label)
        layout.addWidget(lbl)

        self.lineEdit = QLineEdit()
        self.lineEdit.setPlaceholderText(placeholder)
        self.lineEdit.setMinimumHeight(32)
        layout.addWidget(self.lineEdit)

        # Buttons
        btnBox = QHBoxLayout()
        btnBox.addStretch()
        self.okBtn = QPushButton("OK")
        self.okBtn.setFixedWidth(90)
        self.okBtn.setDefault(True)
        self.cancelBtn = QPushButton("Huy")
        self.cancelBtn.setFixedWidth(90)
        self.cancelBtn.setObjectName("dangerBtn")
        btnBox.addWidget(self.okBtn)
        btnBox.addWidget(self.cancelBtn)
        layout.addLayout(btnBox)

        self.okBtn.clicked.connect(self.accept)
        self.cancelBtn.clicked.connect(self.reject)

        self.setStyleSheet("""
            QDialog { background-color: #1e1e2e; }
            QLabel { color: #cdd6f4; font-size: 13px; }
            QLineEdit, QComboBox {
                background-color: #313244;
                color: #cdd6f4;
                border: 1px solid #45475a;
                border-radius: 4px;
                padding: 6px;
                font-size: 13px;
            }
            QLineEdit:focus, QComboBox:focus { border: 1px solid #89b4fa; }
            QComboBox::drop-down { border: none; }
            QComboBox QAbstractItemView { background-color: #1e1e2e; color: #cdd6f4; selection-background-color: #45475a; }
            QPushButton {
                background-color: #89b4fa;
                color: #1e1e2e;
                border-radius: 5px;
                padding: 8px 15px;
                font-weight: bold;
                font-size: 13px;
            }
            QPushButton:hover { background-color: #b4befe; }
            QPushButton:pressed { background-color: #74c7ec; }
            QPushButton#dangerBtn { background-color: #f38ba8; }
            QPushButton#dangerBtn:hover { background-color: #eba0ac; }
        """)

    def getValue(self):
        return self.lineEdit.text()

class ProxyDialog(QDialog):
    def __init__(self, serial, proxy="", proxy_type="http", tm_key="", tm_loc="0", tm_isp="0", parent=None):
        super().__init__(parent)
        self.serial = serial
        self.setWindowTitle(f"Cài đặt Proxy: {serial}")
        self.setMinimumWidth(450)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)

        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(18, 18, 18, 14)

        form = QFormLayout()

        # Proxy Type
        self.proxyTypeCombo = QComboBox()
        self.proxyTypeCombo.addItem("HTTP", "http")
        self.proxyTypeCombo.addItem("HTTPS", "https")
        self.proxyTypeCombo.addItem("SOCKS4", "socks4")
        self.proxyTypeCombo.addItem("SOCKS5", "socks5")
        # Set saved type
        type_index = self.proxyTypeCombo.findData(proxy_type)
        if type_index >= 0:
            self.proxyTypeCombo.setCurrentIndex(type_index)
        form.addRow(QLabel("Loại Proxy:"), self.proxyTypeCombo)

        # Static Proxy Input
        self.proxyInput = QLineEdit(proxy)
        self.proxyInput.setPlaceholderText("IP:Port (Ví dụ: 192.168.1.10:8080)")
        form.addRow(QLabel("Static Proxy:"), self.proxyInput)

        # Key Input
        self.keyInput = QLineEdit(tm_key)
        self.keyInput.setPlaceholderText("Nhập TMProxy API Key...")
        form.addRow(QLabel("API Key:"), self.keyInput)

        # Check Button
        self.btnCheck = QPushButton("Check API (Load Loc/ISP)")
        self.btnCheck.clicked.connect(self.load_api_data)
        form.addRow("", self.btnCheck)

        # Loc & ISP Comboboxes
        self.comboLoc = QComboBox()
        self.comboLoc.addItem(str(tm_loc), str(tm_loc))
        
        self.comboIsp = QComboBox()
        self.comboIsp.addItem(str(tm_isp), str(tm_isp))

        form.addRow(QLabel("Location:"), self.comboLoc)
        form.addRow(QLabel("ISP:"), self.comboIsp)
        
        layout.addLayout(form)

        # Dialog Buttons
        btnBox = QHBoxLayout()
        btnBox.addStretch()
        self.okBtn = QPushButton("Save")
        self.okBtn.setDefault(True)
        self.cancelBtn = QPushButton("Cancel")
        self.cancelBtn.setObjectName("dangerBtn")
        btnBox.addWidget(self.okBtn)
        btnBox.addWidget(self.cancelBtn)
        layout.addLayout(btnBox)

        self.okBtn.clicked.connect(self.accept)
        self.cancelBtn.clicked.connect(self.reject)

        self.setStyleSheet(parent.styleSheet() if parent else "")
        self.original_loc = tm_loc
        self.original_isp = tm_isp

    def load_api_data(self):
        from utils.api_helper import TMProxy
        self.btnCheck.setText("Loading...")
        self.btnCheck.setEnabled(False)

        # Create worker thread so UI doesn't freeze
        def fetch_data():
            try:
                locs = TMProxy.get_locations()
                isps = TMProxy.get_isps()
            except Exception:
                locs, isps = [], []
            return locs, isps

        import threading
        def worker():
            locs, isps = fetch_data()
            import time
            time.sleep(0.1) # Simulate
            self.update_combos(locs, isps)

        threading.Thread(target=worker, daemon=True).start()

    def update_combos(self, locs, isps):
        self.comboLoc.clear()
        self.comboLoc.addItem("0 - Random", "0")
        for loc in locs:
            self.comboLoc.addItem(loc['name'], str(loc['id_location']))
            if str(loc['id_location']) == str(self.original_loc):
                self.comboLoc.setCurrentIndex(self.comboLoc.count() - 1)

        self.comboIsp.clear()
        self.comboIsp.addItem("0 - Random", "0")
        for isp in isps:
            self.comboIsp.addItem(isp['name'], str(isp['id_isp']))
            if str(isp['id_isp']) == str(self.original_isp):
                self.comboIsp.setCurrentIndex(self.comboIsp.count() - 1)

        self.btnCheck.setText("Check API")
        self.btnCheck.setEnabled(True)

    def get_data(self):
        return {
            "proxy": self.proxyInput.text().strip(),
            "proxy_type": self.proxyTypeCombo.currentData() or "http",
            "tm_key": self.keyInput.text().strip(),
            "tm_loc": self.comboLoc.currentData() or "0",
            "tm_isp": self.comboIsp.currentData() or "0",
        }


class BulkProxyDialog(QDialog):
    """Dialog để gán proxy hàng loạt - mỗi dòng 1 proxy cho 1 thiết bị."""
    def __init__(self, devices, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Bulk Add Proxy")
        self.setMinimumWidth(550)
        self.setMinimumHeight(450)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)

        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(18, 18, 18, 14)

        # Hướng dẫn + danh sách thiết bị
        device_list = "\n".join(
            [f"  Dòng {i+1} → {d['serial']} ({d['model']})" for i, d in enumerate(devices)]
        )
        infoLabel = QLabel(
            f"Nhập proxy, mỗi dòng 1 proxy. Dòng thứ n sẽ gán cho thiết bị thứ n:\n"
            f"{device_list}"
        )
        infoLabel.setWordWrap(True)
        infoLabel.setStyleSheet("color: #cdd6f4; font-size: 12px;")
        layout.addWidget(infoLabel)

        # Proxy type selector
        typeLayout = QHBoxLayout()
        typeLabel = QLabel("Loại Proxy:")
        typeLabel.setStyleSheet("font-weight: bold;")
        self.proxyTypeCombo = QComboBox()
        self.proxyTypeCombo.addItem("HTTP", "http")
        self.proxyTypeCombo.addItem("HTTPS", "https")
        self.proxyTypeCombo.addItem("SOCKS4", "socks4")
        self.proxyTypeCombo.addItem("SOCKS5", "socks5")
        typeLayout.addWidget(typeLabel)
        typeLayout.addWidget(self.proxyTypeCombo)
        typeLayout.addStretch()
        layout.addLayout(typeLayout)

        # Format hint
        formatLabel = QLabel("Format: host:port hoặc host:port:user:pass")
        formatLabel.setStyleSheet("color: #a6adc8; font-size: 11px; font-style: italic;")
        layout.addWidget(formatLabel)

        # Text area
        self.proxyTextArea = QTextEdit()
        self.proxyTextArea.setPlaceholderText(
            "0938202044.duckdns.org:8026:nghia:nghia123\n"
            "0938202044.duckdns.org:8027:nghia:nghia123\n"
            "0938202044.duckdns.org:8028:nghia:nghia123"
        )
        layout.addWidget(self.proxyTextArea)

        # Buttons
        btnBox = QHBoxLayout()
        btnBox.addStretch()
        self.okBtn = QPushButton("Gán Proxy")
        self.okBtn.setDefault(True)
        self.okBtn.setStyleSheet("background-color: #a6e3a1; color: #11111b; font-weight: bold; border-radius: 4px; padding: 8px 16px;")
        self.cancelBtn = QPushButton("Hủy")
        self.cancelBtn.setObjectName("dangerBtn")
        btnBox.addWidget(self.okBtn)
        btnBox.addWidget(self.cancelBtn)
        layout.addLayout(btnBox)

        self.okBtn.clicked.connect(self.accept)
        self.cancelBtn.clicked.connect(self.reject)

        self.setStyleSheet(parent.styleSheet() if parent else "")

    def getProxyType(self):
        return self.proxyTypeCombo.currentData()

    def getProxyLines(self):
        """Trả về danh sách proxy đã lọc dòng trống."""
        text = self.proxyTextArea.toPlainText().strip()
        if not text:
            return []
        return [line.strip() for line in text.split("\n") if line.strip()]
