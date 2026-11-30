import time
import uiautomator2 as u2
from PyQt5.QtCore import pyqtSignal, QObject
from utils.cb_helper import RealPhone, ADB
from app.automation.google_search import run_google_search
from app.automation import tun2tap_helper
from utils.api_helper import TMProxy
from app.automation.anti_detect import inter_task_delay, random_sleep


class Worker(QObject):
    finished = pyqtSignal()
    status_update = pyqtSignal(str, str)  # serial, status
    proxy_update = pyqtSignal(str, str)   # serial, ip

    def __init__(self, serial, proxy, stay_time, xpath_timeout=20,
                 use_tmproxy=False, tmproxy_key="", data_list=None,
                 repeat_count=1, tm_location=0, tm_isp=0,
                 reset_3g=False, reset_3g_wait=8, mode="search", clear_chrome=True,
                 clear_google_after=False,
                 proxy_type="http", gps_mode="none", gps_coords_text=""):
        super().__init__()
        self.serial = serial
        self.proxy = proxy
        self.proxy_type = proxy_type
        self.stay_time = stay_time
        self.xpath_timeout = xpath_timeout
        self.use_tmproxy = use_tmproxy
        self.tmproxy_key = tmproxy_key
        self.data_list = data_list or []
        self.repeat_count = repeat_count
        self.tm_location = tm_location
        self.tm_isp = tm_isp
        self.reset_3g = reset_3g
        self.reset_3g_wait = reset_3g_wait
        self.mode = mode
        self.clear_chrome = clear_chrome
        self.clear_google_after = clear_google_after
        self.gps_mode = gps_mode
        self.gps_coords_text = gps_coords_text
        self._is_running = True

    def stop(self):
        self._is_running = False

    def _emit(self, status):
        self.status_update.emit(self.serial, status)

    def _set_gps(self, label, proxy):
        from app.automation.gps_helper import setup_fake_gps_smart, set_coords_from_text
        if self.gps_coords_text:
            set_coords_from_text(self.gps_coords_text)
        mode = "random_file" if (self.gps_mode == "ip" and not proxy) else self.gps_mode
        self._emit(f"{label} GPS {'random' if mode == 'random_file' else 'lookup'}...")
        try:
            ok, loc = setup_fake_gps_smart(self.serial, proxy or "", gps_mode=mode)
            self._emit(f"{label} GPS {'✓ ' + loc.get('city', '?') if ok and loc else 'fail'}")
        except Exception as e:
            print(f"[{self.serial}] GPS err: {e}")
            self._emit(f"{label} GPS err")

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

            # Khoá màn hình ngang — tránh device xoay giữa chừng làm UI automation sai toạ độ
            ADB.run(self.serial, "shell settings put system accelerometer_rotation 0")
            ADB.run(self.serial, "shell settings put system user_rotation 0")

            if not self.data_list:
                self._emit("No Data to Run")
                return

            tm_proxy_api = TMProxy(self.tmproxy_key) if self.use_tmproxy else None

            for rep in range(self.repeat_count):
                if not self._is_running:
                    break

                self._emit(f"--- Vòng lặp {rep+1}/{self.repeat_count} ---")

                # Sử dụng dữ liệu theo đúng thứ tự (không xáo trộn)
                working_data = self.data_list.copy()
                print(f"[{self.serial}] Vòng {rep+1} - Data: {len(working_data)} items: {working_data}")

                progress_rep = f"[Vòng {rep+1}]"

                if self.use_tmproxy and self.tmproxy_key:
                    d.app_stop("com.android.chrome")
                    self._emit(f"{progress_rep} Rotating IP...")
                    new_proxy = tm_proxy_api.get_new_proxy(
                        self.status_update, self.serial,
                        self.tm_location, self.tm_isp
                    )
                    if new_proxy:
                        ok = tun2tap_helper.setup_and_connect(
                            d, new_proxy, "http",
                            emulator_name=self.serial,
                            status_signal=self.status_update,
                        )
                        self._emit(f"{progress_rep} Tun2TAP {'ON' if ok else 'fail'}")
                        self.proxy_update.emit(self.serial, new_proxy)
                        random_sleep(2, 4)
                        if self.gps_mode != "none":
                            self._set_gps(progress_rep, new_proxy)
                    else:
                        self._emit(f"{progress_rep} Proxy Fail → Old IP")
                        random_sleep(2, 4)

                elif self.reset_3g:
                    d.app_stop("com.android.chrome")
                    self._emit(f"{progress_rep} Resetting 3G...")
                    RealPhone.reset_3g(self.serial, self.reset_3g_wait)
                    self._emit(f"{progress_rep} 3G Reconnected")
                    if self.gps_mode != "none":
                        self._set_gps(progress_rep, None)

                if self.clear_chrome:
                    try:
                        GOOGLE_PKG = "com.google.android.googlequicksearchbox"
                        CHROME_PKG = "com.android.chrome"
                        # Chỉ force-stop, KHÔNG clear data và KHÔNG reset GAID
                        # (reset GAID mỗi lượt làm Google coi như user mới → không show ads)
                        d.app_stop(GOOGLE_PKG)
                        d.app_stop(CHROME_PKG)
                        print(f"[{self.serial}] Stop Google/Chrome OK (data giữ nguyên)")
                    except Exception as e:
                        print(f"[{self.serial}] Reset Google err: {e}")
                    self._emit(f"{progress_rep} Restart Google...")
                    random_sleep(2, 3)
                    # Set GPS theo IP proxy hiện tại sau khi reset
                    if self.gps_mode != "none":
                        cur_proxy = self.proxy if not self.use_tmproxy else None
                        self._set_gps(progress_rep, cur_proxy)

                for index, item in enumerate(working_data):
                    if not self._is_running:
                        break
                    if "|" in item:
                        kw, domain = item.split("|", 1)
                        keyword, domain = kw.strip(), domain.strip()
                    else:
                        keyword, domain = "diệt mối", item.strip()
                    if not domain:
                        continue
                    progress = f"[Vòng {rep+1}][{index+1}/{len(working_data)}]"
                    if index > 0:
                        inter_task_delay(serial=self.serial)
                    self._emit(f"{progress} '{keyword}' → {domain}")
                    try:
                        run_google_search(
                            d, [domain], self.serial,
                            self.status_update, self.stay_time,
                            keyword, self.xpath_timeout,
                            stop_check=lambda: not self._is_running,
                            clear_before=self.clear_chrome,
                            gps_active=(self.gps_mode != "none"),
                        )
                    except Exception as task_error:
                        self._emit(f"Task Err: {str(task_error)[:20]}")

                    # Reset Google sau mỗi lượt click xong
                    if self.clear_google_after and self._is_running:
                        try:
                            GOOGLE_PKG = "com.google.android.googlequicksearchbox"
                            d.app_stop(GOOGLE_PKG)
                            d.app_clear(GOOGLE_PKG)
                            ADB.run(self.serial, f"shell pm grant {GOOGLE_PKG} android.permission.ACCESS_FINE_LOCATION")
                            ADB.run(self.serial, f"shell pm grant {GOOGLE_PKG} android.permission.ACCESS_COARSE_LOCATION")
                            ADB.run(self.serial, f"shell appops set {GOOGLE_PKG} android:fine_location allow")
                            ADB.run(self.serial, f"shell appops set {GOOGLE_PKG} android:coarse_location allow")
                            self._emit(f"{progress} Google reset OK")
                        except Exception as clear_err:
                            print(f"[{self.serial}] Clear after err: {clear_err}")

            self._emit("Completed All")

        except Exception as e:
            print(f"[{self.serial}] Error: {e}")
            self._emit(f"Error: {str(e)[:20]}")
        finally:
            # ── Cleanup: Tắt Tun2TAP + khôi phục bàn phím + xóa GPS ảo ──
            try:
                RealPhone.restore_keyboard(self.serial)
                print(f"[{self.serial}] Keyboard restored (cleanup)")
            except Exception as kb_err:
                print(f"[{self.serial}] Keyboard cleanup error: {kb_err}")
            if self.gps_mode != "none":
                try:
                    from app.automation.gps_helper import clear_fake_gps
                    clear_fake_gps(self.serial)
                except Exception as gps_err:
                    print(f"[{self.serial}] Clear GPS err: {gps_err}")
            # Đóng Chrome + xóa recent apps (KHÔNG đóng Google)
            try:
                ADB.run(self.serial, "shell am force-stop com.android.chrome")
                ADB.run(self.serial, "shell am task removeall")
                print(f"[{self.serial}] Đã đóng Chrome + xóa recent apps")
            except Exception as re:
                print(f"[{self.serial}] Clear recents err: {re}")
            self._emit("Cleanup Done")
            self.finished.emit()
