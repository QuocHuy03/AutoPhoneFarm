import requests
import time
import json
import re

class TMProxy:
    def __init__(self, api_key):
        self.api_key = api_key
        self.base_url = "https://tmproxy.com/api/proxy"

    def get_new_proxy(self, status_signal=None, emulator_name="", id_location=0, id_isp=0):
        """
        Get a new proxy from TMProxy.
        Nếu server yêu cầu chờ (next_request>0), thử lấy lại proxy hiện có
        qua endpoint get-current-proxy để dùng ngay; nếu không có thì mới đợi.
        Trả về chuỗi 'host:port' (https proxy) khi thành công, None nếu lỗi.
        """
        url = f"{self.base_url}/get-new-proxy"
        payload = {
            "api_key": self.api_key,
            "id_location": id_location,
            "id_isp": id_isp
        }
        headers = {
            'accept': 'application/json',
            'Content-Type': 'application/json'
        }

        while True:
            try:
                if status_signal:
                    status_signal.emit(emulator_name, "TMProxy: Requesting...")

                response = requests.post(url, headers=headers, json=payload, timeout=15)
                data = response.json()
                code = data.get('code', -1)

                # ── Thành công ────────────────────────────────────────
                if code == 0:
                    proxy_data = data.get('data', {})
                    next_req = proxy_data.get('next_request', 0)

                    # next_request > 0 → proxy cũ vẫn còn; lấy proxy hiện tại để dùng ngay
                    if next_req and int(next_req) > 0:
                        existing = self.get_current_proxy(status_signal, emulator_name)
                        if existing:
                            return existing

                        # fallback: không lấy được proxy cũ thì mới chờ
                        wait_time = int(next_req)
                        print(f"[{emulator_name}] TMProxy: next_request={wait_time}s, waiting...")
                        self._countdown(status_signal, emulator_name, wait_time, prefix="TMProxy Đợi")
                        continue

                    # Lấy proxy string từ field 'https'
                    https_proxy = proxy_data.get('https', '')
                    public_ip   = proxy_data.get('public_ip', '')
                    isp_name    = proxy_data.get('isp_name', '')
                    location    = proxy_data.get('location_name', '')

                    if not https_proxy:
                        if status_signal:
                            status_signal.emit(emulator_name, "TMProxy: Thiếu field https")
                        return None

                    # Nếu TMProxy trả về user/pass thì append vào proxy string
                    https_proxy = self._append_auth(https_proxy, proxy_data)

                    print(f"[{emulator_name}] TMProxy OK → IP: {public_ip} | ISP: {isp_name} | {location}")
                    if status_signal:
                        status_signal.emit(emulator_name, f"IP mới: {public_ip}")
                    return https_proxy

                # ── Rate-limit (code 5) hoặc next_request trong message ──
                elif code == 5:
                    msg = data.get('message', '')
                    wait_time = 60  # mặc định
                    m = re.search(r'(\d+)', msg)
                    if m:
                        wait_time = int(m.group(1))
                    print(f"[{emulator_name}] TMProxy rate-limit. Đợi {wait_time}s... msg: {msg}")
                    self._countdown(status_signal, emulator_name, wait_time, prefix="TMProxy Đợi")
                    continue  # Retry

                # ── Lỗi khác (key sai, hết gói...) ──────────────────────
                else:
                    err_msg = data.get('message', 'Unknown Error')
                    print(f"[{emulator_name}] TMProxy Err code={code}: {err_msg}")
                    if status_signal:
                        status_signal.emit(emulator_name, f"TMProxy Err: {err_msg[:30]}")
                    return None

            except Exception as e:
                print(f"[{emulator_name}] TMProxy exception: {e}")
                if status_signal:
                    status_signal.emit(emulator_name, f"TMProxy NetErr: {str(e)[:25]}")
                return None

    def get_current_proxy(self, status_signal=None, emulator_name=""):
        """Lấy proxy hiện đang hoạt động (không tạo mới)."""
        url = f"{self.base_url}/get-current-proxy"
        payload = {"api_key": self.api_key}
        headers = {
            'accept': 'application/json',
            'Content-Type': 'application/json'
        }
        try:
            if status_signal:
                status_signal.emit(emulator_name, "TMProxy: Lấy proxy hiện tại...")

            res = requests.post(url, headers=headers, json=payload, timeout=10)
            data = res.json()
            if data.get('code') != 0:
                if status_signal:
                    status_signal.emit(emulator_name, f"TMProxy Err: {data.get('message','?')[:30]}")
                return None

            proxy_data = data.get('data', {})
            https_proxy = proxy_data.get('https', '')
            public_ip   = proxy_data.get('public_ip', '')
            next_req    = proxy_data.get('next_request', 0)

            if not https_proxy:
                return None

            # Nếu TMProxy trả về user/pass thì append vào proxy string
            https_proxy = self._append_auth(https_proxy, proxy_data)

            print(f"[{emulator_name}] TMProxy dùng proxy cũ → IP: {public_ip} | còn {next_req}s tới request mới")
            if status_signal:
                status_signal.emit(emulator_name, f"IP cũ: {public_ip} ({next_req}s)")
            return https_proxy
        except Exception as e:
            print(f"[{emulator_name}] TMProxy get-current exception: {e}")
            if status_signal:
                status_signal.emit(emulator_name, f"TMProxy NetErr: {str(e)[:25]}")
            return None

    @staticmethod
    def _append_auth(proxy_str, proxy_data):
        """
        Nếu TMProxy response có user/pass thì append vào proxy_str
        thành dạng host:port:user:pass để handle_proxy_auth tự điền.
        Nếu proxy_str đã có sẵn user:pass (4 phần) thì giữ nguyên.
        """
        if not proxy_str:
            return proxy_str
        # Đã có user:pass rồi (host:port:user:pass)
        if proxy_str.count(":") >= 3:
            return proxy_str

        # Thử các field user/pass phổ biến của TMProxy
        user = (proxy_data.get('username') or proxy_data.get('user')
                or proxy_data.get('proxy_user') or '')
        pwd  = (proxy_data.get('password') or proxy_data.get('pass')
                or proxy_data.get('proxy_pass') or '')

        if user and pwd:
            return f"{proxy_str}:{user}:{pwd}"
        return proxy_str

    @staticmethod
    def _countdown(status_signal, emulator_name, seconds, prefix="Đợi"):
        """Đếm ngược `seconds` giây, hiển thị lên UI mỗi giây."""
        for remaining in range(int(seconds), 0, -1):
            if status_signal:
                status_signal.emit(emulator_name, f"{prefix} {remaining}s...")
            time.sleep(1)
        if status_signal:
            status_signal.emit(emulator_name, "TMProxy Retrying...")
        time.sleep(1)  # buffer nhỏ

    @staticmethod
    def get_locations():
        """Fetch available locations from TMProxy API"""
        url = "https://tmproxy.com/api/proxy/location"
        try:
            res = requests.post(url, headers={'accept': 'application/json'}, json={}, timeout=5)
            data = res.json()
            if data.get('code') == 0 and 'data' in data and 'locations' in data['data']:
                return data['data']['locations']
        except Exception:
            pass
        return []

    @staticmethod
    def get_isps():
        """Fetch available ISPs from TMProxy API"""
        url = "https://tmproxy.com/api/proxy/isp"
        try:
            res = requests.post(url, headers={'accept': 'application/json'}, json={}, timeout=5)
            data = res.json()
            if data.get('code') == 0 and 'data' in data and 'list_isp' in data['data']:
                return data['data']['list_isp']
        except Exception:
            pass
        return []
