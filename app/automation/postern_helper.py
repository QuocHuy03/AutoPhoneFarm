"""
Postern proxy app automation helper.
Auto config proxy + enable VPN trên app Postern (com.tunnelworkshop.postern)
qua uiautomator2.

Postern UI flow:
  1. Open app → Main screen
  2. Mở menu drawer (hamburger top-left)
  3. Tap "Proxy List" / "Proxy"
  4. Tap nút + (FAB) để add proxy mới
  5. Fill form: Title, Type (HTTP/SOCKS5), Server, Port, User, Password
  6. Save (✓ icon hoặc menu "Save")
  7. Mở menu → "Rules" → tạo rule mặc định dùng proxy này
  8. Về Home → Toggle VPN switch để bật
"""
import time
import uiautomator2 as u2

POSTERN_PKG = "com.tunnelworkshop.postern"
POSTERN_ACTIVITY = f"{POSTERN_PKG}/.activity.MainActivity"


def _click_text(d, texts, timeout=3):
    """Try clicking element by text/textContains. Returns True if clicked."""
    if isinstance(texts, str):
        texts = [texts]
    for txt in texts:
        try:
            el = d(text=txt)
            if el.wait(timeout=timeout):
                el.click()
                return True
        except Exception:
            pass
        try:
            el = d(textContains=txt)
            if el.wait(timeout=0.5):
                el.click()
                return True
        except Exception:
            pass
    return False


def _set_edit_text(d, index, value):
    """Set text vào EditText thứ `index` (0-based) trong màn hình hiện tại."""
    try:
        edits = d(className="android.widget.EditText")
        if edits.exists and len(edits) > index:
            edits[index].clear_text()
            time.sleep(0.2)
            edits[index].set_text(str(value))
            return True
    except Exception as e:
        print(f"[Postern] _set_edit_text({index}) err: {e}")
    return False


def parse_proxy(proxy_str):
    """
    Parse 'host:port' or 'host:port:user:pass' → (host, port, user, pass)
    user/pass có thể rỗng.
    """
    parts = proxy_str.split(":")
    host = parts[0] if len(parts) > 0 else ""
    port = parts[1] if len(parts) > 1 else ""
    user = parts[2] if len(parts) > 2 else ""
    pwd  = parts[3] if len(parts) > 3 else ""
    return host, port, user, pwd


def is_postern_installed(d):
    """Check Postern đã cài chưa."""
    try:
        pkgs = d.app_list()
        return POSTERN_PKG in pkgs
    except Exception:
        try:
            info = d.app_info(POSTERN_PKG)
            return bool(info)
        except Exception:
            return False


def stop_postern(d):
    """Force stop Postern."""
    try:
        d.app_stop(POSTERN_PKG)
        time.sleep(0.5)
    except Exception:
        pass


def _dismiss_first_launch(d, rounds=3):
    """
    Dismiss popup khi lần đầu mở Postern:
      - Privacy policy / User agreement ('Agree', 'Accept', 'Đồng ý', '同意')
      - Welcome screen
      - Android 13+ notification permission
      - 'Cannot request permission' dialog
    """
    AGREE_TEXTS = [
        "Agree", "AGREE", "I Agree", "Accept", "ACCEPT", "Accept and continue",
        "Đồng ý", "Chấp nhận", "Tôi đồng ý",
        "同意", "接受", "允许",
        "OK", "Ok", "Continue", "Got it", "Tiếp tục",
        "Allow", "ALLOW", "Cho phép",
    ]
    DENY_NOTIF_TEXTS = [
        "Don't allow", "Không cho phép", "Deny", "Từ chối",
    ]
    for _ in range(rounds):
        clicked = False
        # Notification permission Android 13+ → deny
        for txt in DENY_NOTIF_TEXTS:
            try:
                el = d(text=txt)
                if el.wait(timeout=0.4):
                    el.click()
                    clicked = True
                    time.sleep(0.5)
            except Exception:
                pass
        # Agree / accept / continue popups
        for txt in AGREE_TEXTS:
            try:
                el = d(text=txt)
                if el.wait(timeout=0.4):
                    el.click()
                    clicked = True
                    time.sleep(0.5)
                    break
            except Exception:
                pass
        if not clicked:
            break


