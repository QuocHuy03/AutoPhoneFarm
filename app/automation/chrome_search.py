import re
import time
import random
from app.automation.anti_detect import random_sleep, human_scroll, simulate_reading

GOOGLE_APP_PKG = "com.google.android.googlequicksearchbox"

RID_HOME_SEARCH    = "com.google.android.googlequicksearchbox:id/googleapp_search_box"
RID_RESULT_SEARCH  = "com.google.android.googlequicksearchbox:id/googleapp_srp_search_box"
RID_RESULT_TEXT    = "com.google.android.googlequicksearchbox:id/googleapp_srp_search_box_text"
RID_WEBVIEW        = "com.google.android.googlequicksearchbox:id/webx_web_view"
RID_G_SEARCH_INPUT = "com.google.android.googlequicksearchbox:id/search_src_text"

SEARCH_BOX_RIDS = [
    RID_HOME_SEARCH,
    "com.google.android.googlequicksearchbox:id/search_box",
    RID_G_SEARCH_INPUT,
    "com.google.android.googlequicksearchbox:id/search_widget_text",
]
SEARCH_BOX_HINTS = ["Tim kiem", "Search", "Tim"]

ADS_LABELS = ["Duoc tai tro", "Quang cao", "Sponsored", "tai tro", "Ad",
              "Được tài trợ", "Quảng cáo"]
HIDE_ADS_LABELS = [
    "Ẩn kết quả được tài trợ", "Hide this ad",
    "Why this ad?", "Tại sao là quảng cáo này?",
]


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


def _click_domain(d, emulator_name, target_domain):
    """Tìm tọa độ domain → click ngay, không re-find lần hai."""
    _, h_screen = d.window_size()

    pos = _get_domain_coords(d, target_domain)
    if pos is None:
        return False

    cx, cy = pos
    # Nếu gần mép dưới → scroll nhẹ vào view
    if cy > h_screen * 0.85:
        human_scroll(d, direction="down")
        random_sleep(0.3, 0.5)
        pos = _get_domain_coords(d, target_domain)
        if pos is None:
            return False
        cx, cy = pos

    fx = cx + random.randint(-6, 6)
    fy = cy + random.randint(-4, 4)
    print(f"[{emulator_name}] Click domain '{target_domain}' at ({fx},{fy})")
    try:
        d.click(fx, fy)
        return True
    except Exception as e:
        print(f"[{emulator_name}] Click err: {e}")
        return False


