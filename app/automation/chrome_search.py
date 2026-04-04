import time
import random
from app.automation.anti_detect import (
    human_type, random_sleep, jitter_click,
    human_scroll, simulate_reading
)

# ─────────────────────────────────────────────────────────────────
#  CONSTANTS  –  Chrome resource IDs (tiếng Anh)
# ─────────────────────────────────────────────────────────────────
RID_DISMISS  = "com.android.chrome:id/signin_fre_dismiss_button"   # "Use without an account"
RID_ACK      = "com.android.chrome:id/ack_button"                  # "Got it"
RID_SEARCHBOX = "com.android.chrome:id/search_box_text"            # Search box ban đầu
RID_URLBAR   = "com.android.chrome:id/url_bar"                     # URL bar khi đã vào trang


def _wait(d, selector, timeout=8, by="resource-id"):
    """Chờ element xuất hiện, trả về element object hoặc None."""
    try:
        el = d(resourceId=selector) if by == "resource-id" else d.xpath(selector)
        if el.wait(timeout=timeout):
            return el
    except Exception as e:
        print(f"wait error for {selector}: {e}")
    return None


# ─────────────────────────────────────────────────────────────────
#  VERIFY IP  –  mở Chrome → ip.me → xác nhận IP đã đổi đúng
# ─────────────────────────────────────────────────────────────────
def verify_ip_in_chrome(d, status_signal, emulator_name, expected_proxy_ip=None):
    """
    Mở Chrome → truy cập ip.me → đọc IP đang hiển thị.
    Sau đó nhấn Back về, Chrome sẵn sàng cho automation kế tiếp.

    :param expected_proxy_ip: IP mong muốn (chuỗi), dùng để log so sánh.
    :return: IP string nếu đọc được, None nếu không.
    """
    from app.automation.anti_detect import random_sleep
    app_pkg = "com.android.chrome"

    try:
        status_signal.emit(emulator_name, "Verify IP...")
        print(f"[{emulator_name}] Verifying IP via ip.me...")

        # Mở Chrome + điều hướng thẳng đến ip.me
        d.app_stop(app_pkg)
        random_sleep(0.5, 1.0)
        d.app_start(app_pkg, use_monkey=False)
        random_sleep(2.5, 4.0)

        # Bỏ qua màn hình đăng nhập / ack nếu có
        try:
            if _wait(d, RID_DISMISS, timeout=2):
                d(resourceId=RID_DISMISS).click_exists(timeout=1)
                random_sleep(0.3, 0.6)
            if _wait(d, RID_ACK, timeout=1.5):
                d(resourceId=RID_ACK).click_exists(timeout=1)
                random_sleep(0.3, 0.6)
        except Exception:
            pass

        # Tìm URL bar và nhập ip.me
        url_bar = _wait(d, RID_URLBAR, timeout=6)
        if not url_bar:
            url_bar = _wait(d, RID_SEARCHBOX, timeout=4)
        if not url_bar:
            # Thử text/description fallback (đa ngôn ngữ)
            try:
                url_bar = d(descriptionContains="search or type")
                url_bar = url_bar if url_bar.exists else None
            except Exception:
                url_bar = None
        if not url_bar:
            try:
                w, h = d.window_size()
                # Tap thanh địa chỉ ở gần cạnh trên cùng
                d.click(w // 2, int(h * 0.08))
                random_sleep(0.4, 0.7)
                url_bar = _wait(d, RID_URLBAR, timeout=3) or _wait(d, RID_SEARCHBOX, timeout=3)
            except Exception:
                pass
        if not url_bar:
            # Fallback: mở trực tiếp ip.me bằng intent, bỏ qua nhập tay
            try:
                d.shell(f"am start -a android.intent.action.VIEW -d https://ip.me {app_pkg}")
                random_sleep(3, 5)
            except Exception as e:
                print(f"[{emulator_name}] Intent open ip.me failed: {e}")
            # Sau intent, thử lại tìm URL bar (để biết trang đã mở chưa); không cần nhập
            url_bar = _wait(d, RID_URLBAR, timeout=3) or _wait(d, RID_SEARCHBOX, timeout=3)
            if not url_bar:
                print(f"[{emulator_name}] Verify IP: URL bar not found")
                status_signal.emit(emulator_name, "Verify IP: URL bar missing")
                return None

        # Nếu đã mở bằng intent thì có thể trang đã load; chỉ nhập khi chưa nhập gì
        try:
            current_text = d(resourceId=RID_URLBAR).get_text() if url_bar else ""
        except Exception:
            current_text = ""

        if "ip.me" not in (current_text or "").lower():
            url_bar.click()
            random_sleep(0.3, 0.6)
            d.clear_text()
            random_sleep(0.2, 0.4)
            d.send_keys("https://ip.me", clear=True)
            random_sleep(0.3, 0.5)
            d.press("enter")

        random_sleep(4, 7)  # Chờ trang ip.me load

        # Đọc IP từ trang (ip.me hiển thị IP lớn ở giữa màn hình)
        detected_ip = None

        # Cách 1: tìm text khớp format địa chỉ IP
        import re
        ip_pattern = re.compile(r'\b(\d{1,3}(?:\.\d{1,3}){3})\b')

        try:
            page_source = d.dump_hierarchy()
            matches = ip_pattern.findall(page_source)
            if matches:
                # IP đầu tiên thường là IP chính hiển thị
                detected_ip = matches[0]
        except Exception as e:
            print(f"[{emulator_name}] Verify IP dump error: {e}")

        if detected_ip:
            match_str = ""
            if expected_proxy_ip:
                # So sánh phần host của proxy (bỏ port)
                expected_host = expected_proxy_ip.split(":")[0]
                if detected_ip == expected_host:
                    match_str = " ✓ MATCH"
                else:
                    match_str = f" ✗ MISMATCH (expected {expected_host})"
            print(f"[{emulator_name}] IP.ME → {detected_ip}{match_str}")
            status_signal.emit(emulator_name, f"IP: {detected_ip}{match_str}")
        else:
            print(f"[{emulator_name}] Verify IP: không đọc được IP từ trang")
            status_signal.emit(emulator_name, "Verify IP: N/A")

        random_sleep(1.5, 3.0)
        # Quay lại để sẵn sàng nhập keyword tiếp theo
        try:
            d.press("back")
            random_sleep(0.4, 0.8)
        except Exception:
            pass
        return detected_ip

    except Exception as e:
        print(f"[{emulator_name}] verify_ip_in_chrome error: {e}")
        return None


# ─────────────────────────────────────────────────────────────────
#  TEXT VARIANTS – tiếng Việt & tiếng Anh
# ─────────────────────────────────────────────────────────────────
ADS_LABELS = [
    "Quảng cáo",        # VI – label trong block tads
    "Sponsored",        # EN – Google ads label
    "tài trợ",          # VI – substring của "Được tài trợ" (tránh lỗi unicode)
    "Ad",               # EN – short form
]

HIDE_ADS_LABELS = [
    "Ẩn kết quả được tài trợ",   # VI
    "Hide this ad",               # EN
    "Why this ad?",               # EN
    "Tại sao là quảng cáo này?",  # VI (from your hierarchy)
]

DISMISS_TEXTS = [
    "Use without an account",          # EN
    "Sử dụng mà không cần tài khoản", # VI
]

ACK_TEXTS = [
    "Got it",    # EN
    "Tôi hiểu", # VI
    "Tiếp tục", # VI (mới)
    "OK",
]


def _has_ads(d):
    """
    Kiểm tra trang có quảng cáo Google không.
    Hỗ trợ cả tiếng Việt lẫn tiếng Anh.
    """
    # Cách 1: Resource ID "tads" (từ WebView dump)
    try:
        if d(resourceId="tads").exists:
            return True
        if d(resourceIdMatches=".*tads.*").exists:
            return True
    except Exception:
        pass

    # Cách 2: Tìm text / description
    for label in ADS_LABELS:
        try:
            if d(textContains=label).exists:
                return True
            if d(descriptionContains=label).exists:
                return True
        except Exception:
            pass

    # Cách 3: Nút ẩn quảng cáo
    for label in HIDE_ADS_LABELS:
        try:
            if d.xpath(f'//*[contains(@text, "{label}")]').exists:
                return True
        except Exception:
            pass
    return False


def _find_domain_in_ads(d, target_domain):
    """
    Tìm element chứa target_domain CHỈ trong vùng QUẢNG CÁO (tads/taw/bottomads)
    """
    td = target_domain.lower()
    
    # Cách 1: Chắc chắn nhất - tìm trực tiếp bằng XPath trong container quảng cáo (id tads)
    try:
        # Trong mobile webview, id="tads" chứa toàn bộ quảng cáo trên cùng
        xpath_query = f'//*[@resource-id="tads" or @resource-id="taw" or @resource-id="bottomads"]//*[contains(translate(@text, "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz"), "{td}") or contains(translate(@content-desc, "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz"), "{td}")]'
        els = d.xpath(xpath_query).all()
        if els:
            return els[0] # Trả về element quảng cáo đầu tiên tìm thấy
    except Exception:
        pass
        
    # Cách 2: Nếu XPath lỗi/không hỗ trợ, tìm kiếm thông thường nhưng PHẢI đảm bảo trên màn hình đang có block Ads
    try:
        if _has_ads(d):
            el_desc = d(descriptionContains=target_domain)
            if el_desc.exists:
                return el_desc
            el_text = d(textContains=target_domain)
            if el_text.exists:
                return el_text
    except Exception:
        pass
    return None


def run_chrome_search(d, target_domain, emulator_name, status_signal, stay_time=60,
                      keyword="diệt mối", xpath_timeout=20, clear_chrome=True,
                      stop_check=None):
    """
    Automation click ads trên Chrome thật:
    1. Wake + swipe unlock
    2. Mở Chrome → bỏ qua login screen → bấm Got it
    3. Nhập keyword → Enter
    4. Kiểm tra có Quảng cáo không → nếu không thì restart
    5. Cuộn tìm target_domain trong vùng ads → click
    6. Ở lại trang stay_time giây → thoát
    """
    app_pkg = "com.android.chrome"
    d.wait_timeout = xpath_timeout

    target_success  = 1
    current_success = 0
    needs_setup     = True

    # Giới hạn số lần thử lại tối đa (chống vòng lặp vô hạn)
    max_retries = 3
    current_try = 0

    while current_success < target_success:
        if stop_check and stop_check():
            return

        current_try += 1
        if current_try > max_retries:
            status_signal.emit(emulator_name, f"Failed after {max_retries} retries. Skipping.")
            print(f"[{emulator_name}] Max retries ({max_retries}) reached for '{keyword}'. Aborting current item.")
            break
        try:
            # ── SETUP PHASE ─────────────────────────────────────────
            if needs_setup:
                progress = f"[{current_success+1}/{target_success}]"

                # 1. Wake + unlock
                status_signal.emit(emulator_name, "Waking screen...")
                try:
                    d.screen_on()  # Ép sáng màn hình
                    random_sleep(0.8, 1.5)
                    try:
                        d.unlock() # Hàm mở khoá chuẩn của uiautomator2 (mở khoá vuốt)
                    except:
                        pass
                    # Vuốt mở khoá backup
                    w, h = d.window_size()
                    d.swipe(w // 2, int(h * 0.95), w // 2, int(h * 0.05), duration=0.1)
                    random_sleep(0.8, 1.5)
                except Exception as e:
                    print(f"Wake err: {e}")

                # 2. Clear + mở Chrome
                if clear_chrome:
                    status_signal.emit(emulator_name, f"{progress} Opening Chrome (Clean)...")
                else:
                    status_signal.emit(emulator_name, f"{progress} Opening Chrome (Preserved)...")
                try:
                    d.app_stop(app_pkg)
                    if clear_chrome:
                        d.app_clear(app_pkg)
                except Exception:
                    pass
                d.app_start(app_pkg)
                random_sleep(3, 5)

                # 3. Bỏ qua màn hình đăng nhập (nếu có)
                dismissed = False
                el_dismiss = _wait(d, RID_DISMISS, timeout=2)
                if el_dismiss:
                    print(f"[{emulator_name}] Clicked skip login via resource-id")
                    el_dismiss.click()
                    dismissed = True
                else:
                    for txt in DISMISS_TEXTS:
                        try:
                            el = d(text=txt)
                            if el.wait(timeout=0.5):
                                el.click()
                                dismissed = True
                                break
                        except Exception:
                            pass
                if dismissed:
                    status_signal.emit(emulator_name, f"{progress} Skip login...")
                    random_sleep(0.8, 1.5)

                # 4. Bấm "Got it" / "Tôi hiểu" (nếu có)
                acked = False
                el_ack = _wait(d, RID_ACK, timeout=2)
                if el_ack:
                    el_ack.click()
                    acked = True
                else:
                    for txt in ACK_TEXTS:
                        try:
                            el = d(text=txt)
                            if el.wait(timeout=0.5):
                                el.click()
                                acked = True
                                break
                        except Exception:
                            pass
                if acked:
                    status_signal.emit(emulator_name, f"{progress} Got it...")
                    random_sleep(0.8, 1.5)

                # 4.5. Xử lý popup xin quyền thông báo (Android 13+)
                try:
                    for txt in ["Không cho phép", "Don't allow", "Từ chối", "Deny"]:
                        el_perm = d(text=txt)
                        if el_perm.wait(timeout=0.5):
                            el_perm.click()
                            status_signal.emit(emulator_name, f"{progress} Denied notifications...")
                            random_sleep(0.5, 1.0)
                            break
                except Exception:
                    pass

                # ── BIẾN THỂ MỚI: Mở thẳng link tìm kiếm, KHÔNG CẦN TỰ GÕ SEARCH ──
                status_signal.emit(emulator_name, f"{progress} Loading Search...")
                import urllib.parse
                if keyword.startswith("http"):
                    search_url = keyword
                else:
                    encoded_kw = urllib.parse.quote(keyword)
                    search_url = f"https://www.google.com/search?q={encoded_kw}"
                
                try:
                    d.shell(f"am start -a android.intent.action.VIEW -d \"{search_url}\" {app_pkg}")
                except Exception as e:
                    print(f"[{emulator_name}] Intent open failed: {e}")
                
                random_sleep(5, 8)  # Chờ kết quả tải

                # 6. Xác nhận có quảng cáo không (Chờ tối đa 10s cho web tải)
                status_signal.emit(emulator_name, f"{progress} Waiting for results...")
                has_ads_found = False
                for _ in range(10):
                    if stop_check and stop_check():
                        return
                    if _has_ads(d):
                        has_ads_found = True
                        break
                    random_sleep(0.8, 1.5)

                if not has_ads_found:
                    status_signal.emit(emulator_name, "No Ads -> Restarting...")
                    needs_setup = True
                    random_sleep(2, 4)
                    continue

                needs_setup = False

            # ── FIND & CLICK ALL ADS (scroll → click → stay → back → repeat) ──
            progress = f"[{current_success+1}/{target_success}]"
            if target_domain:
                status_signal.emit(emulator_name, f"{progress} Finding: {target_domain}")
                print(f"\n=======================================================")
                print(f"[{emulator_name}] >>> MỤC TIÊU CẦN Click: '{target_domain}'")
                print(f"=======================================================\n")

                seen_ads = set()
                ads_clicked = 0        # số quảng cáo đã click trong lần search này
                max_scrolls  = 6      # giới hạn scroll tối đa để tránh vòng lặp vô hạn
                scroll_count = 0
                any_found    = False   # có click ít nhất 1 ad không

                while scroll_count < max_scrolls:
                    if stop_check and stop_check():
                        return

                    # -- IN RA CÁC QUẢNG CÁO ĐANG HIỂN THỊ ĐỂ DEBUG --
                    try:
                        ads_els = d.xpath('//*[@resource-id="tads" or @resource-id="taw" or @resource-id="bottomads"]//*[@content-desc!=""]').all()
                        for ad in ads_els:
                            val = ad.info.get("contentDescription", "") or ad.info.get("text", "")
                            if val and len(val) > 4 and val not in seen_ads:
                                seen_ads.add(val)
                                print(f"[{emulator_name}] SEEN AD: {val[:80].strip()}...")
                    except Exception:
                        pass

                    el = _find_domain_in_ads(d, target_domain)
                    if el:
                        # Log ad info
                        try:
                            info = el.info
                            text_val = info.get("text", "")
                            desc_val = info.get("contentDescription", "")
                            print(f"[{emulator_name}] FOUND AD #{ads_clicked+1} -> text: '{text_val}' | desc: '{desc_val}'")
                        except Exception as e:
                            print(f"[{emulator_name}] Could not read ad data: {e}")

                        status_signal.emit(emulator_name, f"{progress} Clicking ad #{ads_clicked+1}...")
                        random_sleep(0.5, 2.0)

                        clicked = False
                        try:
                            bounds = el.info.get("bounds")
                            if bounds:
                                jitter_click(d, bounds, serial=emulator_name)
                            elif hasattr(el, 'click'):
                                el.click()
                            else:
                                d(text=el.info.get('text', '')).click()
                            clicked = True
                        except Exception as ce:
                            print(f"[{emulator_name}] Click err: {ce}")

                        if clicked:
                            any_found = True
                            ads_clicked += 1
                            # ── Ở lại trang theo stay_time ──────────────────
                            actual_stay = stay_time + random.randint(-5, 10)
                            actual_stay = max(stay_time, actual_stay)  # tối thiểu đúng stay_time
                            status_signal.emit(emulator_name, f"{progress} Ad #{ads_clicked} - Stay {actual_stay}s...")
                            simulate_reading(d, actual_stay, stop_check, serial=emulator_name)

                            if stop_check and stop_check():
                                return

                            # ── Back về trang kết quả ────────────────────────
                            status_signal.emit(emulator_name, f"{progress} Back → tìm ad tiếp...")
                            try:
                                d.press("back")
                                random_sleep(2.0, 3.5)  # chờ trang kết quả load lại
                            except Exception:
                                pass
                            # Không tăng scroll_count sau khi back (tiếp tục từ vị trí cũ)
                            continue

                    # Không thấy ad ở vị trí hiện tại → scroll xuống tìm tiếp
                    human_scroll(d, direction="down")
                    random_sleep(0.8, 1.5)
                    scroll_count += 1

                # Kết thúc vòng lặp
                if any_found:
                    current_success += 1
                    status_signal.emit(emulator_name, f"Done {current_success}/{target_success} ({ads_clicked} ads clicked)")
                    needs_setup = True  # Restart search cho lần tiếp theo
                else:
                    status_signal.emit(emulator_name, f"{progress} No ads found → Retry...")
                    needs_setup = True
                    random_sleep(2, 5)


        except Exception as e:
            status_signal.emit(emulator_name, f"Err: {str(e)[:20]}")
            print(f"[{emulator_name}] Error: {e}")
            needs_setup = True
            random_sleep(2, 5)

    status_signal.emit(emulator_name, "All Done")
