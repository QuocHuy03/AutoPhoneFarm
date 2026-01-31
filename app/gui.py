import os
import json
from PyQt5.QtWidgets import (
    QMainWindow, QCheckBox, QVBoxLayout, QWidget, QPushButton,
    QTableWidget, QTableWidgetItem, QHBoxLayout, QFileDialog,
    QMessageBox, QHeaderView, QLineEdit, QLabel, QTabWidget, QTextEdit,
    QGroupBox, QFormLayout, QFrame
)
from PyQt5.QtCore import Qt, QThread, QSize
from PyQt5.QtGui import QFont, QColor, QPalette
from utils.cb_helper import LDPlayer
from app.worker import Worker

class MainApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.config_file = "config.json"
        self.loadConfig()
        self.selected_devices = []  # Store selected LDPlayer devices
        self.applyStyles()
        self.initUI()

    def applyStyles(self):
        self.setStyleSheet("""
            QMainWindow {
                background-color: #1e1e2e;
            }
            QTabWidget::pane {
                border: 1px solid #313244;
                background: #1e1e2e;
                border-radius: 5px;
            }
            QTabBar::tab {
                background: #313244;
                color: #cdd6f4;
                padding: 10px 20px;
                border-top-left-radius: 5px;
                border-top-right-radius: 5px;
                margin-right: 2px;
            }
            QTabBar::tab:selected {
                background: #45475a;
                color: #89b4fa;
                border-bottom: 2px solid #89b4fa;
            }
            QGroupBox {
                border: 2px solid #313244;
                border-radius: 8px;
                margin-top: 20px;
                font-weight: bold;
                color: #89b4fa;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px 0 5px;
            }
            QLabel {
                color: #cdd6f4;
                font-size: 13px;
            }
            QLineEdit {
                background-color: #313244;
                color: #cdd6f4;
                border: 1px solid #45475a;
                border-radius: 4px;
                padding: 5px;
            }
            QLineEdit:focus {
                border: 1px solid #89b4fa;
            }
            QTextEdit {
                background-color: #313244;
                color: #cdd6f4;
                border: 1px solid #45475a;
                border-radius: 4px;
            }
            QPushButton {
                background-color: #89b4fa;
                color: #1e1e2e;
                border-radius: 5px;
                padding: 8px 15px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #b4befe;
            }
            QPushButton:pressed {
                background-color: #74c7ec;
            }
            QPushButton#dangerBtn {
                background-color: #f38ba8;
            }
            QPushButton#dangerBtn:hover {
                background-color: #eba0ac;
            }
            QTableWidget {
                background-color: #181825;
                color: #cdd6f4;
                gridline-color: #313244;
                border: 1px solid #313244;
                border-radius: 5px;
                selection-background-color: #45475a;
                selection-color: #89b4fa;
                outline: none;
            }
            QTableWidget QWidget {
                background-color: transparent;
            }
            QTableWidget::item {
                padding: 5px;
            }
            QAbstractItemView {
                background-color: #181825;
                alternate-background-color: #1e1e2e;
            }
            QHeaderView {
                background-color: #181825;
            }
            QHeaderView::section {
                background-color: #313244;
                color: #89b4fa;
                padding: 5px;
                border: 1px solid #1e1e2e;
                font-weight: bold;
            }
            QTableCornerButton::section {
                background-color: #313244;
                border: 1px solid #1e1e2e;
            }
            QHeaderView::section:vertical {
                border-top: 0px;
            }
            QHeaderView::section:horizontal {
                border-left: 0px;
            }
            QCheckBox {
                color: #cdd6f4;
            }
            QCheckBox::indicator {
                width: 18px;
                height: 18px;
            }
            QMessageBox {
                background-color: #1e1e2e;
            }
            QMessageBox QLabel {
                color: #cdd6f4;
            }
            QMessageBox QPushButton {
                background-color: #89b4fa;
                color: #1e1e2e;
                border-radius: 4px;
                padding: 5px 15px;
            }
        """)

    def loadConfig(self):
        default_path = r"E:\LDPlayer\LDPlayer9"
        self.pathLD = default_path
        self.stay_time = "60"
        self.data_list = ""
        self.res_width = "540"
        self.res_height = "960"
        self.res_dpi = "240"
        
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, "r", encoding="utf-8") as f:
                    config = json.load(f)
                    self.pathLD = config.get("ldplayer_path", default_path)
                    self.stay_time = config.get("stay_time", "60")
                    self.data_list = config.get("data_list", "")
                    self.res_width = config.get("res_width", "240")
                    self.res_height = config.get("res_height", "426")
                    self.res_dpi = config.get("res_dpi", "120")
                    self.xpath_timeout = config.get("xpath_timeout", "20")
                    self.xpath_timeout = config.get("xpath_timeout", "20")
                    self.lock_window = config.get("lock_window", False)
                    self.auto_close_emulator = config.get("auto_close_emulator", False)
                    self.use_tmproxy = config.get("use_tmproxy", False)
                    self.repeat_count = config.get("repeat_count", "1")
                    self.device_config = config.get("device_config", {})
            except:
                pass
        else:
            self.saveConfig()

    def saveConfig(self):
        config = {
            "ldplayer_path": self.pathLD,
            "stay_time": getattr(self, 'stayTimeInput', QLineEdit("60")).text() if hasattr(self, 'stayTimeInput') else self.stay_time,
            "data_list": self.dataInputArea.toPlainText() if hasattr(self, 'dataInputArea') else self.data_list,
            "res_width": self.widthInput.text() if hasattr(self, 'widthInput') else self.res_width,
            "res_height": self.heightInput.text() if hasattr(self, 'heightInput') else self.res_height,
            "res_dpi": self.dpiInput.text() if hasattr(self, 'dpiInput') else self.res_dpi,
            "xpath_timeout": self.xpathTimeoutInput.text() if hasattr(self, 'xpathTimeoutInput') else self.xpath_timeout,
            "xpath_timeout": self.xpathTimeoutInput.text() if hasattr(self, 'xpathTimeoutInput') else self.xpath_timeout,
            "res_dpi": self.dpiInput.text() if hasattr(self, 'dpiInput') else self.res_dpi,
            "xpath_timeout": self.xpathTimeoutInput.text() if hasattr(self, 'xpathTimeoutInput') else self.xpath_timeout,
            "lock_window": self.lockWindowCb.isChecked() if hasattr(self, 'lockWindowCb') else self.lock_window,
            "auto_close_emulator": self.autoCloseCb.isChecked() if hasattr(self, 'autoCloseCb') else self.auto_close_emulator,
            "use_tmproxy": self.useTmProxyCb.isChecked() if hasattr(self, 'useTmProxyCb') else self.use_tmproxy,
            "repeat_count": self.repeatCountInput.text() if hasattr(self, 'repeatCountInput') else self.repeat_count,
            "device_config": self.getDeviceConfigs()
        }
        with open(self.config_file, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=4, ensure_ascii=False)

    def getDeviceConfigs(self):
        configs = {}
        # Iterate all rows
        for row in range(self.tableWidget.rowCount()):
            name = self.tableWidget.item(row, 1).text()
            proxy = self.tableWidget.item(row, 4).text()
            tm_key = self.tableWidget.item(row, 5).text()
            tm_loc = self.tableWidget.item(row, 6).text()
            tm_isp = self.tableWidget.item(row, 7).text()
            configs[name] = {
                "proxy": proxy,
                "tm_key": tm_key,
                "tm_loc": tm_loc,
                "tm_isp": tm_isp
            }
        # Merge with existing if needed, or just overwrite?
        # Overwrite acts as save current state.
        return configs

    def check_ld_path(self):
        if not os.path.isdir(self.pathLD):
            QMessageBox.warning(None, "Không tìm thấy LDPlayer", 
                                f"Không tìm thấy LDPlayer tại {self.pathLD}.\nVui lòng chọn thư mục cài đặt LDPlayer.")
            folder = QFileDialog.getExistingDirectory(None, "Select LDPlayer Directory")
            if folder:
                self.pathLD = folder
                self.saveConfig()
                if hasattr(self, 'pathInput'):
                    self.pathInput.setText(self.pathLD)
            return False
        return True

    def initUI(self):
        self.setWindowTitle("Auto Phone - @huyit32")
        self.setGeometry(100, 100, 1100, 700)

        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)

        # Tab 1: Devices
        self.devicesTab = QWidget()
        self.tabs.addTab(self.devicesTab, "Thiết bị")
        self.initDevicesTab()

        # Tab 2: Click Ads
        self.clickAdsTab = QWidget()
        self.tabs.addTab(self.clickAdsTab, "Click Ads")
        self.initClickAdsTab()
        
        # Tab 3: Setting
        self.settingTab = QWidget()
        self.tabs.addTab(self.settingTab, "Cài đặt")
        self.initSettingTab()

    def initDevicesTab(self):
        layout = QVBoxLayout()
        self.devicesTab.setLayout(layout)

        self.ldplayer = LDPlayer(self.pathLD)
        self.devices = self.ldplayer.GetDevices2()

        # Top bar with Select All
        topLayout = QHBoxLayout()
        self.selectAllCb = QCheckBox("Chọn tất cả")
        self.selectAllCb.stateChanged.connect(self.toggleSelectAll)
        topLayout.addStretch()
        topLayout.addWidget(self.selectAllCb)
        layout.addLayout(topLayout)

        self.tableWidget = QTableWidget()
        self.tableWidget.setColumnCount(10)
        self.tableWidget.setHorizontalHeaderLabels(
            ["Chọn", "Tên", "Index", "ID", "Proxy (IP:Port)", "TMProxy Key", "TM Loc ID", "TM ISP ID", "Dữ liệu (Key|Domain)", "Trạng thái"]
        )
        self.tableWidget.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        layout.addWidget(self.tableWidget)

        self.button_panel = ButtonPanel(self)
        layout.addWidget(self.button_panel)
        
        self.populateTable()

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

        buttonLayout = QHBoxLayout()
        applyBtn = QPushButton("Áp dụng dữ liệu cho hàng đã chọn")
        applyBtn.clicked.connect(self.applyDataToDevices)
        buttonLayout.addWidget(applyBtn)

        saveBtn = QPushButton("Lưu tất cả cấu hình")
        saveBtn.clicked.connect(self.saveConfig)
        buttonLayout.addWidget(saveBtn)
        
        layout.addLayout(buttonLayout)
        layout.addStretch()

    def initSettingTab(self):
        layout = QVBoxLayout()
        self.settingTab.setLayout(layout)

        # LDPlayer Path Group
        pathGroup = QGroupBox("Cài đặt LDPlayer")
        pathLayout = QHBoxLayout()
        pathGroup.setLayout(pathLayout)
        pathLayout.addWidget(QLabel("Đường dẫn:"))
        self.pathInput = QLineEdit(self.pathLD)
        pathLayout.addWidget(self.pathInput)
        self.savePathBtn = QPushButton("Cập nhật đường dẫn")
        self.savePathBtn.clicked.connect(self.updatePath)
        pathLayout.addWidget(self.savePathBtn)
        layout.addWidget(pathGroup)

        # Automation Options Group
        optionsGroup = QGroupBox("Thông số cấu hình")
        optionsLayout = QFormLayout()
        optionsGroup.setLayout(optionsLayout)
        
        self.stayTimeInput = QLineEdit(str(self.stay_time))
        self.stayTimeInput.setFixedWidth(80)
        optionsLayout.addRow(QLabel("Thời gian chờ (giây):"), self.stayTimeInput)

        self.xpathTimeoutInput = QLineEdit(str(self.xpath_timeout))
        self.xpathTimeoutInput.setFixedWidth(80)
        optionsLayout.addRow(QLabel("Thời gian chờ XPath (giây):"), self.xpathTimeoutInput)

        self.repeatCountInput = QLineEdit(str(self.repeat_count))
        self.repeatCountInput.setFixedWidth(80)
        optionsLayout.addRow(QLabel("Số lần lặp lại tìm kiếm:"), self.repeatCountInput)
        
        self.lockWindowCb = QCheckBox("Khóa vị trí cửa sổ")
        self.lockWindowCb.setChecked(bool(self.lock_window))
        self.autoCloseCb = QCheckBox("Tự động đóng giả lập khi hoàn thành")
        self.autoCloseCb.setChecked(bool(self.auto_close_emulator))
        
        checkLayout = QVBoxLayout()
        checkLayout.addWidget(self.lockWindowCb)
        checkLayout.addWidget(self.autoCloseCb)
        optionsLayout.addRow(QLabel("Tùy chọn:"), checkLayout)

        # TMProxy Group
        tmProxyGroup = QGroupBox("Cấu hình TMProxy")
        tmProxyLayout = QFormLayout()
        tmProxyGroup.setLayout(tmProxyLayout)
        
        self.useTmProxyCb = QCheckBox("Sử dụng TMProxy (Tự động xoay IP)")
        self.useTmProxyCb.setChecked(bool(self.use_tmproxy))
        tmProxyLayout.addRow(QLabel("Kích hoạt:"), self.useTmProxyCb)
        tmProxyLayout.addRow(QLabel("Lưu ý:"), QLabel("Nhập API Key vào cột 'TMProxy Key' trong bảng thiết bị."))
        
        layout.addWidget(tmProxyGroup)
        
        layout.addWidget(optionsGroup)

        # Resolution Group
        resGroup = QGroupBox("Độ phân giải giả lập")
        resLayout = QHBoxLayout()
        resGroup.setLayout(resLayout)
        
        resLayout.addWidget(QLabel("Kích thước:"))
        self.widthInput = QLineEdit(self.res_width)
        self.widthInput.setPlaceholderText("Rộng")
        self.widthInput.setFixedWidth(60)
        resLayout.addWidget(self.widthInput)
        resLayout.addWidget(QLabel("x"))
        self.heightInput = QLineEdit(self.res_height)
        self.heightInput.setPlaceholderText("Cao")
        self.heightInput.setFixedWidth(60)
        resLayout.addWidget(self.heightInput)
        resLayout.addWidget(QLabel("DPI:"))
        self.dpiInput = QLineEdit(self.res_dpi)
        self.dpiInput.setPlaceholderText("DPI")
        self.dpiInput.setFixedWidth(50)
        resLayout.addWidget(self.dpiInput)
        
        resLayout.addStretch()
        resApplyBtn = QPushButton("Áp dụng cho dòng chọn")
        resApplyBtn.clicked.connect(self.modifyResolution)
        resLayout.addWidget(resApplyBtn)
        
        layout.addWidget(resGroup)
        layout.addStretch()

    def modifyResolution(self):
        if not self.selected_devices:
            QMessageBox.warning(self, "Lỗi", "Chưa chọn thiết bị nào.")
            return

        w = self.widthInput.text().strip()
        h = self.heightInput.text().strip()
        dpi = self.dpiInput.text().strip()
        
        if not w or not h or not dpi:
            QMessageBox.warning(self, "Lỗi", "Thông số độ phân giải không hợp lệ.")
            return

        for device in self.selected_devices:
            ld = LDPlayer(self.pathLD)
            ld.Info('name', device["name"])
            lock_param = "--lockwindow 1" if self.lockWindowCb.isChecked() else "--lockwindow 0"
            ld.Modify(f"--resolution {w},{h},{dpi} {lock_param}")
        
        QMessageBox.information(self, "Thành công", "Đã áp dụng độ phân giải/khóa cửa sổ.\nVui lòng khởi động lại giả lập để thay đổi có hiệu lực.")

    def applyDataToDevices(self):
        data_lines = self.dataInputArea.toPlainText().strip().split("\n")
        if not data_lines or data_lines == [""]:
            QMessageBox.warning(self, "Lỗi", "Danh sách dữ liệu trống.")
            return

        if not self.selected_devices:
            QMessageBox.warning(self, "Lỗi", "Chưa chọn thiết bị nào.")
            return

        for i, device in enumerate(self.selected_devices):
            # Find the row in tableWidget
            row = next((r for r in range(self.tableWidget.rowCount()) 
                       if self.tableWidget.item(r, 1).text() == device["name"]), None)
            
            if row is not None:
                # Get data from list, rotate if list is shorter than selected devices
                data_pair = data_lines[i % len(data_lines)].strip()
                self.tableWidget.setItem(row, 8, QTableWidgetItem(data_pair))

        QMessageBox.information(self, "Thành công", "Đã áp dụng dữ liệu cho các thiết bị được chọn.")

    def refreshDevices(self):
        self.ldplayer = LDPlayer(self.pathLD)
        self.devices = self.ldplayer.GetDevices2()
        self.populateTable()
        self.selectAllCb.setChecked(False)
        self.selected_devices = []
        QMessageBox.information(self, "Thành công", "Đã cập nhật danh sách thiết bị.")

    def arrangeDevices(self):
        ld = LDPlayer(self.pathLD)
        ld.SortWnd()
        QMessageBox.information(self, "Thành công", "Đã sắp xếp cửa sổ.")

    def updatePath(self):
        new_path = self.pathInput.text().strip()
        if os.path.isdir(new_path):
            self.pathLD = new_path
            self.saveConfig()
            QMessageBox.information(self, "Thành công", "Đã cập nhật và lưu đường dẫn LDPlayer.")
            self.ldplayer = LDPlayer(self.pathLD)
            self.devices = self.ldplayer.GetDevices2()
            self.populateTable()
        else:
            QMessageBox.warning(self, "Lỗi", "Đường dẫn thư mục không hợp lệ.")

    def openLDPlayer(self, emulator_name):
        ld_player = LDPlayer(self.pathLD)
        ld_player.Info('name', emulator_name)
        ld_player.Start()
        self.updateDeviceStatus(emulator_name, "Running")

    def closeLDPlayer(self, emulator_name):
        ld_player = LDPlayer(self.pathLD)
        ld_player.Info('name', emulator_name)
        ld_player.Close()
        self.updateDeviceStatus(emulator_name, "Closed")

    def stopAutomation(self):
        if not self.selected_devices:
            QMessageBox.warning(self, "Lỗi", "Vui lòng chọn thiết bị cần dừng.")
            return

        count = 0
        for device in self.selected_devices:
            name = device["name"]
            if hasattr(self, 'active_threads') and name in self.active_threads:
                data = self.active_threads[name]
                if isinstance(data, tuple):
                    thread, worker = data
                    worker.stop() # Soft stop: don't block
                    self.updateDeviceStatus(name, "Đang dừng...")
                    count += 1
                else:
                    # Old format fallback
                    data.terminate()
                    self.active_threads.pop(name, None)
                    self.updateDeviceStatus(name, "Đã dừng")
                    count += 1
        
        if count > 0:
            print(f"Issued stop command to {count} devices.")
        else:
            QMessageBox.information(self, "Thông báo", "Không có tiến trình nào đang chạy trên các máy đã chọn.")


    def startAutomation(self):
        if not self.selected_devices:
            QMessageBox.warning(self, "Lỗi", "Vui lòng chọn ít nhất một thiết bị.")
            return

        # Use a set to avoid processing the same emulator name multiple times in one batch
        processed_names = set()
        for device in self.selected_devices:
            emulator_name = device["name"]
            if emulator_name in processed_names:
                continue
            processed_names.add(emulator_name)
            
            # Find the row to get Proxy and Data
            row = next((r for r in range(self.tableWidget.rowCount()) 
                       if self.tableWidget.item(r, 1).text() == emulator_name), None)
            
            if row is None: continue


            # Nếu dùng TMProxy thì bỏ qua proxy cột
            # Nếu k dùng TMProxy thì dùng proxy cột (nếu có)
            proxy = self.tableWidget.item(row, 4).text().strip()
            tmproxy_key_row = self.tableWidget.item(row, 5).text().strip()
            
            try:
                tm_loc = int(self.tableWidget.item(row, 6).text().strip() or "0")
                tm_isp = int(self.tableWidget.item(row, 7).text().strip() or "0")
            except:
                tm_loc = 0
                tm_isp = 0

            try:
                stay_time = int(self.stayTimeInput.text().strip())
                xpath_timeout = int(self.xpathTimeoutInput.text().strip())
                repeat_count = int(self.repeatCountInput.text().strip())
            except:
                stay_time = 60
                xpath_timeout = 20
                repeat_count = 1
            
            auto_close = self.autoCloseCb.isChecked()
            
            # TMProxy Info
            use_tmproxy = self.useTmProxyCb.isChecked()
            # tmproxy_key variable now comes from row
            
            # --- DATA SELECTION ---
            # 1. Check table data for this device
            item_data = self.tableWidget.item(row, 8)
            table_data = item_data.text().strip() if item_data else ""
            
            if table_data:
                data_list = [table_data]
            else:
                # 2. Fallback to Global Data List
                data_list_global = self.dataInputArea.toPlainText().strip().split("\n")
                data_list = [x.strip() for x in data_list_global if x.strip()]

            if not data_list:
                self.updateDeviceStatus(emulator_name, "Thiếu dữ liệu")
                continue

            # Check if this emulator is already running
            if not hasattr(self, 'active_threads'):
                self.active_threads = {}
            
            if emulator_name in self.active_threads:
                data = self.active_threads[emulator_name]
                thread = data[0] if isinstance(data, tuple) else data
                if thread.isRunning():
                    continue
                else:
                    self.active_threads.pop(emulator_name, None)

            print(f"Starting automation for {emulator_name} (Data: {len(data_list)} items)")
            
            thread = QThread()
            # Pass everything to the worker
            worker = Worker(emulator_name, self.pathLD, proxy, stay_time, xpath_timeout, auto_close, use_tmproxy, tmproxy_key_row, data_list, repeat_count, tm_loc, tm_isp)
            worker.moveToThread(thread)

            # CRITICAL: Store both thread and worker to prevent Garbage Collection
            self.active_threads[emulator_name] = (thread, worker)

            thread.started.connect(worker.run)
            worker.finished.connect(thread.quit)
            worker.finished.connect(worker.deleteLater)
            thread.finished.connect(thread.deleteLater)
            # Remove from dict when finished
            thread.finished.connect(lambda name=emulator_name: self.active_threads.pop(name, None))
            
            worker.status_update.connect(self.updateDeviceStatus)
            
            thread.start()

    def populateTable(self):
        self.tableWidget.setRowCount(len(self.devices))
        for index, device in enumerate(self.devices):
            # Centered checkbox
            container = QWidget()
            c_layout = QHBoxLayout(container)
            checkbox = QCheckBox()
            c_layout.addWidget(checkbox)
            c_layout.setAlignment(Qt.AlignCenter)
            c_layout.setContentsMargins(0, 0, 0, 0)
            checkbox.stateChanged.connect(self.deviceSelected)

            self.tableWidget.setCellWidget(index, 0, container)
            
            for i, key in enumerate(["name", "index", "id"], 1):
                item = QTableWidgetItem(device[key])
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                item.setTextAlignment(Qt.AlignCenter)
                self.tableWidget.setItem(index, i, item)
            
            # Proxy Column
            proxy_val = self.device_config.get(device["name"], {}).get("proxy", "")
            proxy_item = QTableWidgetItem(proxy_val)
            self.tableWidget.setItem(index, 4, proxy_item)

            # TMProxy Key Column
            tm_key_val = self.device_config.get(device["name"], {}).get("tm_key", "")
            tm_key_item = QTableWidgetItem(tm_key_val)
            self.tableWidget.setItem(index, 5, tm_key_item)

            # TM Loc ID
            tm_loc_val = self.device_config.get(device["name"], {}).get("tm_loc", "0")
            tm_loc_item = QTableWidgetItem(tm_loc_val)
            tm_loc_item.setTextAlignment(Qt.AlignCenter)
            self.tableWidget.setItem(index, 6, tm_loc_item)

            # TM ISP ID
            tm_isp_val = self.device_config.get(device["name"], {}).get("tm_isp", "0")
            tm_isp_item = QTableWidgetItem(tm_isp_val)
            tm_isp_item.setTextAlignment(Qt.AlignCenter)
            self.tableWidget.setItem(index, 7, tm_isp_item)

            # Data Column
            data_item = QTableWidgetItem("")
            self.tableWidget.setItem(index, 8, data_item)

            # Status Column
            status_item = QTableWidgetItem("Chưa khởi động")
            status_item.setFlags(status_item.flags() & ~Qt.ItemIsEditable)
            status_item.setTextAlignment(Qt.AlignCenter)
            self.tableWidget.setItem(index, 9, status_item)

    def deviceSelected(self, state):
        checkbox = self.sender()
        # Find the row by checking which cell widget contains this checkbox
        for row in range(self.tableWidget.rowCount()):
            widget = self.tableWidget.cellWidget(row, 0)
            if widget and widget.findChild(QCheckBox) == checkbox:
                index = row
                break
        else:
            return

        device = self.devices[index]
        if state == Qt.Checked:
            # Check by name to prevent duplicates if devices was refreshed
            if not any(d["name"] == device["name"] for d in self.selected_devices):
                self.selected_devices.append(device)
        else:
            self.selected_devices = [d for d in self.selected_devices if d["name"] != device["name"]]

    def toggleSelectAll(self, state):
        for row in range(self.tableWidget.rowCount()):
            widget = self.tableWidget.cellWidget(row, 0)
            if widget:
                cb = widget.findChild(QCheckBox)
                if cb:
                    cb.setChecked(state == Qt.Checked)

    def updateDeviceStatus(self, emulator_name, status):
        index = next((i for i, device in enumerate(self.devices) if device["name"] == emulator_name), None)
        if index is not None:
            status_item = self.tableWidget.item(index, 9) # Status column is now 9
            if status_item:
                status_item.setTextAlignment(Qt.AlignCenter)
                status_item.setText(status)

