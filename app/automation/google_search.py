import os
import re
import time
import random
from app.automation.anti_detect import random_sleep, human_scroll, simulate_reading

GOOGLE_APP_PKG = "com.google.android.googlequicksearchbox"

RID_HOME_SEARCH   = "com.google.android.googlequicksearchbox:id/googleapp_search_box"
RID_HOME_FACADE   = "googleapp_facade_search_box"
RID_RESULT_SEARCH = "com.google.android.googlequicksearchbox:id/googleapp_srp_search_box"

ADS_LABELS = ["Duoc tai tro", "Quang cao", "Sponsored", "tai tro", "Ad",
              "Được tài trợ", "Quảng cáo"]


def dismiss_google_app_setup(d):
    SKIP_TEXTS = [
        "Skip", "Bo qua", "No thanks", "Khong, cam on",
        "Not now", "De sau",
        "Don't allow", "Khong cho phep", "Tu choi", "Deny",
        "Cho phep lan nay", "Allow this time", "Allow",
        "Bỏ qua", "Không, cảm ơn", "Để sau",
        "Không cho phép", "Từ chối",
        "Cho phép lần này",
    ]
    try:
        hierarchy = d.dump_hierarchy()
    except Exception:
        return
    for txt in SKIP_TEXTS:
        if f'text="{txt}"' not in hierarchy:
            continue
        try:
            el = d(text=txt)
            if el.exists:
                el.click()
                random_sleep(0.2, 0.4)
        except Exception:
            pass


def _wait(d, selector, timeout=5):
    try:
        el = d(resourceId=selector)
        if el.wait(timeout=timeout):
            return el
    except Exception:
        pass
    return None


def _has_ads(d):
    # 1. Label ads text
    for label in ADS_LABELS:
        try:
            if d(textContains=label).exists or d(descriptionContains=label).exists:
                return True
        except Exception:
            pass
    # 2. WebView loaded — dùng className vì resourceId thường rỗng trong Google app mới
    try:
        if d(className="android.webkit.WebView").exists:
            return True
    except Exception:
        pass
    # 3. Result search bar xuất hiện = trang kết quả đã load
    try:
        if d(resourceId=RID_RESULT_SEARCH).exists:
            return True
    except Exception:
        pass
    return False


def _get_domain_coords(d, target_domain):
    """
    Tìm domain trong dump_hierarchy bằng string search — không dùng regex trên toàn node
    vì text có thể chứa '/' làm break pattern.
    """
    td = target_domain.lower()
    try:
        hierarchy = d.dump_hierarchy()
        h_lower = hierarchy.lower()
        search_from = 0
        while True:
            idx = h_lower.find(td, search_from)
            if idx == -1:
                break
            # Tìm node chứa vị trí này: lùi về '<node '
            node_start = hierarchy.rfind('<node ', 0, idx)
            if node_start == -1:
                search_from = idx + 1
                continue
            # Tìm end của node '/>'
            node_end = hierarchy.find('/>', idx)
            if node_end == -1:
                search_from = idx + 1
                continue
            node_str = hierarchy[node_start: node_end + 2]
            # Extract bounds
            m = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', node_str)
            if m:
                l, t, r, b = int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4))
                w, h = r - l, b - t
                if w > 0 and h > 0:
                    cx, cy = l + w // 2, t + h // 2
                    print(f"  [domain] '{target_domain}' at ({cx},{cy})")
                    return cx, cy
            search_from = idx + 1
    except Exception as e:
        print(f"  [domain] err: {e}")

    print(f"  [domain] NOT found: {target_domain}")
    return None


_BROWSER_URL_BAR_IDS = [
    "com.android.chrome:id/url_bar",
    "com.android.chrome:id/search_box_text",
    "com.sec.android.app.sbrowser:id/location_bar_edit_text",
    "com.sec.android.app.sbrowser:id/url_display",
    "org.mozilla.firefox:id/url_bar_title",
    "com.opera.browser:id/url_field",
    # Chrome Custom Tab mở từ Google Search app
    "com.google.android.googlequicksearchbox:id/custom_tab_url_bar",
    "com.google.android.googlequicksearchbox:id/url_bar",
]


