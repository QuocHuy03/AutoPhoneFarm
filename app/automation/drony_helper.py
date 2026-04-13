"""
Drony proxy app automation helper.
Auto config HTTP/SOCKS proxy (có auth) trên app Drony (org.sandroproxy.drony)
qua uiautomator2 — thay thế Postern.

Drony UI flow (stock):
  1. Open app → Main screen (tabs: Log | Settings ở dưới cùng)
  2. Switch qua tab "Settings" → danh sách Network settings
  3. Tap network entry đầu tiên (thường là current Wifi hoặc "not-in-list")
  4. "Settings network" detail:
       - Proxy type: Manual (spinner)
       - Hostname: <host>
       - Port: <port>
       - Authentication: Basic (nếu có user/pass)
       - Username / Password
  5. Back (tự save)
  6. Về tab Log → toggle switch ở action bar để bật
"""
import time
import uiautomator2 as u2

DRONY_PKG = "org.sandroproxy.drony"
DRONY_ACTIVITY = f"{DRONY_PKG}/org.sandroproxy.drony.MainActivity"


def parse_proxy(proxy_str):
    parts = proxy_str.split(":")
    host = parts[0] if len(parts) > 0 else ""
    port = parts[1] if len(parts) > 1 else ""
    user = parts[2] if len(parts) > 2 else ""
    pwd  = parts[3] if len(parts) > 3 else ""
    return host, port, user, pwd


def is_drony_installed(d):
    try:
        pkgs = d.app_list()
        return DRONY_PKG in pkgs
    except Exception:
        try:
            return bool(d.app_info(DRONY_PKG))
        except Exception:
            return False


def _dump_visible(d, tag=""):
    """Dump toàn bộ text/content-desc/resource-id hiện trên màn — debug."""
    try:
        print(f"[Drony][DUMP {tag}] --- visible ---")
        for el in d.xpath("//*").all():
            try:
                attrs = el.attrib or {}
                txt  = attrs.get("text", "").strip()
                desc = attrs.get("content-desc", "").strip()
                rid  = attrs.get("resource-id", "").strip()
                cls  = attrs.get("class", "").strip()
                if txt or desc or (rid and "/" in rid):
                    print(f"  [{cls}] text='{txt}' desc='{desc}' id='{rid}'")
            except Exception:
                pass
        print(f"[Drony][DUMP {tag}] --- end ---")
    except Exception as e:
        print(f"[Drony][DUMP {tag}] err: {e}")


def _click_text(d, texts, timeout=2):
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


def _set_edit(d, index, value):
    """Set text vào EditText thứ `index` (0-based) hiện trên màn hình."""
    try:
        edits = d(className="android.widget.EditText")
        if edits.exists and len(edits) > index:
            edits[index].clear_text()
            time.sleep(0.2)
            edits[index].set_text(str(value))
            return True
    except Exception as e:
        print(f"[Drony] _set_edit({index}) err: {e}")
    return False


def _dismiss_first_launch(d, rounds=3):
    """Dismiss Privacy/Agreement/Notification popup lần đầu chạy Drony."""
    DENY_NOTIF = ["Don't allow", "Không cho phép", "Deny", "Từ chối"]
    AGREE = [
        "Agree", "AGREE", "I Agree", "Accept", "ACCEPT", "OK", "Ok",
        "Continue", "Got it", "Yes", "Allow", "ALLOW",
        "Đồng ý", "Chấp nhận", "Tiếp tục", "Cho phép",
    ]
    for _ in range(rounds):
        clicked = False
        for txt in DENY_NOTIF:
            try:
                el = d(text=txt)
                if el.wait(timeout=0.4):
                    el.click()
                    clicked = True
                    time.sleep(0.5)
            except Exception:
                pass
        for txt in AGREE:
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


def _resolve_main_activity(d):
    """Tìm main activity thực của Drony qua cmd package resolve-activity."""
    try:
        out = d.shell(f"cmd package resolve-activity --brief {DRONY_PKG}")
        txt = out.output if hasattr(out, "output") else str(out)
        for line in txt.splitlines():
            line = line.strip()
            if "/" in line and DRONY_PKG in line:
                return line
    except Exception as e:
        print(f"[Drony] resolve-activity err: {e}")
    return None


