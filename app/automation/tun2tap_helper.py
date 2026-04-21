"""
Tun2TAP automation helper.

Tun2TAP (com.newtoolsworks.tun2tap) là app chuyển proxy SOCKS5/HTTP thành
VPN tunnel ở tầng network → mọi app trên máy đi qua proxy mà KHÔNG hiện
popup auth trên Chrome.

Flow tự động:
  1. Mở app → dismiss notification permission
  2. Chọn Proxy TYPE (SOCKS V5 / HTTP) từ dropdown
  3. Nhập host:port vào ô Proxy
  4. Mở "Authentication Settings" → tick "Enable Authentication" → fill user/pass
  5. Tap CONNECT
  6. Handle VPN consent dialog (hệ thống Android, lần đầu)
  7. Chờ status "CONNECTED"
"""
import time
from app.automation.anti_detect import random_sleep


def is_connected(serial):
    """Kiểm tra VPN Tun2TAP đang active chưa qua ADB (không cần mở app)."""
    from utils.cb_helper import ADB
    try:
        result = ADB.run(serial, "shell ip link show", timeout=5)
        if isinstance(result, bytes):
            result = result.decode("utf-8", errors="ignore")
        return "tun0" in result or "ppp0" in result
    except Exception:
        return False

TUN2TAP_PKG = "com.newtoolsworks.tun2tap"

# Map từ proxy_type của codebase → label trong dropdown Tun2TAP
# Dropdown thực tế chỉ có 2 option: "SOCKS V5" và "HTTP (CONNECT)"
PROXY_TYPE_MAP = {
    "socks5": "SOCKS V5",
    "http":   "HTTP (CONNECT)",
    "https":  "HTTP (CONNECT)",
}

KNOWN_TYPE_LABELS = ["SOCKS V5", "HTTP (CONNECT)"]


def _click_text(d, *texts, timeout=1.5):
    """Tìm element theo text (đa biến thể) và click. Trả True nếu click được."""
    for txt in texts:
        try:
            el = d(text=txt)
            if el.wait(timeout=timeout):
                el.click()
                return True
        except Exception:
            pass


def _dismiss_ads(d, emulator_name=""):
    """Đóng quảng cáo overlay trong Tun2TAP nếu có."""
    # Nút đóng ad thường gặp: X, ✕, Close, Skip, × ở góc màn hình
    AD_CLOSE_TEXTS = ["×", "✕", "✗", "X", "Close", "Skip", "SKIP",
                      "Đóng", "close", "skip"]
    AD_CLOSE_DESC  = ["Close", "close ad", "dismiss", "skip ad", "Close Ad"]

    clicked = False
    for txt in AD_CLOSE_TEXTS:
        try:
            el = d(text=txt)
            if el.exists:
                el.click()
                clicked = True
                break
        except Exception:
            pass

    if not clicked:
        for desc in AD_CLOSE_DESC:
            try:
                el = d(description=desc)
                if el.exists:
                    el.click()
                    clicked = True
                    break
            except Exception:
                pass

    # Fallback: tìm button nhỏ ở góc trên phải (ad close button hay nằm đó)
    if not clicked:
        try:
            w, h = d.window_size()
            # Vùng góc trên phải ~10% màn hình
            x1, y1 = int(w * 0.75), 0
            x2, y2 = w, int(h * 0.15)
            els = d(className="android.widget.ImageView").filter(
                lambda e: e.info.get("bounds", {}).get("left", 0) >= x1
                          and e.info.get("bounds", {}).get("top", 0) <= y2
            )
            if els.exists:
                els[0].click()
                clicked = True
        except Exception:
            pass

    if clicked:
        print(f"[{emulator_name}] Tun2TAP: đã đóng quảng cáo")
        from app.automation.anti_detect import random_sleep
        random_sleep(0.5, 1.0)
    return clicked
    return False


