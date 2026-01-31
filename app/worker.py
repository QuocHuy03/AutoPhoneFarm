import time
import uiautomator2 as u2
from PyQt5.QtCore import QThread, pyqtSignal, QObject
from utils.cb_helper import LDPlayer
from app.automation.chrome_search import run_chrome_search
from utils.api_helper import TMProxy

class Worker(QObject):
    finished = pyqtSignal()
    status_update = pyqtSignal(str, str) # emulator_name, status

    def __init__(self, emulator_name, pathLD, proxy, stay_time, xpath_timeout=20, auto_close=False, use_tmproxy=False, tmproxy_key="", data_list=None, repeat_count=1, tm_location=0, tm_isp=0):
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
        self.repeat_count = repeat_count
        self.tm_location = tm_location
        self.tm_isp = tm_isp
        self._is_running = True

    def stop(self):
        self._is_running = False

    def run(self):
        try:
            print(f"[{self.emulator_name}] Initializing LDPlayer...")
            self.status_update.emit(self.emulator_name, "Initializing...")
            ld = LDPlayer(self.pathLD)
            ld.Info('name', self.emulator_name)

            serial = ld.GetAdbSerial()
            print(f"[{self.emulator_name}] ADB Serial: {serial}")
            if not serial:
                self.status_update.emit(self.emulator_name, "Serial Not Found")
                return

            # Wait for device to be online
            self.status_update.emit(self.emulator_name, "Detecting ADB...")
            
            # --- Robust Serial Detection ---
            # Try Mapping 1: 127.0.0.1:5555...
            # Try Mapping 2: emulator-5554...
            idx = 0
            try:
                # Try to get index from name (e.g. LDPlayer-1 -> 1)
                if "-" in self.emulator_name:
                    idx = int(self.emulator_name.split("-")[-1])
            except: pass
            
            potential_serials = [
                f"127.0.0.1:{5555 + (idx * 2)}",
                f"emulator-{5554 + (idx * 2)}",
                f"127.0.0.1:{5555 + (idx * 1)}" # Some old versions increment by 1
            ]
            
            actual_serial = None
            is_online = False
            
            for s in potential_serials:
                print(f"[{self.emulator_name}] Testing serial: {s}")
                try:
                    test_d = u2.connect(s)
                    if test_d.info:
                        actual_serial = s
                        is_online = True
                        print(f"[{self.emulator_name}] Connected to {actual_serial}")
                        break
                except: continue
                
            if not is_online:
                 # Fallback to polling for a bit if not instantly available
                 self.status_update.emit(self.emulator_name, "Waiting for ADB...")
                 for i in range(15):
                     for s in potential_serials:
                         try:
                             if u2.connect(s).info:
                                 actual_serial = s
                                 is_online = True
                                 break
                         except: pass
                     if is_online: break
                     time.sleep(2)
            
            if not is_online:
                self.status_update.emit(self.emulator_name, "Device Not Found")
                print(f"[{self.emulator_name}] Error: Could not connect to any serial in {potential_serials}")
                return

            # Establish u2 connection
            self.status_update.emit(self.emulator_name, "Connecting u2...")
            d = u2.connect(actual_serial)
            
            # --- START DATA LOOP ---
            # If no data list, maybe just run one dummy? Or return?
            if not self.data_list:
                self.status_update.emit(self.emulator_name, "No Data to Run")
                return
            
            tm_proxy_api = TMProxy(self.tmproxy_key) if self.use_tmproxy else None

            for index, data_item in enumerate(self.data_list):
                if not self._is_running: break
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
                    new_proxy = tm_proxy_api.get_new_proxy(self.status_update, self.emulator_name, self.tm_location, self.tm_isp)
                    
                    if new_proxy:
                        self.status_update.emit(self.emulator_name, f"{progress_prefix}Applying New IP: {new_proxy}")
                        ld.ChangeProxy(new_proxy)
                        time.sleep(3) # Wait for network
                    else:
                        # Fallback: Happens only if API Key is invalid or TMProxy is down
                        self.status_update.emit(self.emulator_name, f"{progress_prefix}Proxy Fail -> Using Old IP")
                        time.sleep(3)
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
                    run_chrome_search(d, target_domain, self.emulator_name, self.status_update, self.stay_time, keyword, self.xpath_timeout, self.repeat_count, stop_check=lambda: not self._is_running)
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