def _current_focus(d):
    """Lấy package đang focus thật sự qua dumpsys window mCurrentFocus."""
    try:
        out = d.shell("dumpsys window windows")
        txt = out.output if hasattr(out, "output") else str(out)
        for line in txt.splitlines():
            line = line.strip()
            if "mCurrentFocus" in line or "mFocusedApp" in line:
                return line
    except Exception:
        pass
    return ""


def _is_drony_foreground(d):
    """Check Drony thực sự ở foreground (mCurrentFocus)."""
    return DRONY_PKG in _current_focus(d)


def _is_drony_ui_visible(d):
    """Check có element đặc trưng của Drony UI trên màn."""
    try:
        if d(resourceId=f"{DRONY_PKG}:id/pager").exists:
            return True
        if d(resourceId=f"{DRONY_PKG}:id/toggleButtonOnOff").exists:
            return True
        if d(resourceId=f"{DRONY_PKG}:id/action_bar").exists:
            return True
    except Exception:
        pass
    return False


def open_drony(d):
    """
    Mở Drony. Đảm bảo:
      - Lexa + các app khác không chiếm foreground (press BACK/HOME + force-stop)
      - Drony thực sự visible (check mCurrentFocus + Drony resource-id)
    """
    # 1. Press BACK vài lần để đóng bất kỳ dialog nào đang mở (vd Lexa Go to location)
    try:
        for _ in range(3):
            d.press("back")
            time.sleep(0.3)
    except Exception:
        pass

    # 2. Press HOME về launcher → chắc chắn không còn dialog app nào
    try:
        d.press("home")
        time.sleep(0.6)
    except Exception:
        pass

    # 3. Force stop Drony + Lexa (Lexa hay chiếm foreground lại do notification)
    for pkg in [DRONY_PKG, "com.lexa.fakegps"]:
        try:
            d.shell(f"am force-stop {pkg}")
        except Exception:
            pass
    time.sleep(1.0)

    # 4. Resolve main activity → am start -n chính xác
    activity = _resolve_main_activity(d)
    print(f"[Drony] resolved activity: {activity}")

    # 5. Launch
    launched_ok = False
    if activity:
        try:
            out = d.shell(f"am start -W -n {activity}")
            txt = out.output if hasattr(out, "output") else str(out)
            if "Error" not in txt:
                launched_ok = True
            print(f"[Drony] am start output: {txt[:200]}")
        except Exception as e:
            print(f"[Drony] am start err: {e}")
    if not launched_ok:
        try:
            d.shell(f"monkey -p {DRONY_PKG} -c android.intent.category.LAUNCHER 1")
            launched_ok = True
        except Exception as e:
            print(f"[Drony] monkey start err: {e}")
    if not launched_ok:
        print("[Drony] Khong launch duoc Drony")
        return False

    # 6. Verify thực sự Drony foreground + UI visible (loop 10s)
    time.sleep(1.5)
    for i in range(20):
        fg = _is_drony_foreground(d)
        ui = _is_drony_ui_visible(d)
        if fg and ui:
            print(f"[Drony] Foreground OK (loop {i})")
            break
        # Nếu Lexa/app khác chiếm foreground → press BACK & retry launch
        if i == 5 or i == 10:
            focus = _current_focus(d)
            print(f"[Drony] Chưa lên foreground (focus='{focus[:120]}'), retry...")
            try:
                d.press("back")
                time.sleep(0.3)
                d.press("home")
                time.sleep(0.5)
                d.shell(f"am force-stop com.lexa.fakegps")
                time.sleep(0.3)
                if activity:
                    d.shell(f"am start -n {activity}")
                else:
                    d.shell(f"monkey -p {DRONY_PKG} -c android.intent.category.LAUNCHER 1")
            except Exception:
                pass
        time.sleep(0.5)
    else:
        print("[Drony] Khong len foreground sau 10s")
        print(f"[Drony] mCurrentFocus: {_current_focus(d)[:200]}")
        _dump_visible(d, "launch_fail")
        return False

    time.sleep(0.8)
    _dismiss_first_launch(d, rounds=3)
    time.sleep(0.8)
    _dump_visible(d, "after_open")
    return True


def stop_drony(d):
    try:
        d.app_stop(DRONY_PKG)
        time.sleep(0.5)
    except Exception:
        pass


