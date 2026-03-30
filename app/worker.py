import time
import uiautomator2 as u2
from PyQt5.QtCore import pyqtSignal, QObject
from utils.cb_helper import RealPhone
from app.automation.chrome_search import run_chrome_search, verify_ip_in_chrome
from utils.api_helper import TMProxy
from app.automation.anti_detect import randomize_data_order, inter_task_delay, random_sleep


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

            for rep in range(self.repeat_count):
                if not self._is_running:
                    break

                self._emit(f"--- Vòng lặp {rep+1}/{self.repeat_count} ---")

                # Xáo trộn thứ tự data_list (anti-detect)
                working_data = randomize_data_order(self.data_list)
                print(f"[{self.serial}][ANTI] Vòng {rep+1} - Data randomized: {len(working_data)} items")

                for index, data_item in enumerate(working_data):
                    if not self._is_running:
                        break

                    progress = f"[Vòng {rep+1}][{index+1}/{len(working_data)}]"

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
                            self._emit(f"{progress} Setting proxy: {new_proxy}")
                            RealPhone.change_proxy(self.serial, new_proxy)
                            random_sleep(2, 4)

                            # ── Verify IP qua Chrome (ip.me) ──────
                            verify_ip_in_chrome(
                                d, self.status_update, self.serial,
                                expected_proxy_ip=new_proxy
                            )
                            random_sleep(1, 2)
                        else:
                            self._emit(f"{progress} Proxy Fail → Old IP")
                            random_sleep(2, 4)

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

                    # ── Delay giữa các task (anti-detect) ───────────
                    if index > 0:
                        inter_task_delay(serial=self.serial)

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
