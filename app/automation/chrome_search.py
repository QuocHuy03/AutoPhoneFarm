import time
import random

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
                      keyword="diệt mối", xpath_timeout=20,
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

    while current_success < target_success:
        if stop_check and stop_check():
            return
        try:
            # ── SETUP PHASE ─────────────────────────────────────────
            if needs_setup:
                progress = f"[{current_success+1}/{target_success}]"

                # 1. Wake + unlock
                status_signal.emit(emulator_name, "Waking screen...")
                try:
                    d.screen_on()  # Ép sáng màn hình
                    time.sleep(1)
                    try:
                        d.unlock() # Hàm mở khoá chuẩn của uiautomator2 (mở khoá vuốt)
                    except:
                        pass
                    # Vẫn vuốt thêm 1 cái tạt cực mạnh từ sát đáy (95%) lên đỉnh (5%) với tốc độ siêu nhanh (0.1) làm backup
                    w, h = d.window_size()
                    d.swipe(w // 2, int(h * 0.95), w // 2, int(h * 0.05), duration=0.1)
                    time.sleep(1)
                except Exception as e:
                    print(f"Wake err: {e}")

                # 2. Clear + mở Chrome
                status_signal.emit(emulator_name, f"{progress} Opening Chrome...")
                try:
                    d.app_stop(app_pkg)
                    d.app_clear(app_pkg)
                except Exception:
                    pass
                d.app_start(app_pkg)
                time.sleep(3)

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
                    time.sleep(1)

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
                    time.sleep(1)

                # 5. Click search box → nhập keyword → Enter
                status_signal.emit(emulator_name, f"{progress} Searching: {keyword}")
                el_search = _wait(d, RID_SEARCHBOX, timeout=xpath_timeout)
                if not el_search:
                    for rid in [RID_URLBAR, "com.android.chrome:id/url_bar"]:
                        el_search = _wait(d, rid, timeout=5)
                        if el_search:
                            break
                if not el_search:
                    for hint in ["Search or type URL", "Tìm kiếm hoặc nhập URL"]:
                        try:
                            el = d(text=hint)
                            if el.exists:
                                el_search = el
                                break
                        except Exception:
                            pass
                if not el_search:
                    status_signal.emit(emulator_name, "Search box not found, retry...")
                    needs_setup = True
                    time.sleep(2)
                    continue

                el_search.click()
                time.sleep(0.5)
                d.send_keys(keyword, clear=True)
                time.sleep(0.3)
                d.press("enter")
                time.sleep(5)  # Chờ kết quả tải

                # 6. Xác nhận có quảng cáo không (Chờ tối đa 10s cho web tải)
                status_signal.emit(emulator_name, f"{progress} Waiting for results...")
                has_ads_found = False
                for _ in range(10):
                    if stop_check and stop_check():
                        return
                    if _has_ads(d):
                        has_ads_found = True
                        break
                    time.sleep(1)

                if not has_ads_found:
                    status_signal.emit(emulator_name, "No Ads -> Restarting...")
                    needs_setup = True
                    time.sleep(2)
                    continue

                needs_setup = False

            # ── FIND DOMAIN IN ADS ───────────────────────────────────
            progress = f"[{current_success+1}/{target_success}]"
            if target_domain:
                status_signal.emit(emulator_name, f"{progress} Finding: {target_domain}")
                print(f"\n=======================================================")
                print(f"[{emulator_name}] >>> MỤC TIÊU CẦN Click: '{target_domain}'")
                print(f"=======================================================\n")
                found = False

                seen_ads = set()

                for i in range(20):
                    if stop_check and stop_check():
                        return

                    # -- IN RA CÁC QUẢNG CÁO ĐANG HIỂN THỊ ĐỂ DEBUG --
                    try:
                        ads_els = d.xpath('//*[@resource-id="tads" or @resource-id="taw" or @resource-id="bottomads"]//*[@content-desc!=""]').all()
                        for ad in ads_els:
                            val = ad.info.get("contentDescription", "") or ad.info.get("text", "")
                            if val and len(val) > 4 and val not in seen_ads:
                                seen_ads.add(val)
                                # Lấy 80 kí tự đầu cho gọn log
                                print(f"[{emulator_name}] SEEN AD: {val[:80].strip()}...")
                    except Exception:
                        pass
                    # ----------------------------------------------------

                    el = _find_domain_in_ads(d, target_domain)
                    if el:
                        # Trích xuất dữ liệu log
                        try:
                            info = el.info
                            text_val = info.get("text", "")
                            desc_val = info.get("contentDescription", "")
                            print(f"[{emulator_name}] FOUND AD DATA -> text: '{text_val}' | desc: '{desc_val}'")
                        except Exception as e:
                            print(f"[{emulator_name}] Could not read ad data: {e}")

                        status_signal.emit(emulator_name, f"{progress} Found! Clicking...")
                        try:
                            # Do Chrome WebView thỉnh thoảng nuốt click của Object nên ta tính toạ độ center và click cứng.
                            bounds = el.info.get("bounds")
                            if bounds:
                                cx = (bounds["left"] + bounds["right"]) // 2
                                cy = (bounds["top"] + bounds["bottom"]) // 2
                                print(f"[{emulator_name}] Execute hard-click at {cx}, {cy}")
                                d.click(cx, cy)
                            elif hasattr(el, 'click'):
                                el.click()
                            else:
                                d(text=el.info.get('text', '')).click()
                            
                            found = True
                            break
                        except Exception as ce:
                            print(f"Click err: {ce}")
                            found = False
                            break

                    # Cuộn MẠNH tay hơn ~40% màn hình 
                    # Kéo từ y=0.75 lên y=0.35
                    try:
                        w, h = d.window_size()
                        d.swipe(w // 2, int(h * 0.75), w // 2, int(h * 0.35), duration=0.3)
                    except Exception as swipe_err:
                        print(f"[{emulator_name}] Swipe warning (system overlay?): {swipe_err}")
                    time.sleep(1.0) # Đợi tải content


                if found:
                    # Ở lại trang, thao tác ngẫu nhiên
                    status_signal.emit(emulator_name, f"{progress} Simulating {stay_time}s...")
                    time.sleep(3)
                    start = time.time()
                    while time.time() - start < stay_time:
                        if stop_check and stop_check():
                            return
                        action = random.choice(["up", "down", "idle", "idle"])
                        try:
                            if action == "up":
                                d.swipe_ext("up", scale=random.uniform(0.2, 0.5))
                            elif action == "down":
                                d.swipe_ext("down", scale=random.uniform(0.2, 0.4))
                        except Exception:
                            pass
                        time.sleep(random.randint(2, 5))

                    current_success += 1
                    status_signal.emit(emulator_name, f"Done {current_success}/{target_success}")
                    needs_setup = True  # Restart cho lần tiếp theo

                else:
                    status_signal.emit(emulator_name, f"{progress} Not found → Retry...")
                    needs_setup = True
            else:
                # Không có target domain → đếm là xong
                current_success = target_success

        except Exception as e:
            status_signal.emit(emulator_name, f"Err: {str(e)[:20]}")
            print(f"[{emulator_name}] Error: {e}")
            needs_setup = True
            time.sleep(2)

    status_signal.emit(emulator_name, "All Done")