class ButtonPanel(QWidget):
    def __init__(self, main_app):
        super().__init__()
        self.main_app = main_app
        self.initUI()

    def initUI(self):
        layout = QHBoxLayout()
        self.open_button = QPushButton("Mở")
        self.close_button = QPushButton("Đóng")
        self.refresh_button = QPushButton("Làm mới")
        self.arrange_button = QPushButton("Sắp xếp")
        self.start_automation_button = QPushButton("Bắt đầu")
        self.stop_automation_button = QPushButton("Dừng")
        self.stop_automation_button.setObjectName("dangerBtn")
        
        layout.addWidget(self.open_button)
        layout.addWidget(self.close_button)
        layout.addWidget(self.refresh_button)
        layout.addWidget(self.arrange_button)
        layout.addWidget(self.start_automation_button)
        layout.addWidget(self.stop_automation_button)
        self.setLayout(layout)

        self.open_button.clicked.connect(self.openDevices)
        self.close_button.clicked.connect(self.closeDevices)
        self.refresh_button.clicked.connect(self.refreshDevices)
        self.arrange_button.clicked.connect(self.arrangeDevices)
        self.start_automation_button.clicked.connect(self.startAutomation)
        self.stop_automation_button.clicked.connect(self.stopAutomation)

    def openDevices(self):
        for device in self.main_app.selected_devices:
            self.main_app.openLDPlayer(device["name"])

    def closeDevices(self):
        for device in self.main_app.selected_devices:
            self.main_app.closeLDPlayer(device["name"])

    def refreshDevices(self):
        self.main_app.refreshDevices()

    def arrangeDevices(self):
        self.main_app.arrangeDevices()

    def startAutomation(self):
        self.main_app.startAutomation()

    def stopAutomation(self):
        self.main_app.stopAutomation()
