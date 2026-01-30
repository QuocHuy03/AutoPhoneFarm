import time
import uiautomator2 as u2
from PyQt5.QtCore import QThread, pyqtSignal, QObject
from utils.cb_helper import LDPlayer
from app.automation.chrome_search import run_chrome_search

class Worker(QObject):
    finished = pyqtSignal()
    status_update = pyqtSignal(str, str) # emulator_name, status

    def __init__(self, emulator_name, pathLD, target_domain, proxy, stay_time, keyword="diệt mối", xpath_timeout=20, auto_close=False):
        super().__init__()
        self.emulator_name = emulator_name
        self.pathLD = pathLD
        self.target_domain = target_domain
        self.proxy = proxy
        self.stay_time = stay_time
        self.keyword = keyword
        self.xpath_timeout = xpath_timeout
        self.auto_close = auto_close

    def run(self):
        try:
            self.status_update.emit(self.emulator_name, "Initializing...")
            ld = LDPlayer(self.pathLD)
            ld.Info('name', self.emulator_name)

            serial = ld.GetAdbSerial()
            if not serial:
                self.status_update.emit(self.emulator_name, "Serial Not Found")
                return

            # Wait for device to be online
            self.status_update.emit(self.emulator_name, "Waiting for ADB...")
            max_retries = 30
            is_online = False
            for i in range(max_retries):
                status = ld.GetStatus()
                if status == "1":
                    # Check if ADB is actually responding
                    out = ld.AdbLd("shell getprop sys.boot_completed")
                    if "1" in out:
                        is_online = True
                        break
                
                self.status_update.emit(self.emulator_name, f"ADB Offline ({i+1}/{max_retries})")
                time.sleep(2)
            
            if not is_online:
                self.status_update.emit(self.emulator_name, "Device Timeout")
                return

            # Apply Proxy if provided
            if self.proxy:
                self.status_update.emit(self.emulator_name, f"Setting Proxy: {self.proxy}")
                ld.ChangeProxy(self.proxy)
            else:
                ld.RemoveProxy()
            
            time.sleep(2) # Đợi hệ thống cập nhật proxy

            # Retry connecting to u2
            self.status_update.emit(self.emulator_name, "Connecting u2...")
            d = None
            for retry in range(3):
                try:
                    d = u2.connect(serial)
                    d.info # Trigger connection check
                    break
                except Exception as ce:
                    if retry == 2: raise ce
                    self.status_update.emit(self.emulator_name, f"u2 Retry {retry+1}...")
                    time.sleep(3)

            # Call the specific automation logic with keyword
            run_chrome_search(d, self.target_domain, self.emulator_name, self.status_update, self.stay_time, self.keyword, self.xpath_timeout)
            
            if self.auto_close:
                self.status_update.emit(self.emulator_name, "Auto-Closing...")
                ld.Close()

            self.status_update.emit(self.emulator_name, "Completed")
        except Exception as e:
            print(f"Error in {self.emulator_name}: {e}")
            self.status_update.emit(self.emulator_name, f"Error: {str(e)[:15]}")
        finally:
            self.finished.emit()
