import os
import subprocess
import time
import base64

# ─────────────────────────────────────────────
#  ADB Helper (low-level, serial-based)
# ─────────────────────────────────────────────
class ADB:
    @staticmethod
    def run(serial, cmd, timeout=15):
        """Run an ADB shell command on a specific device by serial."""
        try:
            full = f'adb -s {serial} {cmd}'
            out = subprocess.check_output(full, shell=True,
                                          stderr=subprocess.STDOUT,
                                          timeout=timeout)
            return out.decode('utf-8', errors='ignore').strip()
        except subprocess.TimeoutExpired:
            return "TIMEOUT"
        except subprocess.CalledProcessError as e:
            return e.output.decode('utf-8', errors='ignore').strip()
        except Exception as e:
            return f"ERROR: {e}"

    @staticmethod
    def run_global(cmd, timeout=15):
        """Run a top-level ADB command (no -s serial)."""
        try:
            out = subprocess.check_output(cmd, shell=True,
                                          stderr=subprocess.STDOUT,
                                          timeout=timeout)
            return out.decode('utf-8', errors='ignore').strip()
        except Exception as e:
            return f"ERROR: {e}"


# ─────────────────────────────────────────────
#  RealPhone – quét và thao tác phone thật
# ─────────────────────────────────────────────
class RealPhone:
    """Manages real Android devices connected via ADB (USB or WiFi)."""

    # ── Device scanning ────────────────────────
    @staticmethod
    def get_devices():
        """
        Returns a list of dicts: {serial, model, status}
        Scans connected devices via 'adb devices'.
        """
        output = ADB.run_global("adb devices -l")
        devices = []
        for line in output.splitlines():
            line = line.strip()
            if not line or "List of devices" in line:
                continue
            parts = line.split()
            if len(parts) < 2:
                continue
            serial = parts[0]
            status = parts[1]
            if status != "device":
                continue  # skip offline/unauthorized
            # Extract model from 'model:...' token
            model = serial  # default
            for token in parts[2:]:
                if token.startswith("model:"):
                    model = token.replace("model:", "").replace("_", " ")
                    break
            devices.append({"serial": serial, "model": model, "status": status})
        return devices

    # ── Network / 3G reset ─────────────────────
    @staticmethod
    def reset_3g(serial, wait_seconds=8, off_seconds=5):
        """
        Reset IP bằng cách BẬT/TẮT chế độ máy bay (airplane mode).
        Bật máy bay → tắt sóng hẳn (off_seconds giây) → tắt máy bay để SIM
        đăng ký lại mạng và được cấp IP mới. Cách này ăn chắc hơn svc data
        (vốn hay giữ nguyên IP cũ vì session PDP không rớt).
        """
        # Bật chế độ máy bay → ngắt sóng di động hoàn toàn
        ADB.run(serial, "shell cmd connectivity airplane-mode enable")   # Android 11+ (không cần root)
        ADB.run(serial, "shell settings put global airplane_mode_on 1")  # dự phòng máy đời cũ
        ADB.run(serial, "shell am broadcast -a android.intent.action.AIRPLANE_MODE --ez state true")
        time.sleep(off_seconds)              # giữ máy bay đủ lâu để mạng rớt hẳn → IP mới
        # Tắt chế độ máy bay → SIM đăng ký lại mạng
        ADB.run(serial, "shell cmd connectivity airplane-mode disable")
        ADB.run(serial, "shell settings put global airplane_mode_on 0")
        ADB.run(serial, "shell am broadcast -a android.intent.action.AIRPLANE_MODE --ez state false")
        time.sleep(wait_seconds)             # đợi SIM bắt lại sóng + cấp IP mới

    @staticmethod
    def toggle_airplane(serial, wait_seconds=10):
        """Alternative IP reset via airplane mode toggle (works on all Android versions)."""
        # Turn on airplane mode
        ADB.run(serial, "shell settings put global airplane_mode_on 1")
        ADB.run(serial, "shell am broadcast -a android.intent.action.AIRPLANE_MODE")
        time.sleep(4)
        # Turn off airplane mode
        ADB.run(serial, "shell settings put global airplane_mode_on 0")
        ADB.run(serial, "shell am broadcast -a android.intent.action.AIRPLANE_MODE")
        time.sleep(wait_seconds)

    # ── Reboot ─────────────────────────────────
    @staticmethod
    def reboot(serial):
        """Reboot the device and wait for it to come back online."""
        ADB.run(serial, "reboot", timeout=5)

    @staticmethod
    def wait_for_boot(serial, timeout=120):
        """Wait until device finishes booting after reboot."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            result = ADB.run(serial, "shell getprop sys.boot_completed", timeout=5)
            if result.strip() == "1":
                return True
            time.sleep(3)
        return False

    # ── Proxy ──────────────────────────────────
    @staticmethod
    def change_proxy(serial, proxy, proxy_type="http"):
        """
        Set proxy on device.
        proxy format: 'host:port' or 'host:port:user:pass'
        proxy_type: 'http', 'https', 'socks4', 'socks5'
        """
        # Extract host:port (strip user:pass for system settings)
        proxy_ip_port = proxy
        if proxy.count(":") >= 2:
            parts = proxy.split(":")
            proxy_ip_port = f"{parts[0]}:{parts[1]}"

        if proxy_type in ("socks4", "socks5"):
            # SOCKS proxy: dùng global socks proxy settings
            if ":" in proxy_ip_port:
                host, port = proxy_ip_port.split(":", 1)
            else:
                host, port = proxy_ip_port, "1080"
            # Xóa HTTP proxy cũ nếu có
            ADB.run(serial, 'shell settings put global http_proxy ""')
            ADB.run(serial, "shell settings delete global http_proxy")
            # Set SOCKS proxy
            ADB.run(serial, f"shell setprop net.socks.proxy.host {host}")
            ADB.run(serial, f"shell setprop net.socks.proxy.port {port}")
            # Một số ROM hỗ trợ global proxy dạng socks
            socks_ver = "5" if proxy_type == "socks5" else "4"
            ADB.run(serial, f"shell setprop net.socks.proxy.version {socks_ver}")
            # Set qua iptables + ProxyDroid-style nếu có root
            ADB.run(serial, f"shell settings put global global_http_proxy_host {host}")
            ADB.run(serial, f"shell settings put global global_http_proxy_port {port}")
        else:
            # HTTP/HTTPS proxy: dùng global http_proxy
            ADB.run(serial, f"shell settings put global http_proxy {proxy_ip_port}")
            if ":" in proxy_ip_port:
                host, port = proxy_ip_port.split(":", 1)
                ADB.run(serial, f"shell settings put global global_http_proxy_host {host}")
                ADB.run(serial, f"shell settings put global global_http_proxy_port {port}")
            # Xóa SOCKS settings cũ
            ADB.run(serial, "shell setprop net.socks.proxy.host ''")
            ADB.run(serial, "shell setprop net.socks.proxy.port ''")

        ADB.run(serial, "shell am broadcast -a android.intent.action.PROXY_CHANGE")

    @staticmethod
    def remove_proxy(serial):
        """Remove all proxy settings (HTTP + SOCKS) from device completely."""
        # Xóa HTTP proxy
        ADB.run(serial, 'shell settings put global http_proxy ""')
        ADB.run(serial, "shell settings delete global http_proxy")
        ADB.run(serial, "shell settings delete global global_http_proxy_host")
        ADB.run(serial, "shell settings delete global global_http_proxy_port")
        ADB.run(serial, "shell settings delete global global_http_proxy_exclusion_list")
        ADB.run(serial, "shell settings delete global global_proxy_pac_url")
        # Xóa SOCKS proxy
        ADB.run(serial, "shell setprop net.socks.proxy.host ''")
        ADB.run(serial, "shell setprop net.socks.proxy.port ''")
        ADB.run(serial, "shell setprop net.socks.proxy.version ''")
        # Broadcast để Android cập nhật ngay lập tức
        ADB.run(serial, "shell am broadcast -a android.intent.action.PROXY_CHANGE")
        # Fallback: set lại bằng :0 rồi xóa (đảm bảo tương thích nhiều Android version)
        ADB.run(serial, "shell settings put global http_proxy :0")
        ADB.run(serial, "shell settings delete global http_proxy")
        ADB.run(serial, "shell am broadcast -a android.intent.action.PROXY_CHANGE")

    # ── App control ────────────────────────────
    @staticmethod
    def app_stop(serial, package):
        ADB.run(serial, f"shell am force-stop {package}")

    @staticmethod
    def app_clear(serial, package):
        ADB.run(serial, f"shell pm clear {package}")

    # ── Text input ─────────────────────────────
    @staticmethod
    def get_default_ime(serial):
        """Lấy bàn phím mặc định hiện tại của thiết bị."""
        result = ADB.run(serial, "shell settings get secure default_input_method")
        if result and not result.startswith("ERROR") and result != "null":
            return result.strip()
        return None

    @staticmethod
    def restore_keyboard(serial):
        """Khôi phục bàn phím về mặc định (không phải AdbIME)."""
        current = ADB.run(serial, "shell settings get secure default_input_method")
        if current and "adbkeyboard" in current.lower():
            # Thử các bàn phím phổ biến trên Android
            fallback_imes = [
                "com.google.android.inputmethod.latin/com.android.inputmethod.latin.LatinIME",  # Gboard
                "com.samsung.android.honeyboard/.service.HoneyBoardService",  # Samsung
                "com.android.inputmethod.latin/.LatinIME",  # AOSP
                "com.swiftkey.swiftkey/com.touchtype.KeyboardService",  # SwiftKey
                "com.oppo.ime/.ImeService",  # Oppo
                "com.vivo.ime/.VivoIME",  # Vivo
            ]
            # Lấy danh sách IME đang bật trên máy
            enabled = ADB.run(serial, "shell ime list -s")
            if enabled and not enabled.startswith("ERROR"):
                for ime in enabled.strip().splitlines():
                    ime = ime.strip()
                    if ime and "adbkeyboard" not in ime.lower():
                        ADB.run(serial, f"shell ime set {ime}")
                        print(f"[{serial}] Keyboard restored to: {ime}")
                        return True
            # Fallback: thử từng bàn phím phổ biến
            for ime in fallback_imes:
                result = ADB.run(serial, f"shell ime set {ime}")
                if result and "selected" in result.lower():
                    print(f"[{serial}] Keyboard restored to: {ime}")
                    return True
        return False

    @staticmethod
    def send_text_vn(serial, text):
        """Send Vietnamese text via AdbIME broadcast."""
        encoded = str(base64.b64encode(text.encode('utf-8')))[2:-1]
        # Lưu bàn phím hiện tại trước khi đổi
        original_ime = RealPhone.get_default_ime(serial)
        ADB.run(serial, "shell ime set com.android.adbkeyboard/.AdbIME")
        ADB.run(serial, f"shell am broadcast -a ADB_INPUT_B64 --es msg {encoded}")
        # Trả về bàn phím gốc
        if original_ime and "adbkeyboard" not in original_ime.lower():
            ADB.run(serial, f"shell ime set {original_ime}")

    # ── Connect WiFi ADB ───────────────────────
    @staticmethod
    def connect_wifi(ip, port=5555):
        """Connect to a device over WiFi ADB."""
        result = ADB.run_global(f"adb connect {ip}:{port}")
        return result

    @staticmethod
    def disconnect_wifi(ip, port=5555):
        """Disconnect a WiFi ADB device."""
        return ADB.run_global(f"adb disconnect {ip}:{port}")

    # ── Farm Utilities ─────────────────────────
    @staticmethod
    def check_ip(serial):
        """Get the public IP of the device. Handles missing curl by falling back to wget and nc."""
        # 1. Try curl
        cmd_curl = "shell curl -s --max-time 5 api.ipify.org"
        result = ADB.run(serial, cmd_curl, timeout=10)
        if result and "inaccessible" not in result and "not found" not in result and not result.startswith("ERROR"):
            return result.strip()
            
        # 2. Fallback to wget
        cmd_wget = "shell wget -qO- api.ipify.org"
        result2 = ADB.run(serial, cmd_wget, timeout=10)
        if result2 and "inaccessible" not in result2 and "not found" not in result2 and not result2.startswith("ERROR"):
            return result2.strip()
            
        # 3. Fallback to netcat (raw HTTP request)
        cmd_nc = "shell \"printf 'GET / HTTP/1.0\\r\\nHost: api.ipify.org\\r\\n\\r\\n' | nc api.ipify.org 80\""
        result3 = ADB.run(serial, cmd_nc, timeout=10)
        if result3 and "not found" not in result3 and not result3.startswith("ERROR"):
            # Extract the last line which usually contains the IP payload from simple HTTP/1.0
            ip_line = [x.strip() for x in result3.splitlines() if x.strip()][-1]
            if "." in ip_line:
                return ip_line
            
        return "Lỗi/Không có mạng"

    @staticmethod
    def screenshot(serial, save_path=None):
        """Take a screenshot and pull to local. Returns local path."""
        remote = "/sdcard/screenshot.png"
        ADB.run(serial, f"shell screencap -p {remote}", timeout=10)
        if not save_path:
            save_path = os.path.join(os.getcwd(), f"screenshot_{serial.replace(':', '_')}.png")
        ADB.run_global(f"adb -s {serial} pull {remote} \"{save_path}\"", timeout=10)
        ADB.run(serial, f"shell rm {remote}")
        return save_path

    @staticmethod
    def get_battery(serial):
        """Get battery level and temperature."""
        result = ADB.run(serial, "shell dumpsys battery", timeout=5)
        try:
            level = "N/A"
            temp = "N/A"
            for line in result.split('\n'):
                if "level:" in line:
                    level = line.split(":")[1].strip() + "%"
                elif "temperature:" in line:
                    t_val = line.split(":")[1].strip()
                    temp = str(float(t_val) / 10.0) + "°C"
            return f"Pin: {level} - Nhiệt: {temp}"
        except Exception:
            return "N/A"

    @staticmethod
    def kill_all_apps(serial):
        """Kill all running user apps (not system) on the device."""
        # Force-stop common user-facing apps
        packages = [
            "com.android.chrome",
            "com.android.vending",  # Play Store
        ]
        for pkg in packages:
            ADB.run(serial, f"shell am force-stop {pkg}", timeout=5)
        # Also kill recents
        ADB.run(serial, "shell input keyevent KEYCODE_HOME", timeout=5)
        return True

    @staticmethod
    def find_phone(serial):
        """Wake screen, max volume, and play ringtone."""
        ADB.run(serial, "shell input keyevent KEYCODE_WAKEUP")
        # Press volume up 15 times to ensure max volume
        for _ in range(15):
            ADB.run(serial, "shell input keyevent 24")
        # Play default ringtone
        ADB.run(serial, "shell am start -a android.intent.action.VIEW -d file:///system/media/audio/ringtones/Beryllium.ogg -t audio/ogg")
        return True

    @staticmethod
    def wake_up(serial):
        """Wake the device screen."""
        ADB.run(serial, "shell input keyevent KEYCODE_WAKEUP")

    @staticmethod
    def install_apk(serial, apk_path):
        """
        Install APK to device. Hỗ trợ:
          - .apk thường: adb install
          - .apkm (APKMirror bundle), .xapk, .apks: extract → install-multiple
        """
        ext = os.path.splitext(apk_path)[1].lower()

        if ext == ".apk":
            result = ADB.run_global(f'adb -s {serial} install -g -r "{apk_path}"')
            return "Success" in result

        if ext in (".apkm", ".xapk", ".apks"):
            return RealPhone._install_split_apks(serial, apk_path)

        return False

    @staticmethod
    def _install_split_apks(serial, bundle_path):
        """Extract bundle APK (.apkm/.xapk/.apks) và cài qua install-multiple."""
        import zipfile
        import tempfile
        import shutil

        tmpdir = tempfile.mkdtemp(prefix="apkm_")
        try:
            with zipfile.ZipFile(bundle_path, 'r') as zf:
                # Extract chỉ các file .apk
                apk_members = [m for m in zf.namelist() if m.lower().endswith(".apk")]
                if not apk_members:
                    print(f"[install] {bundle_path}: không có .apk bên trong")
                    return False
                for m in apk_members:
                    zf.extract(m, tmpdir)

            extracted_apks = []
            for root, _, files in os.walk(tmpdir):
                for f in files:
                    if f.lower().endswith(".apk"):
                        extracted_apks.append(os.path.join(root, f))

            if not extracted_apks:
                return False

            # Build adb install-multiple command
            apk_args = " ".join(f'"{p}"' for p in extracted_apks)
            cmd = f'adb -s {serial} install-multiple -g -r {apk_args}'
            result = ADB.run_global(cmd, timeout=120)
            return "Success" in result
        except Exception as e:
            print(f"[install] Bundle err {bundle_path}: {e}")
            return False
        finally:
            try:
                shutil.rmtree(tmpdir, ignore_errors=True)
            except Exception:
                pass

    @staticmethod
    def get_app_version(serial, package):
        """Lấy versionName cao nhất của package (split APK có thể có nhiều dòng)."""
        out = ADB.run(serial, f"shell pm dump {package}")
        best_major = -1
        best_ver = None
        for line in out.splitlines():
            line = line.strip()
            if not line.startswith("versionName="):
                continue
            ver = line.split("=", 1)[1].strip()
            try:
                major = int(ver.split(".")[0])
                if major > best_major:
                    best_major = major
                    best_ver = ver
            except Exception:
                if best_ver is None:
                    best_ver = ver
        return best_ver

    @staticmethod
    def get_sms_app(serial):
        """
        Tự detect app SMS đang cài trên máy.
        Thử theo thứ tự ưu tiên, trả về package name đầu tiên tìm thấy.
        """
        candidates = [
            "com.google.android.apps.messaging",   # Google Messages
            "com.samsung.android.messaging",        # Samsung
            "com.coloros.mms",                      # OPPO / Realme
            "com.vivo.mms",                         # Vivo
            "com.android.mms",                      # AOSP / Xiaomi MIUI
            "com.miui.sms",                         # Xiaomi mới
            "com.oppo.mms",                         # OPPO cũ
        ]
        out = ADB.run(serial, "shell pm list packages")
        for pkg in candidates:
            if f"package:{pkg}" in out:
                return pkg
        # Fallback: hỏi intent DEFAULT SMS handler
        result = ADB.run(
            serial,
            "shell cmd package resolve-activity --brief -a android.intent.action.SENDTO -d sms:"
        )
        for line in result.splitlines():
            line = line.strip()
            if "/" in line and not line.startswith("No"):
                return line.split("/")[0]
        return None

    @staticmethod
    def is_package_installed(serial, package):
        """Check xem 1 package có cài trên device chưa."""
        if not package:
            return False
        out = ADB.run(serial, f"shell pm list packages {package}")
        # Output dạng "package:com.tunnelworkshop.postern"
        return f"package:{package}" in out

    @staticmethod
    def get_apk_package_name(apk_path):
        """
        Lấy package name từ file APK / .apkm / .xapk.
        Strategy:
          1. Filename pattern: APKMirror đặt tên 'com.xxx.yyy_version_...'
          2. Mapping keyword cho các app phổ biến
          3. aapt (nếu cài)
        """
        fname = os.path.basename(apk_path)
        fname_lower = fname.lower()

        # Strategy 1: APKMirror filename bắt đầu bằng package name
        # vd: com.lexa.fakegps_2.1.2-2102_4dpi_14lang_xxx.apkm
        first_part = fname.split("_")[0]
        if "." in first_part and first_part.replace(".", "").replace("-", "").isalnum():
            # Check format: chứa ít nhất 2 dấu chấm (com.xxx.yyy)
            if first_part.count(".") >= 1 and first_part[0].isalpha():
                return first_part

        # Strategy 2: Mapping keyword
        KNOWN_APKS = {
            "postern":     "com.tunnelworkshop.postern",
            "drony":       "org.sandrop.webscarab",
            "proxydroid":  "org.proxydroid",
            "v2rayng":     "com.v2ray.ang",
            "shadowsocks": "com.github.shadowsocks",
            "lexa":        "com.lexa.fakegps",
            "fakegps":     "com.lexa.fakegps",
        }
        for kw, pkg in KNOWN_APKS.items():
            if kw in fname_lower:
                return pkg

        # Strategy 3: aapt
        try:
            out = subprocess.check_output(
                f'aapt dump badging "{apk_path}"',
                shell=True, stderr=subprocess.STDOUT, timeout=10
            ).decode('utf-8', errors='ignore')
            for line in out.splitlines():
                if line.startswith("package:"):
                    parts = line.split("name='")
                    if len(parts) > 1:
                        return parts[1].split("'")[0]
        except Exception:
            pass
        return None

    @staticmethod
    def grant_permissions(serial, package):
        """Grant all common permissions to a package to avoid popup delays."""
        perms = [
            "android.permission.CAMERA",
            "android.permission.RECORD_AUDIO",
            "android.permission.ACCESS_FINE_LOCATION",
            "android.permission.ACCESS_COARSE_LOCATION",
            "android.permission.READ_EXTERNAL_STORAGE",
            "android.permission.WRITE_EXTERNAL_STORAGE"
        ]
        for p in perms:
            ADB.run(serial, f"shell pm grant {package} {p}")
        return True

    @staticmethod
    def clear_google_services(serial):
        """Clear cache/data of Google Play Services and Store to reset fingerprinting."""
        ADB.run(serial, "shell am force-stop com.google.android.gms")
        ADB.run(serial, "shell am force-stop com.android.vending")
        ADB.run(serial, "shell pm clear com.google.android.gms")
        ADB.run(serial, "shell pm clear com.android.vending")
        return True

    @staticmethod
    def sync_timezone(serial, ip=None):
        """Sync Android timezone with the location of the given IP or current public IP."""
        import requests
        try:
            if not ip:
                ip = RealPhone.check_ip(serial)
            if not ip or ip == "N/A":
                return False
            # Fetch timezone from ip-api
            res = requests.get(f"http://ip-api.com/json/{ip}?fields=timezone", timeout=5)
            data = res.json()
            tz = data.get("timezone", "")
            if tz:
                # Set timezone on Android using setprop
                ADB.run(serial, f"shell setprop persist.sys.timezone {tz}")
                # Sometimes needs broadcast to update UI immediately
                ADB.run(serial, f"shell am broadcast -a android.intent.action.TIMEZONE_CHANGED --es time-zone {tz}")
                return tz
        except Exception as e:
            print(f"[{serial}] Sync Timezone Error: {e}")
        return False
