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
    def reset_3g(serial, wait_seconds=8):
        """
        Toggle mobile data off → on to force new IP assignment.
        Requires Android 7+ (svc data enable/disable).
        """
        ADB.run(serial, "shell svc data disable")
        time.sleep(2)
        ADB.run(serial, "shell svc data enable")
        time.sleep(wait_seconds)  # wait for new IP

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
    def change_proxy(serial, proxy):
        """
        Set HTTP proxy on device.
        proxy format: 'host:port'
        """
        ADB.run(serial, f"shell settings put global http_proxy {proxy}")
        if ":" in proxy:
            host, port = proxy.split(":", 1)
            ADB.run(serial, f"shell settings put global global_http_proxy_host {host}")
            ADB.run(serial, f"shell settings put global global_http_proxy_port {port}")
        ADB.run(serial, "shell am broadcast -a android.intent.action.PROXY_CHANGE")

    @staticmethod
    def remove_proxy(serial):
        """Remove HTTP proxy settings from device."""
        ADB.run(serial, "shell settings put global http_proxy :0")
        ADB.run(serial, "shell settings delete global global_http_proxy_host")
        ADB.run(serial, "shell settings delete global global_http_proxy_port")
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
    def send_text_vn(serial, text):
        """Send Vietnamese text via AdbIME broadcast."""
        encoded = str(base64.b64encode(text.encode('utf-8')))[2:-1]
        ADB.run(serial, "shell ime set com.android.adbkeyboard/.AdbIME")
        ADB.run(serial, f"shell am broadcast -a ADB_INPUT_B64 --es msg {encoded}")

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