def _frame_diff_ratio(a, b):
    """Tỉ lệ pixel khác nhau giữa 2 ảnh (0..1)."""
    try:
        import numpy as np
        if a is None or b is None or a.shape != b.shape:
            return 1.0
        diff = np.abs(a.astype("int16") - b.astype("int16")).max(axis=2)
        return float((diff > 30).mean())
    except Exception:
        return 1.0


def _snap(d, emulator_name, label, save_dir):
    """Chụp screenshot và lưu với nhãn bước."""
    try:
        import cv2
        from datetime import datetime
        os.makedirs(save_dir, exist_ok=True)
        img = d.screenshot(format="opencv")
        if img is None:
            return
        ts = datetime.now().strftime("%H%M%S")
        safe = emulator_name.replace(":", "_")
        path = os.path.join(save_dir, f"{safe}_{ts}_{label}.png")
        cv2.imwrite(path, img)
        print(f"[{emulator_name}] Screenshot: {path}")
    except Exception as e:
        print(f"[{emulator_name}] Snap err: {e}")


def _get_browser_domain(d):
    """Đọc domain từ URL bar (browser thường hoặc Chrome Custom Tab)."""
    import urllib.parse
    # 1. Thử resource ID URL bar
    for rid in _BROWSER_URL_BAR_IDS:
        try:
            el = d(resourceId=rid)
            if el.exists:
                url = el.get_text() or ""
                if url and '.' in url:
                    if "://" not in url:
                        url = "https://" + url
                    netloc = urllib.parse.urlparse(url).netloc.lower()
                    return netloc.lstrip("www.") if netloc else None
        except Exception:
            pass
    # 2. Fallback: tìm text dạng domain trong hierarchy (Custom Tab toolbar)
    try:
        import re
        hierarchy = d.dump_hierarchy()
        for m in re.finditer(r'text="([^"]{5,60})"', hierarchy):
            text = m.group(1).strip().lower()
            if re.match(r'^[a-z0-9][a-z0-9\-\.]+\.[a-z]{2,10}(/[^\s]*)?$', text):
                domain = text.split('/')[0].lstrip("www.")
                if '.' in domain:
                    return domain
    except Exception:
        pass
    return None