def open_postern(d):
    """Mở Postern app, dismiss first-launch popup, return True nếu mở OK."""
    try:
        d.app_start(POSTERN_PKG, activity=".activity.MainActivity", stop=True)
    except Exception:
        try:
            d.shell(f"am start -n {POSTERN_ACTIVITY}")
        except Exception as e:
            print(f"[Postern] Cannot start: {e}")
            return False

    # Chờ app load xong (real phone có thể chậm hơn emulator)
    time.sleep(3)

    # Dismiss privacy/agreement/welcome nếu có
    _dismiss_first_launch(d, rounds=3)
    time.sleep(0.8)

    # Verify Postern đã ở foreground
    try:
        cur = d.app_current()
        pkg = cur.get("package", "") if isinstance(cur, dict) else ""
        if pkg and POSTERN_PKG not in pkg:
            print(f"[Postern] open_postern: foreground='{pkg}' (expected {POSTERN_PKG})")
    except Exception:
        pass

    # Dump UI state sau khi mở → giúp debug nếu drawer/proxy list fail
    _dump_visible(d, "after_open")
    return True


def _dump_visible(d, tag=""):
    """In ra toàn bộ text/content-desc đang hiển thị — dùng để debug khi fail."""
    try:
        print(f"[Postern][DUMP {tag}] --- visible elements ---")
        for el in d.xpath("//*").all():
            try:
                attrs = el.attrib or {}
                txt = attrs.get("text", "").strip()
                desc = attrs.get("content-desc", "").strip()
                rid = attrs.get("resource-id", "").strip()
                if txt or desc:
                    print(f"  text='{txt}' desc='{desc}' id='{rid}'")
            except Exception:
                pass
        print(f"[Postern][DUMP {tag}] --- end ---")
    except Exception as e:
        print(f"[Postern][DUMP {tag}] err: {e}")


