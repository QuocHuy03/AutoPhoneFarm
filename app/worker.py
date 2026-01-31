import time
import uiautomator2 as u2
from PyQt5.QtCore import QThread, pyqtSignal, QObject
from utils.cb_helper import LDPlayer
from app.automation.chrome_search import run_chrome_search
from utils.api_helper import TMProxy

class Worker(QObject):
    finished = pyqtSignal()
    status_update = pyqtSignal(str, str) # emulator_name, status

    def __init__(self, emulator_name, pathLD, proxy, stay_time, xpath_timeout=20, auto_close=False, use_tmproxy=False, tmproxy_key="", data_list=None):
        super().__init__()
        self.emulator_name = emulator_name
        self.pathLD = pathLD
        self.proxy = proxy
        self.stay_time = stay_time
        self.xpath_timeout = xpath_timeout
        self.auto_close = auto_close
        self.use_tmproxy = use_tmproxy
        self.tmproxy_key = tmproxy_key
        self.data_list = data_list if data_list else []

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
                    out = ld.AdbLd("shell getprop sys.boot_completed")
                    if "1" in out:
                        is_online = True
                        break
                
                self.status_update.emit(self.emulator_name, f"ADB Offline ({i+1}/{max_retries})")
                time.sleep(2)
            
            if not is_online:
                self.status_update.emit(self.emulator_name, "Device Timeout")
                return

            # Establish u2 connection ONCE at start? or reconnect every time?
            # It's safer to connect once but checks alive
            self.status_update.emit(self.emulator_name, "Connecting u2...")
            d = None
            for retry in range(3):
                try:
                    d = u2.connect(serial)
                    d.info 
                    break
                except Exception as ce:
                    if retry == 2: raise ce
                    self.status_update.emit(self.emulator_name, f"u2 Retry {retry+1}...")
                    time.sleep(3)
            
            # --- START DATA LOOP ---
            # If no data list, maybe just run one dummy? Or return?
            if not self.data_list:
                self.status_update.emit(self.emulator_name, "No Data to Run")
                return
            
            tm_proxy_api = TMProxy(self.tmproxy_key) if self.use_tmproxy else None

            for index, data_item in enumerate(self.data_list):
                progress_prefix = f"[{index+1}/{len(self.data_list)}] "
                
                if "|" in data_item:
                    keyword, target_domain = data_item.split("|")
                else:
                    keyword, target_domain = "diệt mối", data_item or None
                
                # --- PROXY ROTATION ---
                if self.use_tmproxy and tm_proxy_api:
                    # Close Chrome first
                    d.app_stop("com.android.chrome")
                    
                    self.status_update.emit(self.emulator_name, f"{progress_prefix}Rotate IP (or fallback)...")
                    new_proxy = tm_proxy_api.get_new_proxy(self.status_update, self.emulator_name)
                    
                    if new_proxy:
                        self.status_update.emit(self.emulator_name, f"{progress_prefix}Applying New IP: {new_proxy}")
                        ld.ChangeProxy(new_proxy)
                        time.sleep(3) # Wait for network
                    else:
                        # Fallback: Just keep running
                        # Message already emitted by api_helper (TMProxy Wait Xs -> Old IP)
                        time.sleep(3) # Wait 3s for user to see the status
                else:
                    # Static Proxy Logic (Only once or always?)
                    # If not using TMProxy, we just set static proxy once at start mostly,
                    # but if iterating list, maybe ensure it's set every time?
                    if index == 0:
                        if self.proxy:
                            self.status_update.emit(self.emulator_name, f"Setting Static Proxy: {self.proxy}")
                            ld.ChangeProxy(self.proxy)
                        else:
                            ld.RemoveProxy()
                        time.sleep(2)

                # --- RUN SEARCH ---
                # Pass progress prefix to status updates inside chrome search?
                # chrome_search doesn't accept prefix, but status_signal is passed.
                # Maybe wraps signal? For simplicity, just run.
                
                try:
                    run_chrome_search(d, target_domain, self.emulator_name, self.status_update, self.stay_time, keyword, self.xpath_timeout)
                except Exception as task_error:
                     self.status_update.emit(self.emulator_name, f"Task Error: {str(task_error)[:10]}")

            # --- END DATA LOOP ---
            
            if self.auto_close:
                self.status_update.emit(self.emulator_name, "Auto-Closing...")
                ld.Close()

            self.status_update.emit(self.emulator_name, "Completed All")
            
        except Exception as e:
            print(f"Error in {self.emulator_name}: {e}")
            self.status_update.emit(self.emulator_name, f"Error: {str(e)[:15]}")
        finally:
            self.finished.emit()