def _find_ad_clicks(d, emulator_name):
    """
    Tìm sponsored ads bằng nút 'Tại sao lại la quang cao nay?' / 'Why this ad?'
    - Language independent: nút này có trong MOI ket qua ads (VI & EN)
    - Fallback: tim section header 'Ket Qua Duoc Tai Tro' / 'Sponsored'
    Returns list of (domain, url_hint).
    """
    # Nút "Why this ad?" - co trong moi ad, bat ke ngon ngu
    WHY_AD_MARKERS = [
        "tại sao lại là quảng cáo này",
        "tại sao có quảng cáo này",
        "why this ad",
        "about this ad",
    ]
    # Fallback header markers (dùng chữ thường có dấu để .lower() match)
    SECTION_MARKERS = [
        "kết quả được tài trợ",
        "kết quả tài trợ",
        "được tài trợ",
        "nhà tài trợ",
        "sponsored",
    ]

    try:
        import re
        import urllib.parse
        hierarchy = d.dump_hierarchy()
    except Exception as e:
        print(f"[{emulator_name}] dump_hierarchy err: {e}")
        return []

    hier_lower = hierarchy.lower()
    ads = []
    seen_domains = set()

    def _extract_url(cd_text):
        """Trích URL từ content-desc: 'https://...' hoặc 'www.domain.com/...'"""
        m = re.search(r'(https?://[^\s"]+)', cd_text)
        if m:
            return m.group(1)
        m = re.search(r'(www\.[a-zA-Z0-9._/-]+)', cd_text)
        if m:
            return m.group(1)
        return None

    def _extract_domain(url_hint):
        try:
            if url_hint.startswith("http"):
                netloc = urllib.parse.urlparse(url_hint).netloc.lower()
            else:
                netloc = url_hint.split("/")[0].lower()
            domain = netloc.lstrip("www.")
            return domain if ('.' in domain and len(domain) >= 4) else None
        except Exception:
            return None

    def _scan_region_for_ads(region, label):
        found = []
        for m in re.finditer(r'<node [^>]*>', region):
            ns = m.group(0)
            if 'clickable="true"' not in ns:
                continue
            cd = re.search(r'content-desc="([^"]*)"', ns)
            if not cd:
                continue
            url_hint = _extract_url(cd.group(1))
            if not url_hint:
                continue
            domain = _extract_domain(url_hint)
            if not domain or domain in seen_domains:
                continue
            seen_domains.add(domain)
            found.append((domain, url_hint))
            print(f"[{emulator_name}] Ad ({label}): {domain}")
        return found

    # Strategy 1a: tim text="Duoc tai tro" per-ad (device moi, khong co https://)
    # Dang: <node text="Được tài trợ" ...> nam trong clickable parent chua www.domain
    duoc_tai_tro_pos = []
    for marker in ['text="Được tài trợ"', 'text="duoc tai tro"', 'text="Sponsored"']:
        pos = 0
        while True:
            idx = hierarchy.find(marker, pos) if marker[0] == 't' else hier_lower.find(marker, pos)
            if idx == -1:
                break
            duoc_tai_tro_pos.append(idx)
            pos = idx + 1

    if duoc_tai_tro_pos:
        for ad_pos in sorted(duoc_tai_tro_pos):
            region = hierarchy[max(0, ad_pos - 1500): ad_pos]
            url_nodes = []
            for m in re.finditer(r'<node [^>]*>', region):
                ns = m.group(0)
                if 'clickable="true"' not in ns:
                    continue
                cd = re.search(r'content-desc="([^"]*)"', ns)
                if not cd:
                    continue
                url_hint = _extract_url(cd.group(1))
                if url_hint:
                    url_nodes.append(url_hint)
            if not url_nodes:
                continue
            url_hint = url_nodes[-1]
            domain = _extract_domain(url_hint)
            if not domain or domain in seen_domains:
                continue
            seen_domains.add(domain)
            ads.append((domain, url_hint))
            print(f"[{emulator_name}] Ad (duoc-tai-tro): {domain}")
        if ads:
            return ads

    # Strategy 1b: tim "Why this ad?" -> lui lai tim URL gan nhat
    why_positions = []
    for marker in WHY_AD_MARKERS:
        pos = 0
        while True:
            idx = hier_lower.find(marker, pos)
            if idx == -1:
                break
            why_positions.append(idx)
            pos = idx + 1

    if why_positions:
        for why_pos in sorted(why_positions):
            region = hierarchy[max(0, why_pos - 3000): why_pos]
            url_nodes = []
            for m in re.finditer(r'<node [^>]*>', region):
                ns = m.group(0)
                if 'clickable="true"' not in ns:
                    continue
                cd = re.search(r'content-desc="([^"]*)"', ns)
                if not cd:
                    continue
                url_hint = _extract_url(cd.group(1))
                if url_hint:
                    url_nodes.append(url_hint)
            if not url_nodes:
                continue
            url_hint = url_nodes[-1]
            domain = _extract_domain(url_hint)
            if not domain or domain in seen_domains:
                continue
            seen_domains.add(domain)
            ads.append((domain, url_hint))
            print(f"[{emulator_name}] Ad (why-btn): {domain}")
        if ads:
            return ads

    # Strategy 2 (fallback): tim section header
    section_pos = -1
    for marker in SECTION_MARKERS:
        idx = hier_lower.find(marker)
        if idx != -1 and (section_pos == -1 or idx < section_pos):
            section_pos = idx

    if section_pos == -1:
        texts = re.findall(r'text="([^"]{3,60})"', hierarchy)
        # Kiểm tra xem Google có đang show CAPTCHA hoặc block không
        hier_l = hier_lower
        if any(k in hier_l for k in ["not a robot", "không phải robot", "captcha", "unusual traffic", "lưu lượng truy cập bất thường"]):
            print(f"[{emulator_name}] ⚠ CAPTCHA / Google block phát hiện!")
        elif any(k in hier_l for k in ["không có kết quả", "no results", "did you mean", "ý bạn là"]):
            print(f"[{emulator_name}] Google không có kết quả cho từ khóa này")
        else:
            print(f"[{emulator_name}] Không tìm thấy ads - Google có thể không show ads cho device/IP này")
        print(f"[{emulator_name}] Texts mẫu: {texts[:15]}")
        return []

    # Cắt tại điểm kết thúc sponsored section để không lọt vào organic
    END_MARKERS = [
        "ẩn kết quả được tài trợ",
        "hide sponsored results",
        "kết quả trên web",
        "web results",
    ]
    section_end = len(hierarchy)
    for em in END_MARKERS:
        idx = hier_lower.find(em, section_pos)
        if idx != -1 and idx < section_end:
            section_end = idx

    region = hierarchy[section_pos:section_end]
    ads.extend(_scan_region_for_ads(region, "section"))

    return ads