def _go_settings_tab(d):
    """
    Switch sang tab Settings.
    Drony dùng ViewPager với PagerTitleStrip (LOG / SETTINGS) — click title
    KHÔNG switch tab, phải swipe ngang trên pager để đổi tab.
    """
    # Verify pager tồn tại
    try:
        pager = d(resourceId=f"{DRONY_PKG}:id/pager")
        if not pager.wait(timeout=3):
            print("[Drony] pager không có")
            return False
    except Exception:
        return False

    # Đã ở Settings tab sẵn?
    try:
        if d(resourceId=f"{DRONY_PKG}:id/scroller_vertical").exists and \
           not d(resourceId=f"{DRONY_PKG}:id/logView").exists:
            return True
    except Exception:
        pass

    # Swipe pager từ phải qua trái để từ LOG → SETTINGS
    try:
        w, h = d.window_size()
        for _ in range(3):
            d.swipe(int(w * 0.85), int(h * 0.5), int(w * 0.15), int(h * 0.5), duration=0.25)
            time.sleep(0.8)
            # Check đã rời logView chưa
            try:
                if not d(resourceId=f"{DRONY_PKG}:id/logView").exists:
                    return True
            except Exception:
                pass
    except Exception as e:
        print(f"[Drony] swipe pager err: {e}")

    return False


def _tap_first_network_entry(d):
    """Tap entry network đầu tiên trong list settings."""
    # ListView item thứ nhất
    try:
        lst = d(className="android.widget.ListView")
        if lst.wait(timeout=2):
            children = lst.child()
            if children.exists:
                children[0].click()
                time.sleep(1.2)
                return True
    except Exception:
        pass
    # RecyclerView fallback
    try:
        rv = d(className="androidx.recyclerview.widget.RecyclerView")
        if rv.wait(timeout=1):
            children = rv.child()
            if children.exists:
                children[0].click()
                time.sleep(1.2)
                return True
    except Exception:
        pass
    # Fallback: tap vào "not-in-list" / first WiFi entry
    for txt in ["not-in-list", "Not in list", "Default", "Mặc định"]:
        try:
            el = d(text=txt)
            if el.wait(timeout=1):
                el.click()
                time.sleep(1.2)
                return True
        except Exception:
            pass
    return False


def _set_proxy_type_manual(d, proxy_type="http"):
    """Chọn Proxy type = Manual (và set kiểu proxy nếu có)."""
    # Drony có dropdown "Proxy type" với options: Direct / Manual / PAC / Auto
    try:
        if _click_text(d, ["Proxy type", "Loại proxy"], timeout=1):
            time.sleep(0.6)
            if _click_text(d, ["Manual", "Thủ công"], timeout=1.5):
                time.sleep(0.6)
                return True
    except Exception:
        pass
    # Fallback: tap spinner đầu tiên
    try:
        sp = d(className="android.widget.Spinner")
        if sp.exists:
            sp[0].click()
            time.sleep(0.6)
            _click_text(d, ["Manual", "Thủ công"], timeout=1.5)
            time.sleep(0.6)
            return True
    except Exception:
        pass
    return False


