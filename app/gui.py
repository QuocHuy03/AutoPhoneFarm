import os
import json
from PyQt5.QtWidgets import (
    QMainWindow, QCheckBox, QVBoxLayout, QWidget, QPushButton,
    QTableWidget, QTableWidgetItem, QHBoxLayout, QFileDialog,
    QMessageBox, QHeaderView, QLineEdit, QLabel, QTabWidget, QTextEdit
)
from PyQt5.QtCore import Qt, QThread
from utils.cb_helper import LDPlayer
from app.worker import Worker

class MainApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.config_file = "config.json"
        self.loadConfig()
        self.selected_devices = []  # Store selected LDPlayer devices
        self.initUI()

    def loadConfig(self):
        default_path = r"E:\LDPlayer\LDPlayer9"
        self.pathLD = default_path
        self.stay_time = "60"
        self.data_list = ""
        self.res_width = "240"
        self.res_height = "426"
        self.res_dpi = "120"
        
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
                    self.lock_window = config.get("lock_window", False)
                    self.auto_close_emulator = config.get("auto_close_emulator", False)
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
            "lock_window": self.lockWindowCb.isChecked() if hasattr(self, 'lockWindowCb') else self.lock_window,
            "auto_close_emulator": self.autoCloseCb.isChecked() if hasattr(self, 'autoCloseCb') else self.auto_close_emulator
        }
        with open(self.config_file, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=4, ensure_ascii=False)

    def check_ld_path(self):
        if not os.path.isdir(self.pathLD):
            QMessageBox.warning(None, "LDPlayer Not Found", 
                                f"Could not find LDPlayer at {self.pathLD}.\nPlease select the LDPlayer installation folder.")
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
        self.tabs.addTab(self.devicesTab, "Devices")
        self.initDevicesTab()

        # Tab 2: Click Ads
        self.clickAdsTab = QWidget()
        self.tabs.addTab(self.clickAdsTab, "Click Ads")
        self.initClickAdsTab()
        
        # Tab 3: Setting
        self.settingTab = QWidget()
        self.tabs.addTab(self.settingTab, "Setting")
        self.initSettingTab()

    def initDevicesTab(self):
        layout = QVBoxLayout()
        self.devicesTab.setLayout(layout)

        self.ldplayer = LDPlayer(self.pathLD)
        self.devices = self.ldplayer.GetDevices2()

        # Top bar with Select All
        topLayout = QHBoxLayout()
        self.selectAllCb = QCheckBox("Select All")
        self.selectAllCb.stateChanged.connect(self.toggleSelectAll)
        topLayout.addStretch()
        topLayout.addWidget(self.selectAllCb)
        layout.addLayout(topLayout)

        self.tableWidget = QTableWidget()
        self.tableWidget.setColumnCount(7)
        self.tableWidget.setHorizontalHeaderLabels(
            ["Select", "Name", "Index", "ID", "Proxy (IP:Port)", "Data (Key|Domain)", "Status"]
        )
        self.tableWidget.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        layout.addWidget(self.tableWidget)

        self.button_panel = ButtonPanel(self)
        layout.addWidget(self.button_panel)
        
        self.populateTable()

    def initClickAdsTab(self):
        layout = QVBoxLayout()
        self.clickAdsTab.setLayout(layout)

        layout.addWidget(QLabel("Keyword|Domain List (One per line):"))
        self.dataInputArea = QTextEdit()
        self.dataInputArea.setPlaceholderText("diệt mối|dietmoigiare24h.com\nmuỗi|dietmuoi.com")
        self.dataInputArea.setPlainText(self.data_list)
        layout.addWidget(self.dataInputArea)

        buttonLayout = QHBoxLayout()
        applyBtn = QPushButton("Apply Data to Selected")
        applyBtn.clicked.connect(self.applyDataToDevices)
        buttonLayout.addWidget(applyBtn)

        saveBtn = QPushButton("Save All Settings")
        saveBtn.clicked.connect(self.saveConfig)
        buttonLayout.addWidget(saveBtn)
        
        layout.addLayout(buttonLayout)

    def initSettingTab(self):
        layout = QVBoxLayout()
        self.settingTab.setLayout(layout)

        # Path setup UI
        pathLayout = QHBoxLayout()
        pathLayout.addWidget(QLabel("LDPlayer Path:"))
        self.pathInput = QLineEdit(self.pathLD)
        pathLayout.addWidget(self.pathInput)
        self.savePathBtn = QPushButton("Save Path")
        self.savePathBtn.clicked.connect(self.updatePath)
        pathLayout.addWidget(self.savePathBtn)
        layout.addLayout(pathLayout)

        # Configs
        configLayout = QHBoxLayout()
        configLayout.addWidget(QLabel("Stay Time (s):"))
        self.stayTimeInput = QLineEdit(str(self.stay_time))
        self.stayTimeInput.setFixedWidth(60)
        configLayout.addWidget(self.stayTimeInput)
        
        configLayout.addWidget(QLabel(" XPath Wait (s):"))
        self.xpathTimeoutInput = QLineEdit(str(self.xpath_timeout))
        self.xpathTimeoutInput.setFixedWidth(40)
        configLayout.addWidget(self.xpathTimeoutInput)
        configLayout.addStretch()
        layout.addLayout(configLayout)

        # Resolution Settings
        resGroup = QHBoxLayout()
        resGroup.addWidget(QLabel("Resolution:"))
        self.widthInput = QLineEdit(self.res_width)
        self.widthInput.setPlaceholderText("Width")
        self.widthInput.setFixedWidth(50)
        resGroup.addWidget(self.widthInput)
        resGroup.addWidget(QLabel("x"))
        self.heightInput = QLineEdit(self.res_height)
        self.heightInput.setPlaceholderText("Height")
        self.heightInput.setFixedWidth(50)
        resGroup.addWidget(self.heightInput)
        resGroup.addWidget(QLabel(" DPI:"))
        self.dpiInput = QLineEdit(self.res_dpi)
        self.dpiInput.setPlaceholderText("DPI")
        self.dpiInput.setFixedWidth(40)
        resGroup.addWidget(self.dpiInput)
        
        resApplyBtn = QPushButton("Apply Resolution")
        resApplyBtn.clicked.connect(self.modifyResolution)
        resGroup.addWidget(resApplyBtn)
        resGroup.addStretch()
        layout.addLayout(resGroup)

        # Checkboxes
        checkLayout = QHBoxLayout()
        self.lockWindowCb = QCheckBox("Lock Window")
        self.lockWindowCb.setChecked(bool(self.lock_window))
        self.autoCloseCb = QCheckBox("Auto Close")
        self.autoCloseCb.setChecked(bool(self.auto_close_emulator))
        checkLayout.addWidget(self.lockWindowCb)
        checkLayout.addWidget(self.autoCloseCb)
        checkLayout.addStretch()
        layout.addLayout(checkLayout)
        
        layout.addStretch()

    def modifyResolution(self):
        if not self.selected_devices:
            QMessageBox.warning(self, "Error", "No devices selected.")
            return

        w = self.widthInput.text().strip()
        h = self.heightInput.text().strip()
        dpi = self.dpiInput.text().strip()
        
        if not w or not h or not dpi:
            QMessageBox.warning(self, "Error", "Invalid resolution params.")
            return

        for device in self.selected_devices:
            ld = LDPlayer(self.pathLD)
            ld.Info('name', device["name"])
            lock_param = "--lockwindow 1" if self.lockWindowCb.isChecked() else "--lockwindow 0"
            ld.Modify(f"--resolution {w},{h},{dpi} {lock_param}")
        
        QMessageBox.information(self, "Success", "Resolution/Lock applied.\nPlease restart emulators for changes to take effect.")

    def applyDataToDevices(self):
        data_lines = self.dataInputArea.toPlainText().strip().split("\n")
        if not data_lines or data_lines == [""]:
            QMessageBox.warning(self, "Error", "Data list is empty.")
            return

        if not self.selected_devices:
            QMessageBox.warning(self, "Error", "No devices selected.")
            return

        for i, device in enumerate(self.selected_devices):
            # Find the row in tableWidget
            row = next((r for r in range(self.tableWidget.rowCount()) 
                       if self.tableWidget.item(r, 1).text() == device["name"]), None)
            
            if row is not None:
                # Get data from list, rotate if list is shorter than selected devices
                data_pair = data_lines[i % len(data_lines)].strip()
                self.tableWidget.setItem(row, 5, QTableWidgetItem(data_pair))

        QMessageBox.information(self, "Success", "Data applied to selected devices in the table.")

    def refreshDevices(self):
        self.ldplayer = LDPlayer(self.pathLD)
        self.devices = self.ldplayer.GetDevices2()
        self.populateTable()
        self.selectAllCb.setChecked(False)
        self.selected_devices = []
        QMessageBox.information(self, "Success", "Device list refreshed.")

    def arrangeDevices(self):
        ld = LDPlayer(self.pathLD)
        ld.SortWnd()
        QMessageBox.information(self, "Success", "Windows arranged.")

    def updatePath(self):
        new_path = self.pathInput.text().strip()
        if os.path.isdir(new_path):
            self.pathLD = new_path
            self.saveConfig()
            QMessageBox.information(self, "Success", "LDPlayer path updated and saved.")
            self.ldplayer = LDPlayer(self.pathLD)
            self.devices = self.ldplayer.GetDevices2()
            self.populateTable()
        else:
            QMessageBox.warning(self, "Error", "Invalid directory path.")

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

    def startAutomation(self):
        for device in self.selected_devices:
            emulator_name = device["name"]
            
            # Find the row to get Proxy and Data
            row = next((r for r in range(self.tableWidget.rowCount()) 
                       if self.tableWidget.item(r, 1).text() == emulator_name), None)
            
            if row is None: continue

            proxy = self.tableWidget.item(row, 4).text().strip()
            data_raw = self.tableWidget.item(row, 5).text().strip()
            
            if "|" in data_raw:
                keyword, target_domain = data_raw.split("|")
            else:
                keyword, target_domain = "diệt mối", data_raw or "rentokil.com"

            try:
                stay_time = int(self.stayTimeInput.text().strip())
                xpath_timeout = int(self.xpathTimeoutInput.text().strip())
            except:
                stay_time = 60
                xpath_timeout = 20
            
            auto_close = self.autoCloseCb.isChecked()
            
            thread = QThread()
            # Pass everything to the worker
            worker = Worker(emulator_name, self.pathLD, target_domain, proxy, stay_time, keyword, xpath_timeout, auto_close)
            worker.moveToThread(thread)

            if not hasattr(self, 'threads'):
                self.threads = []
            
            self.threads.append((thread, worker))

            thread.started.connect(worker.run)
            worker.finished.connect(thread.quit)
            worker.finished.connect(worker.deleteLater)
            thread.finished.connect(thread.deleteLater)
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
            proxy_item = QTableWidgetItem("")
            self.tableWidget.setItem(index, 4, proxy_item)

            # Data Column
            data_item = QTableWidgetItem("")
            self.tableWidget.setItem(index, 5, data_item)

            # Status Column
            status_item = QTableWidgetItem("Chưa khởi động")
            status_item.setFlags(status_item.flags() & ~Qt.ItemIsEditable)
            status_item.setTextAlignment(Qt.AlignCenter)
            self.tableWidget.setItem(index, 6, status_item)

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
            if device not in self.selected_devices:
                self.selected_devices.append(device)
        else:
            if device in self.selected_devices:
                self.selected_devices.remove(device)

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
            status_item = self.tableWidget.item(index, 6) # Status column is 6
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
        self.open_button = QPushButton("Open")
        self.close_button = QPushButton("Close")
        self.refresh_button = QPushButton("Refresh")
        self.arrange_button = QPushButton("Arrange")
        self.start_automation_button = QPushButton("Start Automation")
        
        layout.addWidget(self.open_button)
        layout.addWidget(self.close_button)
        layout.addWidget(self.refresh_button)
        layout.addWidget(self.arrange_button)
        layout.addWidget(self.start_automation_button)
        self.setLayout(layout)

        self.open_button.clicked.connect(self.openDevices)
        self.close_button.clicked.connect(self.closeDevices)
        self.refresh_button.clicked.connect(self.refreshDevices)
        self.arrange_button.clicked.connect(self.arrangeDevices)
        self.start_automation_button.clicked.connect(self.startAutomation)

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