def _do_search(d, emulator_name, keyword, clear_data=True, gps_active=False):
    """Mở Google App về home -> click facade -> gõ keyword -> Enter.

    clear_data=True : xoá data Google App → thành user mới → thường RA NHIỀU ADS hơn.
    gps_active=False: KHÔNG dùng Lexa → set location_mode 3 để Google lấy vị trí theo
        WiFi/Cell/IP (vùng proxy) → hiện ads địa phương ('diệt mối'...). Đây là mấu
        chốt: xoá data làm mất quyền/ vị trí → nếu không cấp lại thì Google không biết
        vùng → KHÔNG ra ads local. Nếu gps_active=True (đang dùng Lexa) thì GIỮ nguyên
        location_mode do GPS flow quản lý (mode 1), chỉ cấp lại quyền.
    """
    from app.automation.google_utils import dismiss_system_permission
    from utils.cb_helper import ADB

    try:
        d.app_stop(GOOGLE_APP_PKG)
        if clear_data:
            d.app_clear(GOOGLE_APP_PKG)
            print(f"[{emulator_name}] Clear Google App → user mới (ra nhiều ads hơn)")
        # Cấp lại quyền vị trí (bị mất khi clear) để ads địa phương hiển thị
        for perm in ["ACCESS_FINE_LOCATION", "ACCESS_COARSE_LOCATION"]:
            ADB.run(emulator_name, f"shell pm grant {GOOGLE_APP_PKG} android.permission.{perm}")
        ADB.run(emulator_name, f"shell appops set {GOOGLE_APP_PKG} android:fine_location allow")
        ADB.run(emulator_name, f"shell appops set {GOOGLE_APP_PKG} android:coarse_location allow")
        if not gps_active:
            # Không dùng Lexa → cho Google lấy vị trí theo WiFi/Cell/IP (vùng proxy)
            ADB.run(emulator_name, "shell settings put secure location_mode 3")
            ADB.run(emulator_name, "shell cmd location set-location-enabled true")
    except Exception:
        pass

    d.app_start(GOOGLE_APP_PKG)

    facade = d.xpath(f'//android.view.View[@resource-id="{RID_HOME_FACADE}"]')
    if facade.wait(timeout=6):
        facade.click()
        print(f"[{emulator_name}] Click facade OK")
    else:
        w, h = d.window_size()
        d.click(w // 2, int(h * 0.22))
        print(f"[{emulator_name}] Fallback coords")

    dismiss_google_app_setup(d)
    dismiss_system_permission(d, emulator_name)

    d(resourceId=RID_HOME_SEARCH).wait(timeout=5)
    d.send_keys(keyword, clear=False)
    time.sleep(0.3)
    d.press("enter")
    time.sleep(3)

    dismiss_google_app_setup(d)
    dismiss_system_permission(d, emulator_name)

    # ── Bấm lại vào ô từ khóa trên trang kết quả + Enter lần nữa ──
    # Lần search đầu thường CHƯA ra quảng cáo; phải submit lại lần 2 mới hiện ads.
    srp = d(resourceId=RID_RESULT_SEARCH)
    if srp.wait(timeout=6):
        srp.click()
        time.sleep(0.6)
        # Ô nhập hiện lại (home search box) — Enter để submit lại đúng từ khóa cũ
        d(resourceId=RID_HOME_SEARCH).wait(timeout=4)
        d.press("enter")
        print(f"[{emulator_name}] Enter lan 2 -> cho quang cao")
        time.sleep(3)
        dismiss_google_app_setup(d)
        dismiss_system_permission(d, emulator_name)
    else:
        print(f"[{emulator_name}] Khong thay o tim kiem trang ket qua (SRP) -> bo qua Enter lan 2")


CHROME_PKG = "com.android.chrome"


def close_current_chrome_tab_ui(d, emulator_name):
    """
    Đóng ĐÚNG tab Chrome đang xem (tab của ad vừa click) bằng thao tác UI thật,
    giữ nguyên các tab khác. Trả True nếu đóng được.

    Xử lý 2 trường hợp:
      A. Chrome Custom Tab (ad mở dạng custom tab): có nút X đóng ở toolbar.
      B. Full Chrome: mở tab switcher → đóng tab hiện tại (nút X trên card).
    """
    # ── A. Custom Tab: nút đóng (X) ở góc trái toolbar ──
    for sel in (
        dict(resourceId="com.android.chrome:id/close_button"),
        dict(description="Close tab"),
        dict(description="Đóng thẻ"),
        dict(description="Đóng tab"),
    ):
        try:
            el = d(**sel)
            if el.exists:
                el.click()
                print(f"[{emulator_name}] Đóng Custom Tab (X toolbar) ✓")
                return True
        except Exception:
            pass

    # ── B. Full Chrome: mở tab switcher rồi đóng tab hiện tại ──
    try:
        ts = d(resourceId="com.android.chrome:id/tab_switcher_button")
        if not ts.wait(timeout=2.5):
            # fallback content-desc nút đếm tab
            ts = d(descriptionContains="tab")
            if not ts.exists:
                return False
        ts.click()
        random_sleep(0.8, 1.3)

        # Đóng tab hiện tại: nút X trên card tab (ưu tiên desc 'Close')
        for sel in (
            dict(descriptionContains="Close"),
            dict(descriptionContains="Đóng"),
            dict(resourceId="com.android.chrome:id/action_button"),
            dict(resourceId="com.android.chrome:id/close_button"),
        ):
            try:
                el = d(**sel)
                if el.exists:
                    el.click()
                    print(f"[{emulator_name}] Đóng tab trong tab switcher ✓")
                    random_sleep(0.5, 0.9)
                    return True
            except Exception:
                pass

        print(f"[{emulator_name}] Không thấy nút đóng tab trong switcher")
        return False
    except Exception as e:
        print(f"[{emulator_name}] close_current_chrome_tab_ui err: {e}")
        return False


def run_google_search(d, target_domains, emulator_name, status_signal, stay_time=60,
                      keyword="diet moi", xpath_timeout=20,
                      stop_check=None, clear_before=True, gps_active=False):
    if isinstance(target_domains, str):
        target_domains = [target_domains]
    target_domains = [x for x in target_domains if x]
    if not target_domains:
        return

    from app.automation.google_utils import (
        wake_and_unlock, dismiss_location_popup,
        close_all_recent_apps, dismiss_system_permission,
    )

    d.wait_timeout = xpath_timeout

    wake_and_unlock(d, emulator_name=emulator_name, status_signal=status_signal)
    close_all_recent_apps(d, emulator_name=emulator_name)

    done_domains = set()
    max_retries = 3
    DEBUG_DIR = os.path.join(os.path.expanduser("~"), "Downloads", "AutoPhoneFarm_XML")

    for attempt in range(1, max_retries + 1):
        if stop_check and stop_check():
            return

        try:
            if attempt > 1:
                wake_and_unlock(d, emulator_name=emulator_name, status_signal=status_signal)

            status_signal.emit(emulator_name, f"Searching... (exclude: {len(target_domains)} domains)")

            _do_search(d, emulator_name, keyword,
                       clear_data=clear_before, gps_active=gps_active)
            dismiss_location_popup(d, emulator_name)

            status_signal.emit(emulator_name, "Waiting for results...")
            has_ads_found = False
            for _ in range(12):
                if stop_check and stop_check():
                    return
                dismiss_system_permission(d, emulator_name)
                dismiss_location_popup(d, emulator_name)
                if _has_ads(d):
                    has_ads_found = True
                    break
                random_sleep(0.5, 1.0)

            if not has_ads_found:
                status_signal.emit(emulator_name, f"No ads ({attempt}/{max_retries}) -> Retry...")
                random_sleep(1.5, 2.5)
                continue

            # Scroll về đầu trang trước khi bắt đầu tìm ads
            try:
                w_tmp, h_tmp = d.window_size()
                for _ in range(4):
                    d.swipe(w_tmp//2, int(h_tmp*0.3), w_tmp//2, int(h_tmp*0.9), duration=0.3)
                    time.sleep(0.3)
            except Exception:
                pass
            random_sleep(0.5, 1.0)

            _snap(d, emulator_name, "0_results_loaded", DEBUG_DIR)
            scroll_count = 0
            MAX_SCROLL = 15
            excluded_lower = {x.lower() for x in target_domains}

            while True:
                if stop_check and stop_check():
                    return

                # Parse hierarchy tìm ads trong section "Kết quả được tài trợ"
                ads = _find_ad_clicks(d, emulator_name)

                if not ads:
                    # Kiểm tra đã cuối trang chưa
                    try:
                        hier_check = d.dump_hierarchy().lower()
                        END_OF_PAGE = [
                            "kết quả tìm kiếm khác",
                            "more search results",
                            "không có kết quả nào khác",
                            "trang tiếp theo",
                            "next page",
                            "tiếp >",
                        ]
                        if any(m in hier_check for m in END_OF_PAGE):
                            print(f"[{emulator_name}] Cuoi trang. Done: {len(done_domains)}")
                            break
                    except Exception:
                        pass

                    scroll_count += 1
                    status_signal.emit(emulator_name, f"No ads ({scroll_count}/{MAX_SCROLL}) -> scroll")
                    if scroll_count > MAX_SCROLL:
                        print(f"[{emulator_name}] Het ads. Done: {len(done_domains)}")
                        break
                    # Cuộn nhỏ ~25% để không bỏ sót ads section
                    try:
                        w_s, h_s = d.window_size()
                        d.swipe(w_s//2, int(h_s*0.65), w_s//2, int(h_s*0.35), duration=0.4)
                    except Exception:
                        human_scroll(d, direction="down")
                    random_sleep(0.6, 1.0)
                    continue

                # Nếu tất cả ads đều đã click rồi → coi như không có ads mới
                new_ads = [(d2, u) for d2, u in ads
                           if d2 not in excluded_lower and d2 not in done_domains]
                if not new_ads:
                    try:
                        hier_check = d.dump_hierarchy().lower()
                        END_OF_PAGE = [
                            "kết quả tìm kiếm khác",
                            "more search results",
                            "không có kết quả nào khác",
                            "trang tiếp theo",
                            "next page",
                            "tiếp >",
                        ]
                        if any(m in hier_check for m in END_OF_PAGE):
                            print(f"[{emulator_name}] Cuoi trang. Done: {len(done_domains)}")
                            break
                    except Exception:
                        pass
                    scroll_count += 1
                    if scroll_count > MAX_SCROLL:
                        print(f"[{emulator_name}] Het ads. Done: {len(done_domains)}")
                        break
                    try:
                        w_s, h_s = d.window_size()
                        d.swipe(w_s//2, int(h_s*0.65), w_s//2, int(h_s*0.35), duration=0.4)
                    except Exception:
                        human_scroll(d, direction="down")
                    random_sleep(0.6, 1.0)
                    continue

                scroll_count = 0

                for domain, url_hint in ads:
                    if stop_check and stop_check():
                        return
                    if domain in excluded_lower or domain in done_domains:
                        status_signal.emit(emulator_name, f"Skip: {domain}")
                        continue

                    # Tìm element qua descriptionContains(url) và click
                    try:
                        el = d(descriptionContains=url_hint)
                        if not el.exists:
                            print(f"[{emulator_name}] Element not found: {url_hint}")
                            continue
                    except Exception as e:
                        print(f"[{emulator_name}] Find el err: {e}")
                        continue

                    # Chụp baseline trước khi click
                    try:
                        before_snap = d.screenshot(format="opencv")
                    except Exception:
                        before_snap = None
                    _snap(d, emulator_name, f"1_tap_{domain[:15]}", DEBUG_DIR)

                    print(f"[{emulator_name}] Click ad element: {domain}")
                    status_signal.emit(emulator_name, f"Clicking: {domain}")
                    try:
                        el.click()
                    except Exception as e:
                        print(f"[{emulator_name}] Click err: {e}")
                        continue

                    # Detect website loaded bằng screenshot diff
                    # (Custom Tab giữ nguyên current_app -> không dùng pkg check)
                    web_loaded = False
                    deadline = time.time() + 9
                    while time.time() < deadline:
                        if stop_check and stop_check():
                            return
                        time.sleep(0.6)
                        try:
                            cur_img = d.screenshot(format="opencv")
                            diff = _frame_diff_ratio(before_snap, cur_img)
                            print(f"[{emulator_name}] diff={diff:.2f}")
                            if diff > 0.28:
                                time.sleep(1.5)
                                web_loaded = True
                                break
                        except Exception:
                            pass
                        try:
                            cur_pkg = d.current_app().get("package", "")
                            if cur_pkg and cur_pkg != GOOGLE_APP_PKG:
                                web_loaded = True
                                break
                        except Exception:
                            pass

                    if not web_loaded:
                        _snap(d, emulator_name, f"miss_{domain[:10]}", DEBUG_DIR)
                        print(f"[{emulator_name}] Miss: {domain}")
                        continue

                    # Dismiss "Welcome to Chrome" nếu Chrome data bị xóa
                    chrome_welcomed = False
                    for _chrome_btn in ["Accept & continue", "Accept and continue", "Chấp nhận và tiếp tục"]:
                        try:
                            btn = d(text=_chrome_btn)
                            if btn.wait(timeout=2):
                                btn.click()
                                chrome_welcomed = True
                                print(f"[{emulator_name}] Dismissed Chrome welcome screen")
                                time.sleep(2.5)
                                # Dismiss "Turn on sync?" và các popup tiếp theo
                                for _skip in ["No thanks", "No Thanks", "Không, cảm ơn", "Skip", "Later", "Để sau"]:
                                    try:
                                        s = d(text=_skip)
                                        if s.wait(timeout=2):
                                            s.click()
                                            print(f"[{emulator_name}] Dismissed: {_skip}")
                                            time.sleep(1.0)
                                    except Exception:
                                        pass
                                break
                        except Exception:
                            pass
                    # Reset stay_deadline nếu mất thời gian ở Chrome welcome
                    if chrome_welcomed:
                        stay_deadline = time.time() + stay_time

                    _snap(d, emulator_name, f"3_web_{domain[:15]}", DEBUG_DIR)
                    done_domains.add(domain)
                    status_signal.emit(emulator_name, f"Reading: {domain} ({len(done_domains)} done)")

                    # Scroll trang web theo stay_time
                    stay_deadline = time.time() + stay_time
                    scroll_dir = "down"
                    while time.time() < stay_deadline:
                        if stop_check and stop_check():
                            return
                        human_scroll(d, direction=scroll_dir)
                        random_sleep(1.0, 2.0)
                        scroll_dir = "up" if scroll_dir == "down" else "down"

                    # ── Đóng ĐÚNG tab quảng cáo vừa mở (thao tác UI trên máy) ──
                    # Vào trình quản lý tab → đóng tab hiện tại (tab của ad vừa xem),
                    # giữ nguyên các tab khác. Fallback: press back (Custom Tab tự đóng).
                    status_signal.emit(emulator_name, f"Đóng tab... ({domain})")
                    if not close_current_chrome_tab_ui(d, emulator_name):
                        try:
                            d.press("back")
                        except Exception:
                            pass
                    random_sleep(0.8, 1.2)

                    # Chờ về lại Google results
                    back_deadline = time.time() + 6
                    while time.time() < back_deadline:
                        if stop_check and stop_check():
                            return
                        try:
                            if d(resourceId=RID_RESULT_SEARCH).exists:
                                break
                        except Exception:
                            pass
                        try:
                            cur_pkg = d.current_app().get("package", "")
                            if cur_pkg and cur_pkg != GOOGLE_APP_PKG:
                                d.press("back")
                        except Exception:
                            pass
                        time.sleep(0.5)
                    # Nếu vẫn chưa về Google → mở lại Google App
                    try:
                        if not d(resourceId=RID_RESULT_SEARCH).exists:
                            d.app_start(GOOGLE_APP_PKG)
                            random_sleep(1.0, 1.8)
                    except Exception:
                        pass
                    random_sleep(0.3, 0.5)
                    _snap(d, emulator_name, "5_back_google", DEBUG_DIR)
                    status_signal.emit(emulator_name, f"Đã đóng tab ✓ ({domain})")

                # Scroll xuống tìm ads tiếp
                human_scroll(d, direction="down")
                random_sleep(0.5, 0.8)

            status_signal.emit(emulator_name, f"Done: {len(done_domains)} domain clicked")
            break

        except Exception as e:
            print(f"[{emulator_name}] Error: {e}")
            status_signal.emit(emulator_name, f"Err: {str(e)[:20]}")
            random_sleep(1.5, 3.0)

    status_signal.emit(emulator_name, "All Done")