def _do_search(d, emulator_name, keyword, clear_chrome):
    """Stop Google → fire intent → dismiss popup → verify kết quả."""
    from app.automation.google_utils import dismiss_system_permission

    try:
        d.app_stop(GOOGLE_APP_PKG)
        if clear_chrome:
            d.app_clear(GOOGLE_APP_PKG)
    except Exception:
        pass
    time.sleep(0.4)

    safe_kw = keyword.replace('"', '\\"')
    d.shell(
        f'am start -a android.intent.action.WEB_SEARCH '
        f'--es query "{safe_kw}" '
        f'-p {GOOGLE_APP_PKG}'
    )

    # Đợi ~4s cho popup system permission xuất hiện
    time.sleep(4.0)

    # Dismiss popup liên tục trong 3s
    deadline = time.time() + 3
    while time.time() < deadline:
        dismiss_google_app_setup(d)
        if dismiss_system_permission(d, emulator_name):
            print(f"[{emulator_name}] Popup dismissed → doi ads render...")
            # Đợi ads render sau khi popup biến mất
            time.sleep(2.0)
            break
        time.sleep(0.3)

    # Chờ trang kết quả xuất hiện (tối đa 5s)
    for _ in range(10):
        try:
            if d(resourceId=RID_RESULT_SEARCH).exists or d(resourceId=RID_WEBVIEW).exists:
                return
        except Exception:
            pass
        time.sleep(0.5)

    print(f"[{emulator_name}] intent that bai → fallback UI search")
    search_box = None
    for rid in SEARCH_BOX_RIDS:
        try:
            el = d(resourceId=rid)
            if el.exists:
                search_box = el
                break
        except Exception:
            pass
    if not search_box:
        for hint in SEARCH_BOX_HINTS:
            for el in [d(textContains=hint), d(descriptionContains=hint)]:
                try:
                    if el.exists:
                        search_box = el
                        break
                except Exception:
                    pass
            if search_box:
                break
    if not search_box:
        try:
            el = d(className="android.widget.EditText")
            if el.exists:
                search_box = el
        except Exception:
            pass

    if search_box:
        try:
            search_box.click()
        except Exception:
            pass
    else:
        w, h = d.window_size()
        d.click(w // 2, int(h * 0.07))
    time.sleep(0.5)

    input_el = _wait(d, RID_G_SEARCH_INPUT, timeout=4)
    if input_el:
        try:
            input_el.click()
        except Exception:
            pass
        time.sleep(0.3)

    try:
        d.clear_text()
    except Exception:
        pass
    d.send_keys(keyword, clear=False)
    time.sleep(0.4)
    d.press("enter")
    time.sleep(3)


def run_chrome_search(d, target_domains, emulator_name, status_signal, stay_time=60,
                      keyword="diet moi", xpath_timeout=20, clear_chrome=True,
                      stop_check=None):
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

    for attempt in range(1, max_retries + 1):
        if stop_check and stop_check():
            return

        try:
            if attempt > 1:
                wake_and_unlock(d, emulator_name=emulator_name, status_signal=status_signal)

            label = f"[{len(done_domains)}/{len(target_domains)}]"
            status_signal.emit(emulator_name, f"{label} Searching...")

            _do_search(d, emulator_name, keyword, clear_chrome=(attempt == 1 and clear_chrome))
            dismiss_location_popup(d, emulator_name)

            status_signal.emit(emulator_name, f"{label} Waiting for ads...")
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
                status_signal.emit(emulator_name, f"No ads ({attempt}/{max_retries}) → Retry...")
                random_sleep(1.5, 2.5)
                continue

            # Poll cho đến khi tìm thấy domain trong ads (tối đa 10s)
            remaining_now = [dom for dom in target_domains if dom not in done_domains]
            status_signal.emit(emulator_name, "Waiting domain in ads...")
            domain_ready = False
            for _ in range(20):
                if stop_check and stop_check():
                    return
                dismiss_system_permission(d, emulator_name)
                for dom in remaining_now:
                    if _get_domain_coords(d, dom) is not None:
                        domain_ready = True
                        break
                if domain_ready:
                    break
                time.sleep(0.5)

            if not domain_ready:
                status_signal.emit(emulator_name, f"Domain not found ({attempt}/{max_retries}) → Retry...")
                random_sleep(1.0, 2.0)
                continue

            scroll_count = 0
            MAX_SCROLL = 6

            while True:
                if stop_check and stop_check():
                    return

                remaining = [dom for dom in target_domains if dom not in done_domains]
                if not remaining:
                    print(f"[{emulator_name}] Tat ca {len(target_domains)} domain da click xong.")
                    break

                # Tìm domain nào đang hiển thị
                found_domain = None
                for dom in remaining:
                    pos = _get_domain_coords(d, dom)
                    if pos is not None:
                        found_domain = dom
                        break

                if found_domain:
                    scroll_count = 0
                    no_change_count = 0
                    status_signal.emit(emulator_name, f"Clicking: {found_domain}")
                    # Click NGAY — không sleep trước khi click
                    if _click_domain(d, emulator_name, found_domain):
                        done_domains.add(found_domain)
                        status_signal.emit(emulator_name, f"Loading: {found_domain}...")
                        # Đợi app chuyển sang browser
                        deadline = time.time() + 10
                        while time.time() < deadline:
                            if stop_check and stop_check():
                                return
                            try:
                                cur_pkg = d.current_app().get("package", "")
                                if cur_pkg and cur_pkg != GOOGLE_APP_PKG:
                                    print(f"[{emulator_name}] Web loaded in: {cur_pkg}")
                                    break
                            except Exception:
                                pass
                            time.sleep(0.5)
                        random_sleep(1.5, 2.5)
                        status_signal.emit(emulator_name, f"Stay {stay_time}s: {found_domain}")
                        simulate_reading(d, stay_time, stop_check, serial=emulator_name)

                        if [dom for dom in target_domains if dom not in done_domains]:
                            d.press("back")
                            random_sleep(0.8, 1.5)
                            prev_texts = None
                            no_change_count = 0
                    continue

                # Domain không thấy → scroll xuống thử lại
                scroll_count += 1
                if scroll_count > MAX_SCROLL:
                    print(f"[{emulator_name}] Scroll {MAX_SCROLL} lan, khong thay: {remaining}")
                    break
                status_signal.emit(emulator_name, f"Scroll {scroll_count}/{MAX_SCROLL} - tim {remaining[0]}...")
                human_scroll(d, direction="down")
                random_sleep(0.5, 0.8)

            status_signal.emit(emulator_name, f"Done {len(done_domains)}/{len(target_domains)} clicked")
            break

        except Exception as e:
            print(f"[{emulator_name}] Error: {e}")
            status_signal.emit(emulator_name, f"Err: {str(e)[:20]}")
            random_sleep(1.5, 3.0)

    status_signal.emit(emulator_name, "All Done")
