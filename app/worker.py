import time
import uiautomator2 as u2
from PyQt5.QtCore import pyqtSignal, QObject
from utils.cb_helper import RealPhone
from app.automation.chrome_search import run_chrome_search
from utils.api_helper import TMProxy


class Worker(QObject):
    finished = pyqtSignal()
    status_update = pyqtSignal(str, str)  # serial, status

    def __init__(self, serial, proxy, stay_time, xpath_timeout=20,
                 use_tmproxy=False, tmproxy_key="", data_list=None,
                 repeat_count=1, tm_location=0, tm_isp=0,
                 reset_3g=False, reset_3g_wait=8):
        super().__init__()
        self.serial = serial           # ADB serial of real phone
        self.proxy = proxy
        self.stay_time = stay_time
        self.xpath_timeout = xpath_timeout
        self.use_tmproxy = use_tmproxy
        self.tmproxy_key = tmproxy_key
        self.data_list = data_list if data_list else []
        self.repeat_count = repeat_count
        self.tm_location = tm_location
        self.tm_isp = tm_isp
        self.reset_3g = reset_3g
        self.reset_3g_wait = reset_3g_wait
        self._is_running = True

    def stop(self):
        self._is_running = False

    def _emit(self, status):
        self.status_update.emit(self.serial, status)

    def run(self):
        try:
            self._emit("Connecting...")
            print(f"[{self.serial}] Connecting via uiautomator2...")

            d = u2.connect(self.serial)
            info = d.info
            if not info:
                self._emit("Device Not Found")
                return

            print(f"[{self.serial}] Connected: {info.get('productName','?')}")
            self._emit("Connected")

            if not self.data_list:
                self._emit("No Data to Run")
                return

            tm_proxy_api = TMProxy(self.tmproxy_key) if self.use_tmproxy else None

            for index, data_item in enumerate(self.data_list):
                if not self._is_running:
                    break

                progress = f"[{index+1}/{len(self.data_list)}]"

                if "|" in data_item:
                    keyword, target_domain = data_item.split("|", 1)
                else:
                    keyword, target_domain = "diệt mối", data_item or None

                # ── IP Rotation ────────────────────────────────
                if self.use_tmproxy and self.tmproxy_key:
                    d.app_stop("com.android.chrome")
                    self._emit(f"{progress} Rotating IP...")

                    new_proxy = tm_proxy_api.get_new_proxy(
                        self.status_update, self.serial,
                        self.tm_location, self.tm_isp
                    )
                    if new_proxy:
                        self._emit(f"{progress} New IP: {new_proxy}")
                        RealPhone.change_proxy(self.serial, new_proxy)
                        time.sleep(3)
                    else:
                        self._emit(f"{progress} Proxy Fail → Old IP")
                        time.sleep(3)

                elif self.reset_3g:
                    # Reset mobile data để đổi IP
                    d.app_stop("com.android.chrome")
                    self._emit(f"{progress} Resetting 3G...")
                    RealPhone.reset_3g(self.serial, self.reset_3g_wait)
                    self._emit(f"{progress} 3G Reconnected")

                else:
                    # Static proxy (set once)
                    if index == 0:
                        if self.proxy:
                            self._emit(f"Setting Proxy: {self.proxy}")
                            RealPhone.change_proxy(self.serial, self.proxy)
                        else:
                            RealPhone.remove_proxy(self.serial)
                        time.sleep(2)

                # ── Run automation ─────────────────────────────
                try:
                    run_chrome_search(
                        d, target_domain, self.serial,
                        self.status_update, self.stay_time,
                        keyword, self.xpath_timeout,
                        stop_check=lambda: not self._is_running
                    )
                except Exception as task_error:
                    self._emit(f"Task Err: {str(task_error)[:20]}")

            self._emit("Completed All")

        except Exception as e:
            print(f"[{self.serial}] Error: {e}")
            self._emit(f"Error: {str(e)[:20]}")
        finally:
            self.finished.emit()