def open_drawer(d):
    """Mở side menu (drawer) của Postern — thử nhiều cách, retry 2 lần."""
    for attempt in range(2):
        # 1. Click hamburger button theo content-desc
        try:
            btn = d(description="Open navigation drawer")
            if btn.exists:
                btn.click()
                time.sleep(1.0)
                return True
        except Exception:
            pass
        try:
            btn = d(descriptionContains="navigation")
            if btn.exists:
                btn.click()
                time.sleep(1.0)
                return True
        except Exception:
            pass
        # 2. Tap góc trên trái (toolbar hamburger thường ở (0..100, 80..160))
        try:
            d.click(60, 110)
            time.sleep(1.0)
            # Check drawer đã mở chưa: tìm 1 menu item typical
            for probe in ["Home", "Proxy", "Rules", "Setting", "About",
                          "代理", "规则", "设置", "首页"]:
                try:
                    if d(textContains=probe).exists:
                        return True
                except Exception:
                    pass
        except Exception:
            pass
        # 3. Swipe từ mép trái vô
        try:
            w, h = d.window_size()
            d.swipe(5, h // 2, int(w * 0.7), h // 2, duration=0.25)
            time.sleep(1.0)
            for probe in ["Home", "Proxy", "Rules", "Setting", "About",
                          "代理", "规则", "设置", "首页"]:
                try:
                    if d(textContains=probe).exists:
                        return True
                except Exception:
                    pass
        except Exception:
            pass
        time.sleep(0.5)
    return False


def goto_proxy_list(d):
    """Vào màn hình Proxy List — thử nhiều label + dump UI nếu fail."""
    if not open_drawer(d):
        print("[Postern] open_drawer() fail")
        _dump_visible(d, "drawer_fail")
        return False

    labels = [
        "Proxy List", "Proxy list", "PROXY LIST",
        "Proxies", "Proxy", "Proxy Server", "Proxy server",
        "代理列表", "代理",
    ]
    if _click_text(d, labels, timeout=2):
        time.sleep(0.8)
        return True

    print(f"[Postern] goto_proxy_list: không thấy label nào trong {labels}")
    _dump_visible(d, "proxy_list_fail")
    return False


def goto_rules(d):
    """Vào màn hình Rules."""
    if not open_drawer(d):
        return False
    labels = [
        "Rules", "Rule", "Rule List", "RULES",
        "规则列表", "规则",
    ]
    return _click_text(d, labels, timeout=2)


def goto_home(d):
    """Về màn hình Home."""
    if not open_drawer(d):
        return False
    return _click_text(d, ["Home", "HOME", "首页", "主页"], timeout=2)


def add_proxy(d, proxy_str, proxy_type="http", title=None):
    """
    Add 1 proxy mới vào Postern.
    proxy_str: 'host:port' hoặc 'host:port:user:pass'
    proxy_type: 'http' | 'https' | 'socks4' | 'socks5'
    """
    host, port, user, pwd = parse_proxy(proxy_str)
    if not host or not port:
        print(f"[Postern] Invalid proxy: {proxy_str}")
        return False

    if not title:
        title = f"{proxy_type.upper()}_{host}_{port}"

    if not goto_proxy_list(d):
        print("[Postern] Không vào được Proxy List")
        return False
    time.sleep(1)

    # Bấm nút + (FloatingActionButton) để add proxy mới
    try:
        fab = d(descriptionContains="add", className="android.widget.ImageButton")
        if not fab.exists:
            fab = d(resourceIdMatches=".*fab.*")
        if not fab.exists:
            # FAB thường nằm góc dưới phải - click theo tọa độ
            w, h = d.window_size()
            d.click(int(w * 0.88), int(h * 0.88))
        else:
            fab.click()
        time.sleep(1.2)
    except Exception as e:
        print(f"[Postern] Click FAB err: {e}")

    # Fill form: thử fill theo label trước, fallback theo index EditText
    # Form Postern thường có 6 field: Title, Server, Port, User, Pwd (Type là spinner)

    filled_count = 0

    # Title (EditText 0)
    if _set_edit_text(d, 0, title):
        filled_count += 1

    # Type spinner: chọn HTTP/HTTPS/SOCKS4/SOCKS5
    type_label_map = {
        "http":   ["HTTP", "HTTP Proxy"],
        "https":  ["HTTPS", "HTTPS Proxy"],
        "socks4": ["SOCKS4", "Socks4", "SOCKS 4"],
        "socks5": ["SOCKS5", "Socks5", "SOCKS 5"],
    }
    try:
        spinner = d(className="android.widget.Spinner")
        if spinner.exists:
            spinner.click()
            time.sleep(0.8)
            _click_text(d, type_label_map.get(proxy_type, ["HTTP"]), timeout=2)
            time.sleep(0.5)
    except Exception as e:
        print(f"[Postern] Spinner err: {e}")

    # Server (EditText 1) - sau khi spinner đóng lại
    if _set_edit_text(d, 1, host):
        filled_count += 1

    # Port (EditText 2)
    if _set_edit_text(d, 2, port):
        filled_count += 1

    # User (EditText 3) - nếu có
    if user and _set_edit_text(d, 3, user):
        filled_count += 1

    # Password (EditText 4) - nếu có
    if pwd and _set_edit_text(d, 4, pwd):
        filled_count += 1

    print(f"[Postern] Filled {filled_count} fields cho proxy {host}:{port}")

    # Save: tìm icon ✓ hoặc menu "Save"
    saved = False
    for txt in ["Save", "SAVE", "保存", "確認", "OK"]:
        if _click_text(d, txt, timeout=1):
            saved = True
            break
    if not saved:
        # Save icon thường ở action bar (top right)
        try:
            check = d(description="Save") if d(description="Save").exists else d(descriptionContains="Save")
            if check.exists:
                check.click()
                saved = True
        except Exception:
            pass
    if not saved:
        # Fallback: click menu (3 chấm) → Save
        try:
            d(description="More options").click()
            time.sleep(0.5)
            _click_text(d, ["Save", "保存"], timeout=2)
            saved = True
        except Exception:
            pass

    time.sleep(1.5)
    return saved or filled_count >= 3


def add_default_rule(d, proxy_title=None):
    """Thêm rule mặc định: tất cả traffic đi qua proxy."""
    if not goto_rules(d):
        return False
    time.sleep(1)

    # Bấm + add rule
    try:
        w, h = d.window_size()
        d.click(int(w * 0.88), int(h * 0.88))
        time.sleep(1)
    except Exception:
        pass

    # Thường form rule: chọn type "final" + chọn proxy
    _click_text(d, ["final", "FINAL", "Final"], timeout=2)
    time.sleep(0.5)

    # Chọn proxy vừa thêm (nếu có dropdown)
    try:
        spinner = d(className="android.widget.Spinner")
        if spinner.exists:
            spinner.click()
            time.sleep(0.5)
            if proxy_title:
                _click_text(d, proxy_title, timeout=2)
            else:
                # Chọn item đầu tiên trong list
                items = d(className="android.widget.TextView")
                if items.exists and len(items) > 0:
                    items[0].click()
            time.sleep(0.5)
    except Exception:
        pass

    # Save
    for txt in ["Save", "保存", "OK"]:
        if _click_text(d, txt, timeout=1):
            break
    time.sleep(1)
    return True


def enable_vpn(d):
    """Bật VPN switch trên màn hình Home."""
    goto_home(d)
    time.sleep(1)

    # Toggle switch / button
    try:
        sw = d(className="android.widget.Switch")
        if sw.exists and not sw.info.get("checked", False):
            sw.click()
            time.sleep(1)
    except Exception:
        pass

    # Một số version có button "Start" / "Connect"
    _click_text(d, ["Start", "Connect", "开启", "Bắt đầu"], timeout=1)

    # Accept VPN permission dialog (Android system)
    time.sleep(1.5)
    for txt in ["OK", "Allow", "Cho phép", "Đồng ý", "ALLOW"]:
        if _click_text(d, txt, timeout=1):
            print(f"[Postern] Granted VPN permission via '{txt}'")
            break
    time.sleep(1)
    return True


def smart_set_proxy(serial, proxy_str, proxy_type="http", status_callback=None):
    """
    Smart set proxy: ưu tiên Postern (auth chuẩn), fallback system settings.
    serial: ADB serial
    proxy_str: 'host:port' hoặc 'host:port:user:pass'
    proxy_type: 'http' | 'https' | 'socks4' | 'socks5'
    status_callback: function(msg) để update status (optional)

    Trả về tuple (success: bool, method: str)
      method: 'postern' | 'system' | 'failed'
    """
    from utils.cb_helper import RealPhone

    def _status(msg):
        if status_callback:
            try:
                status_callback(msg)
            except Exception:
                pass

    # BẮT BUỘC Postern cho mọi proxy — không fallback system (Chrome sẽ bắt auth)
    try:
        d = u2.connect(serial)
    except Exception as e:
        _status("u2 connect fail - khong setup duoc Postern")
        print(f"[{serial}] u2 connect err: {e} -> fail, bat buoc Postern")
        return False, "u2_fail"

    if not is_postern_installed(d):
        _status("Chua cai Postern - bat buoc cai app nay")
        print(f"[{serial}] Postern chua cai -> fail. "
              f"Bat buoc cai Postern (com.tunnelworkshop.postern) de route proxy.")
        return False, "no_postern"

    _status(f"Setup Postern [{proxy_type.upper()}]...")
    try:
        ok = setup_postern_proxy(d, proxy_str, proxy_type)
        if ok:
            return True, "postern"
    except Exception as e:
        print(f"[{serial}] Postern setup err: {e}")

    _status("Postern setup fail")
    print(f"[{serial}] Postern setup fail -> khong fallback system")
    return False, "postern_failed"


def setup_postern_proxy(d, proxy_str, proxy_type="http", clear_old=True):
    """
    Full flow: mở Postern → xóa proxy cũ (nếu có) → add proxy mới
    → set rule → bật VPN.
    Trả về True nếu thành công.
    """
    if not is_postern_installed(d):
        print("[Postern] App chưa được cài!")
        return False

    if not open_postern(d):
        return False

    # Xóa cấu hình cũ (clear data) nếu cần - reset hoàn toàn để tránh trùng
    # Không clear data ở đây vì sẽ mất VPN permission, chỉ delete proxy/rule cũ qua UI

    # Add proxy
    title = f"{proxy_type.upper()}_{int(time.time())}"
    if not add_proxy(d, proxy_str, proxy_type, title=title):
        print("[Postern] Add proxy thất bại")
        return False

    # Add default rule
    add_default_rule(d, proxy_title=title)

    # Enable VPN
    enable_vpn(d)

    return True
