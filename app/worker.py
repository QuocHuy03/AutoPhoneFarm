import time
import uiautomator2 as u2
from PyQt5.QtCore import pyqtSignal, QObject
from utils.cb_helper import RealPhone
from app.automation.chrome_search import run_chrome_search
from utils.api_helper import TMProxy
from app.automation.anti_detect import randomize_data_order, inter_task_delay, random_sleep
from app.automation.login_gmail import run_login_gmail


class Worker(QObject):
    finished = pyqtSignal()
    status_update = pyqtSignal(str, str)  # serial, status
    proxy_update = pyqtSignal(str, str)   # serial, ip

    def __init__(self, serial, proxy, stay_time, xpath_timeout=20,
                 use_tmproxy=False, tmproxy_key="", data_list=None,
                 repeat_count=1, tm_location=0, tm_isp=0,
                 reset_3g=False, reset_3g_wait=8, mode="search", clear_chrome=True,
                 proxy_type="http"):
        super().__init__()
        self.serial = serial           # ADB serial of real phone
        self.proxy = proxy
        self.proxy_type = proxy_type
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
        self.mode = mode
        self.clear_chrome = clear_chrome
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

                # Sử dụng dữ liệu theo đúng thứ tự (không xáo trộn)
                working_data = self.data_list.copy()
                print(f"[{self.serial}] Vòng {rep+1} - Data: {len(working_data)} items")

                # ── IP Rotation (Chạy 1 lần cho mỗi vòng lặp - 1 IP cho toàn bộ keyword) ────────────────────────────────
                progress_rep = f"[Vòng {rep+1}]"
                new_proxy = None
                
                # proxy_method = 'postern' | 'system' | None
                # Nếu dùng Postern thì auth được handle ở tầng network, Chrome
                # không hiện popup → KHÔNG cần handle_proxy_auth nữa.
                proxy_method = None

                if self.use_tmproxy and self.tmproxy_key:
                    d.app_stop("com.android.chrome")
                    self._emit(f"{progress_rep} Rotating IP...")

                    new_proxy = tm_proxy_api.get_new_proxy(
                        self.status_update, self.serial,
                        self.tm_location, self.tm_isp
                    )
                    if new_proxy:
                        self._emit(f"{progress_rep} Setting proxy: {new_proxy}")
                        # Smart set: Postern → fallback system
                        from app.automation.postern_helper import smart_set_proxy
                        ok, proxy_method = smart_set_proxy(
                            self.serial, new_proxy, "http",
                            status_callback=lambda m: self._emit(m)
                        )
                        if ok:
                            self._emit(f"{progress_rep} Proxy ON ({proxy_method})")
                        # Cập nhật cột Proxy/IP trên giao diện
                        self.proxy_update.emit(self.serial, new_proxy)
                        random_sleep(2, 4)
                    else:
                        self._emit(f"{progress_rep} Proxy Fail → Old IP")
                        random_sleep(2, 4)

                elif self.reset_3g:
                    # Reset mobile data để đổi IP
                    d.app_stop("com.android.chrome")
                    self._emit(f"{progress_rep} Resetting 3G...")
                    RealPhone.reset_3g(self.serial, self.reset_3g_wait)
                    self._emit(f"{progress_rep} 3G Reconnected")

                else:
                    # Static proxy (set once)
                    if rep == 0:
                        if self.proxy:
                            self._emit(f"Setting Proxy [{self.proxy_type.upper()}]: {self.proxy}")
                            # Smart set: Postern → fallback system
                            from app.automation.postern_helper import smart_set_proxy
                            ok, proxy_method = smart_set_proxy(
                                self.serial, self.proxy, self.proxy_type,
                                status_callback=lambda m: self._emit(m)
                            )
                            if ok:
                                self._emit(f"Proxy ON ({proxy_method})")
                            # Cập nhật cột Proxy/IP trên giao diện
                            self.proxy_update.emit(self.serial, self.proxy)
                        else:
                            RealPhone.remove_proxy(self.serial)
                        time.sleep(2)

                # ── Mở ip.me trên Chrome để hiển thị IP trước khi chạy task ──
                self._emit(f"{progress_rep} Checking IP (ip.me)...")
                # Wake + unlock, mở Chrome và bỏ qua Setup trước khi check ip.me
                # Wake + unlock, mở Chrome và bỏ qua Setup trước khi check ip.me
                from app.automation.chrome_utils import dismiss_chrome_setup, wake_and_unlock, handle_proxy_auth
                wake_and_unlock(d, emulator_name=self.serial, status_signal=self.status_update)
                d.app_start("com.android.chrome")
                time.sleep(2)
                dismiss_chrome_setup(d)
                
                d.shell('am start -a android.intent.action.VIEW -d "https://ip.me" com.android.chrome')
                random_sleep(3, 5)

                # Xử lý proxy auth nếu có (CHỈ khi dùng system settings, không phải Postern)
                current_proxy = new_proxy if (self.use_tmproxy and self.tmproxy_key) else self.proxy
                if current_proxy and proxy_method != "postern":
                    handle_proxy_auth(d, current_proxy, self.serial, self.status_update)
                # Khi đã dùng Postern, set current_proxy = None để các module bên dưới
                # (chrome_search, login_gmail) không gọi handle_proxy_auth nữa
                if proxy_method == "postern":
                    current_proxy = None

                random_sleep(2, 3)

                for index, data_item in enumerate(working_data):
                    if not self._is_running:
                        break

                    progress = f"[Vòng {rep+1}][{index+1}/{len(working_data)}]"

                    if "|" in data_item:
                        keyword, target_domain = data_item.split("|", 1)
                    else:
                        keyword, target_domain = "diệt mối", data_item or None

                    # ── Delay giữa các task (anti-detect) ───────────
                    if index > 0:
                        inter_task_delay(serial=self.serial)

                    # ── Run automation ─────────────────────────────
                    try:
                        if self.mode == "login_gmail":
                            run_login_gmail(
                                d, data_item, self.serial,
                                self.status_update, self.xpath_timeout,
                                clear_chrome=self.clear_chrome,
                                proxy_string=current_proxy,
                                stop_check=lambda: not self._is_running
                            )
                        else:
                            run_chrome_search(
                                d, target_domain, self.serial,
                                self.status_update, self.stay_time,
                                keyword, self.xpath_timeout,
                                clear_chrome=self.clear_chrome,
                                proxy_string=current_proxy,
                                stop_check=lambda: not self._is_running
                            )
                    except Exception as task_error:
                        self._emit(f"Task Err: {str(task_error)[:20]}")

            self._emit("Completed All")

        except Exception as e:
            print(f"[{self.serial}] Error: {e}")
            self._emit(f"Error: {str(e)[:20]}")
        finally:
            # ── Cleanup: Gỡ proxy + khôi phục bàn phím về ban đầu ──
            try:
                self._emit("Cleaning up...")
                RealPhone.remove_proxy(self.serial)
                self.proxy_update.emit(self.serial, "None")
                print(f"[{self.serial}] Proxy removed (cleanup)")
            except Exception as cleanup_err:
                print(f"[{self.serial}] Proxy cleanup error: {cleanup_err}")
            try:
                RealPhone.restore_keyboard(self.serial)
                print(f"[{self.serial}] Keyboard restored (cleanup)")
            except Exception as kb_err:
                print(f"[{self.serial}] Keyboard cleanup error: {kb_err}")
            self._emit("Cleanup Done")
            self.finished.emit()