def set_drony_proxy(d, proxy_str, proxy_type="http"):
    """
    Config Drony với proxy + auth. Return True nếu fill xong & back.
    """
    host, port, user, pwd = parse_proxy(proxy_str)
    if not host or not port:
        print(f"[Drony] Invalid proxy: {proxy_str}")
        return False

    if not _go_settings_tab(d):
        print("[Drony] Không vào được tab Settings")
        _dump_visible(d, "settings_tab_fail")
        return False

    # Dump Settings tab để thấy structure network list
    time.sleep(0.5)
    _dump_visible(d, "settings_tab_ok")

    if not _tap_first_network_entry(d):
        print("[Drony] Không tap được network entry")
        _dump_visible(d, "network_entry_fail")
        return False

    # Dump để biết các field hiện có
    _dump_visible(d, "network_detail")

    # Set proxy type = Manual (trigger hiện field Hostname/Port)
    _set_proxy_type_manual(d, proxy_type)
    time.sleep(0.8)

    # Điền Hostname + Port qua label + EditText kế bên, fallback theo index
    filled = 0

    # Thử theo label trước
    for label in ["Hostname", "Proxy hostname", "Host", "IP Address", "Máy chủ"]:
        try:
            lbl = d(text=label)
            if lbl.exists:
                # EditText kế bên label → fallback EditText đầu tiên
                if _set_edit(d, 0, host):
                    filled += 1
                break
        except Exception:
            pass
    else:
        if _set_edit(d, 0, host):
            filled += 1

    # Port
    for label in ["Port", "Port number", "Cổng"]:
        try:
            lbl = d(text=label)
            if lbl.exists:
                if _set_edit(d, 1, port):
                    filled += 1
                break
        except Exception:
            pass
    else:
        if _set_edit(d, 1, port):
            filled += 1

    # Auth: enable checkbox nếu có user/pass
    if user and pwd:
        for txt in ["Authentication", "Basic auth", "Xác thực"]:
            try:
                el = d(text=txt)
                if el.exists:
                    el.click()
                    time.sleep(0.5)
                    # Pop-up spinner chọn Basic
                    _click_text(d, ["Basic", "BASIC"], timeout=1.5)
                    time.sleep(0.5)
                    break
            except Exception:
                pass
        # Username / Password EditText (idx 2, 3)
        if _set_edit(d, 2, user):
            filled += 1
        if _set_edit(d, 3, pwd):
            filled += 1

    print(f"[Drony] Filled {filled} fields cho {host}:{port}")

    # Back để save (Drony auto save khi back)
    try:
        d.press("back")
        time.sleep(1.0)
    except Exception:
        pass

    return filled >= 2


def enable_drony_vpn(d):
    """Bật toggle OFF → ON (resource-id toggleButtonOnOff)."""
    # Click đúng button toggleButtonOnOff theo resource-id
    try:
        btn = d(resourceId=f"{DRONY_PKG}:id/toggleButtonOnOff")
        if btn.wait(timeout=3):
            txt = ""
            try:
                txt = btn.get_text() or ""
            except Exception:
                pass
            if txt.strip().upper() != "ON":
                btn.click()
                time.sleep(1.2)
                print(f"[Drony] Toggled OFF -> ON (was '{txt}')")
            else:
                print("[Drony] Toggle đã ON sẵn")
    except Exception as e:
        print(f"[Drony] toggle btn err: {e}")

    # Dialog "Send all traffic through Drony?" / VPN permission Android
    time.sleep(1.0)
    for txt in ["OK", "Ok", "Allow", "ALLOW", "Cho phép", "Đồng ý", "Yes"]:
        try:
            el = d(text=txt)
            if el.wait(timeout=1.0):
                el.click()
                print(f"[Drony] Clicked '{txt}' (VPN permission/dialog)")
                time.sleep(1.0)
                break
        except Exception:
            pass
    return True


def setup_drony_proxy(d, proxy_str, proxy_type="http"):
    """Full flow: open → config → enable."""
    if not is_drony_installed(d):
        print("[Drony] App chưa được cài!")
        return False

    if not open_drony(d):
        return False

    if not set_drony_proxy(d, proxy_str, proxy_type):
        print("[Drony] set_drony_proxy fail")
        return False

    enable_drony_vpn(d)
    return True


def smart_set_proxy(serial, proxy_str, proxy_type="http", status_callback=None):
    """
    Interface compatible với postern_helper.smart_set_proxy.
    BẮT BUỘC Drony — không fallback system (vì system proxy không auth được).
    Trả về (success: bool, method: str).
    """
    def _status(msg):
        if status_callback:
            try:
                status_callback(msg)
            except Exception:
                pass

    try:
        d = u2.connect(serial)
    except Exception as e:
        _status("u2 connect fail - khong setup duoc Drony")
        print(f"[{serial}] u2 connect err: {e} -> fail")
        return False, "u2_fail"

    if not is_drony_installed(d):
        _status("Chua cai Drony - bat buoc cai app nay")
        print(f"[{serial}] Drony chua cai ({DRONY_PKG}) -> fail")
        return False, "no_drony"

    _status(f"Setup Drony [{proxy_type.upper()}]...")
    try:
        if setup_drony_proxy(d, proxy_str, proxy_type):
            return True, "drony"
    except Exception as e:
        print(f"[{serial}] Drony setup err: {e}")

    _status("Drony setup fail")
    print(f"[{serial}] Drony setup fail -> khong fallback system")
    return False, "drony_failed"