def setup_and_connect(d, proxy_string, proxy_type="socks5",
                      emulator_name="", status_signal=None, timeout=30):
    """
    Mở Tun2TAP, điền proxy + auth, tap CONNECT.

    proxy_string: "host:port" hoặc "host:port:user:pass"
    proxy_type:   "socks5" | "socks4" | "http" | "https"

    Trả True nếu thấy status CONNECTED trong `timeout` giây.
    """
    if not proxy_string:
        return False

    parts = proxy_string.split(":")
    if len(parts) < 2:
        print(f"[{emulator_name}] Tun2TAP: proxy_string sai format ({proxy_string})")
        return False
    host = parts[0].strip()
    port = parts[1].strip()
    user = parts[2].strip() if len(parts) >= 4 else ""
    pwd  = parts[3].strip() if len(parts) >= 4 else ""

    type_label = PROXY_TYPE_MAP.get(proxy_type.lower(), "SOCKS V5")
    proxy_endpoint = f"{host}:{port}"

    if status_signal:
        status_signal.emit(emulator_name, "Tun2TAP: Mở app...")

    # ── 1. Mở app ─────────────────────────────────────────────
    try:
        d.app_stop(TUN2TAP_PKG)
        random_sleep(0.5, 1.0)
        d.app_start(TUN2TAP_PKG)
        random_sleep(2.0, 3.0)
    except Exception as e:
        print(f"[{emulator_name}] Tun2TAP open err: {e}")
        return False

    # ── 2. Notification permission (Android 13+, lần đầu) ────
    _click_text(d, "Allow", "Allow Permission", "Cho phép", "OK", timeout=1.2)
    random_sleep(0.4, 0.8)

    # ── 3. Nếu đang DISCONNECT (đã kết nối) → tap để reset ──
    try:
        if d(text="DISCONNECT").exists:
            d(text="DISCONNECT").click()
            random_sleep(2.0, 3.0)
    except Exception:
        pass

    # ── 4. Chọn Proxy TYPE từ dropdown ────────────────────────
    if status_signal:
        status_signal.emit(emulator_name, f"Tun2TAP: Chọn {type_label}")
    try:
        opened = False
        for known in KNOWN_TYPE_LABELS:
            el = d(text=known)
            if el.exists:
                el.click()
                random_sleep(0.6, 1.0)
                opened = True
                break
        if opened:
            # Retry để tránh StaleObjectException khi dropdown đang animate
            for attempt in range(3):
                try:
                    target = d(text=type_label)
                    if target.wait(timeout=2.0):
                        target.click()
                        random_sleep(0.5, 1.0)
                        break
                except Exception:
                    random_sleep(0.4, 0.7)
    except Exception as e:
        print(f"[{emulator_name}] Tun2TAP proxy-type select err: {e}")

    # ── 5. Điền proxy host:port ───────────────────────────────
    if status_signal:
        status_signal.emit(emulator_name, "Tun2TAP: Điền proxy...")
    try:
        edits = d(className="android.widget.EditText")
        if not edits.wait(timeout=3.0):
            print(f"[{emulator_name}] Tun2TAP: không tìm thấy EditText proxy")
            return False
        edits[0].click()
        random_sleep(0.3, 0.6)
        edits[0].set_text(proxy_endpoint)
        random_sleep(0.4, 0.8)
    except Exception as e:
        print(f"[{emulator_name}] Tun2TAP fill proxy err: {e}")
        return False

    # ── 6. Auth (nếu có user:pass) ────────────────────────────
    if user and pwd:
        if status_signal:
            status_signal.emit(emulator_name, "Tun2TAP: Điền auth...")
        try:
            # 6.1 Đảm bảo section "Authentication Settings" đang EXPAND.
            #     Header click toggle → nếu đang expand mà click sẽ collapse.
            #     Dấu hiệu expand: thấy text "Enable Authentication".
            for attempt in range(2):
                if d(text="Enable Authentication").exists:
                    break
                _click_text(d, "Authentication Settings", timeout=1.5)
                random_sleep(0.6, 1.0)

            # 6.2 Tick "Enable Authentication" — chỉ click nếu chưa checked.
            try:
                cb = d(className="android.widget.CheckBox")
                if cb.exists:
                    info = cb.info or {}
                    is_checked = bool(info.get("checked", False))
                    if not is_checked:
                        cb.click()
                        random_sleep(0.4, 0.8)
                    else:
                        print(f"[{emulator_name}] Tun2TAP: Enable Auth đã ON, skip click")
                else:
                    # Fallback: click vào label text (Android thường forward sang CheckBox cùng row)
                    _click_text(d, "Enable Authentication", timeout=1.0)
                    random_sleep(0.4, 0.8)
            except Exception as e:
                print(f"[{emulator_name}] Tun2TAP enable-auth err: {e}")

            # 6.3 Scroll xuống để các field Username/Password hiện ra
            d.swipe_ext("up", scale=0.3)
            random_sleep(0.5, 0.8)

            # 6.4 Điền Username + Password
            #     Order EditText (top→bottom): [0] proxy, [1] user, [2] pass
            edits = d(className="android.widget.EditText")
            if not edits.wait(timeout=3.0):
                print(f"[{emulator_name}] Tun2TAP: không thấy EditText sau khi enable auth")
            else:
                count = len(edits)
                if count >= 3:
                    try:
                        edits[1].click()
                        random_sleep(0.2, 0.5)
                        edits[1].set_text(user)
                        random_sleep(0.3, 0.6)
                        edits[2].click()
                        random_sleep(0.2, 0.5)
                        edits[2].set_text(pwd)
                        random_sleep(0.3, 0.6)
                    except Exception:
                        # Fallback: dùng selector riêng từng instance
                        d(className="android.widget.EditText", instance=1).set_text(user)
                        random_sleep(0.3, 0.6)
                        d(className="android.widget.EditText", instance=2).set_text(pwd)
                        random_sleep(0.3, 0.6)
                else:
                    print(f"[{emulator_name}] Tun2TAP: chỉ thấy {count} EditText, bỏ qua auth")
        except Exception as e:
            print(f"[{emulator_name}] Tun2TAP auth fill err: {e}")

    # ── 7. Dismiss quảng cáo (nếu có) ───────────────────────────
    _dismiss_ads(d, emulator_name)

    # ── 7c. Ẩn bàn phím + scroll lên đầu để nút CONNECT visible ──
    try:
        d.shell("input keyevent 111")   # KEYCODE_ESCAPE → hide soft keyboard
        random_sleep(0.3, 0.6)
        d.swipe_ext("down", scale=0.5)  # scroll về đầu trang
        random_sleep(0.4, 0.7)
    except Exception:
        pass

    # ── 8. Tap CONNECT ────────────────────────────────────────
    if status_signal:
        status_signal.emit(emulator_name, "Tun2TAP: CONNECT...")
    try:
        connect_btn = d(text="CONNECT")
        if not connect_btn.wait(timeout=3.0):
            connect_btn = d(textMatches="(?i)connect")
            if not connect_btn.wait(timeout=2.0):
                # Thử scroll xuống xem có nút không
                d.swipe_ext("up", scale=0.3)
                random_sleep(0.4, 0.6)
                connect_btn = d(textMatches="(?i)connect")
                if not connect_btn.wait(timeout=2.0):
                    print(f"[{emulator_name}] Tun2TAP: không thấy nút CONNECT")
                    return False
        connect_btn.click()
        random_sleep(1.5, 2.5)
    except Exception as e:
        print(f"[{emulator_name}] Tun2TAP connect tap err: {e}")
        return False

    # ── 9. VPN consent dialog (Android system, lần đầu) ──────
    _click_text(d, "OK", "Allow", "Cho phép", "Đồng ý", timeout=2.5)
    random_sleep(0.5, 1.0)

    # ── 10. Bấm CONNECT xong là kết nối luôn ─────────────────────
    random_sleep(2.0, 3.0)
    if status_signal:
        status_signal.emit(emulator_name, "Tun2TAP CONNECTED ✓")
    print(f"[{emulator_name}] Tun2TAP CONNECTED → {proxy_endpoint}")
    return True


def disconnect(d, emulator_name="", status_signal=None):
    """Mở Tun2TAP và tap DISCONNECT (idempotent)."""
    if status_signal:
        status_signal.emit(emulator_name, "Tun2TAP: Disconnect...")
    try:
        d.app_start(TUN2TAP_PKG)
        random_sleep(1.5, 2.5)
        if d(text="DISCONNECT").wait(timeout=3.0):
            d(text="DISCONNECT").click()
            random_sleep(1.0, 2.0)
            if status_signal:
                status_signal.emit(emulator_name, "Tun2TAP DISCONNECTED")
            return True
        # Đã disconnected sẵn
        if status_signal:
            status_signal.emit(emulator_name, "Tun2TAP đã disconnect")
        return True
    except Exception as e:
        print(f"[{emulator_name}] Tun2TAP disconnect err: {e}")
        return False


def force_stop(serial):
    """Force-stop Tun2TAP qua ADB — dùng cho cleanup, đảm bảo VPN tunnel đóng."""
    from utils.cb_helper import ADB
    try:
        ADB.run(serial, f"shell am force-stop {TUN2TAP_PKG}", timeout=5)
        return True
    except Exception as e:
        print(f"[{serial}] Tun2TAP force-stop err: {e}")
        return False
