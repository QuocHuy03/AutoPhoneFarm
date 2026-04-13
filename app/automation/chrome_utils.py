import time
import uiautomator2 as u2

RID_DISMISS  = "com.android.chrome:id/signin_fre_dismiss_button"   # "Use without an account"
RID_ACK      = "com.android.chrome:id/ack_button"                  # "Got it"

def _wait(d, selector, timeout=2, by="resource-id"):
    try:
        el = d(resourceId=selector) if by == "resource-id" else d.xpath(selector)
        if el.wait(timeout=timeout):
            return el
    except:
        pass
    return None

def dismiss_chrome_setup(d):
    """
    Bỏ qua các màn hình chào mừng Chrome.
    Có 2 loại Chrome khác nhau:
      - Flow A (Chrome mới): Welcome → Accept & continue → Turn on sync? → No thanks
      - Flow B (Chrome cũ): Use without an account → More x2 → Got it
    Sau đó cả 2 flow đều check Notification prompt.
    """
    from app.automation.anti_detect import random_sleep

    used_flow_a = False

    # ── FLOW A: "Welcome to Chrome" → Accept & continue ──────────────
    ACCEPT_TEXTS = [
        "Accept & continue",           # EN
        "Accept and continue",          # EN variant
        "Chấp nhận và tiếp tục",        # VI
        "Đồng ý và tiếp tục",           # VI variant
    ]
    try:
        # Thử resource-id trước
        el_accept = _wait(d, "com.android.chrome:id/terms_accept", timeout=3)
        if el_accept:
            el_accept.click()
            used_flow_a = True
            print("[Chrome Setup] Flow A: Clicked 'Accept & continue' (resource-id)")
            random_sleep(1.5, 2.5)
        else:
            for txt in ACCEPT_TEXTS:
                try:
                    el = d(textContains=txt)
                    if el.wait(timeout=1.0):
                        el.click()
                        used_flow_a = True
                        print(f"[Chrome Setup] Flow A: Clicked '{txt}'")
                        random_sleep(1.5, 2.5)
                        break
                except:
                    pass
    except Exception as e:
        print(f"[Chrome Setup] Accept & continue check error: {e}")

    # Flow A tiếp: "Turn on sync?" → No thanks
    if used_flow_a:
        SYNC_DECLINE_TEXTS = [
            "No thanks",             # EN
            "Không, cảm ơn",        # VI
            "No, thanks",           # EN variant
        ]
        try:
            el_no_sync = _wait(d, "com.android.chrome:id/negative_button", timeout=3)
            if el_no_sync:
                el_no_sync.click()
                print("[Chrome Setup] Flow A: Clicked 'No thanks' for sync (resource-id)")
                random_sleep(1.5, 2.5)
            else:
                for txt in SYNC_DECLINE_TEXTS:
                    try:
                        el = d(textContains=txt)
                        if el.wait(timeout=1.0):
                            el.click()
                            print(f"[Chrome Setup] Flow A: Clicked '{txt}' for sync")
                            random_sleep(1.5, 2.5)
                            break
                    except:
                        pass
        except Exception as e:
            print(f"[Chrome Setup] Turn on sync check error: {e}")

        print("[Chrome Setup] Flow A done → skip Flow B")

    # ── FLOW B: Chrome cũ — chỉ chạy nếu KHÔNG phải Flow A ──────────
    if not used_flow_a:
        print("[Chrome Setup] Using Flow B (old Chrome)")

        # B1. Use without an account
        el_dismiss = _wait(d, RID_DISMISS, timeout=2)
        if el_dismiss:
            el_dismiss.click()
        else:
            for txt in ["Use without an account", "Sử dụng mà không cần tài khoản"]:
                try:
                    el = d(text=txt)
                    if el.wait(timeout=0.5):
                        el.click()
                        break
                except:
                    pass

        random_sleep(1.0, 2.0)

        # B2. "Xem thêm" / "More" — cần bấm 2 lần mới hiện nút Got it
        MORE_TEXTS = ["Xem thêm", "More"]
        for click_num in range(2):
            clicked_more = False
            for txt in MORE_TEXTS:
                try:
                    el = d(textContains=txt)
                    if el.wait(timeout=3):
                        el.click()
                        clicked_more = True
                        print(f"[Chrome Setup] Clicked '{txt}' (lần {click_num + 1}/2)")
                        break
                except:
                    pass
            if not clicked_more:
                try:
                    el = d(resourceId="com.android.chrome:id/more_button")
                    if el.wait(timeout=1.5):
                        el.click()
                        clicked_more = True
                        print(f"[Chrome Setup] Clicked more_button (lần {click_num + 1}/2)")
                except:
                    pass
            if clicked_more:
                random_sleep(1.0, 2.0)
            else:
                print(f"[Chrome Setup] Không tìm thấy nút Xem thêm/More (lần {click_num + 1}/2)")
                random_sleep(0.5, 1.0)

        random_sleep(0.5, 1.0)

        # B3. Ack button (Got it)
        el_ack = _wait(d, RID_ACK, timeout=3)
        if el_ack:
            el_ack.click()
        else:
            for txt in ["Got it", "Tôi hiểu", "Tiếp tục", "OK"]:
                try:
                    el = d(text=txt)
                    if el.wait(timeout=1.0):
                        el.click()
                        print(f"[Chrome Setup] Clicked '{txt}'")
                        break
                except:
                    pass

    # ── CHUNG: Notification prompt (Android 13+) ─────────────────────
    try:
        for txt in ["Không cho phép", "Don't allow", "Từ chối", "Deny"]:
            el_perm = d(text=txt)
            if el_perm.wait(timeout=0.5):
                el_perm.click()
                print(f"[Chrome Setup] Dismissed notification: '{txt}'")
                break
    except:
        pass

    # ── CHUNG: Popup "Quyền riêng tư trong quảng cáo trên Chrome" ───
    dismiss_ad_privacy(d)

def dismiss_ad_privacy(d):
    """
    Dismiss popup "Quyền riêng tư trong quảng cáo trên Chrome" / "Ad privacy in Chrome".
    Logic: Bấm "Xem thêm"/"More" tối đa 2 lần. Nếu lần 1 không còn "Xem thêm" thì
    bấm "Tôi hiểu"/"Got it" luôn.
    """
    from app.automation.anti_detect import random_sleep

    AD_PRIVACY_TEXTS = [
        "Quyền riêng tư trong quảng cáo",  # VI
        "Ad privacy",                        # EN
        "Privacy in ads",                    # EN variant
    ]

    # Check xem popup ad privacy có hiện không
    found = False
    try:
        for txt in AD_PRIVACY_TEXTS:
            el = d(textContains=txt)
            if el.wait(timeout=2):
                found = True
                print(f"[Chrome Setup] Phát hiện popup Ad Privacy: '{txt}'")
                break
    except:
        pass

    if not found:
        return

    MORE_TEXTS = ["Xem thêm", "More"]
    UNDERSTAND_TEXTS = ["Tôi hiểu", "Got it", "I understand", "OK"]

    # Bấm "Xem thêm" tối đa 2 lần
    for click_num in range(3):
        clicked_more = False
        for txt in MORE_TEXTS:
            try:
                el = d(textContains=txt)
                if el.wait(timeout=2):
                    el.click()
                    clicked_more = True
                    print(f"[Chrome Setup] Ad Privacy: Clicked '{txt}' (lần {click_num + 1}/2)")
                    random_sleep(1.0, 2.0)
                    break
            except:
                pass

        if not clicked_more:
            # Không còn "Xem thêm" → bấm "Tôi hiểu" luôn
            print(f"[Chrome Setup] Ad Privacy: Không còn 'Xem thêm', tìm 'Tôi hiểu'")
            break

    # Bấm "Tôi hiểu" / "Got it"
    random_sleep(0.5, 1.0)
    for txt in UNDERSTAND_TEXTS:
        try:
            el = d(textContains=txt)
            if el.wait(timeout=3):
                el.click()
                print(f"[Chrome Setup] Ad Privacy: Clicked '{txt}'")
                random_sleep(1.0, 1.5)
                return
        except:
            pass

    # Fallback: thử resource-id ack_button
    try:
        el = d(resourceId=RID_ACK)
        if el.wait(timeout=2):
            el.click()
            print("[Chrome Setup] Ad Privacy: Clicked ack_button (fallback)")
    except:
        pass


def dismiss_location_popup(d, emulator_name=""):
    """
    Xử lý 2 loại popup vị trí của Chrome / Google Search:
      A. Chrome geolocation permission ('www.google.com muốn sử dụng thông tin vị trí')
         → BẤM 'Cho phép lần này' để Google nhận được fake GPS từ Lexa.
      B. Google Search 'Bạn có muốn xem kết quả ở gần vị trí của mình hơn không?'
         → BẤM 'Để sau' (đã grant geolocation rồi nên không cần popup này nữa).
    """
    ALLOW_GEO_TEXTS = [
        "Cho phép mỗi khi truy cập trang web",  # permanent grant - ưu tiên cao nhất
        "Allow on every visit",
        "Cho phép lần này",
        "Allow this time",
        "Allow while using the app",
        "While using the app",
        "Allow",
    ]
    DISMISS_NEAR_TEXTS = [
        "Để sau",
        "Not now",
        "No thanks",
    ]
    try:
        for txt in ALLOW_GEO_TEXTS:
            el = d(text=txt)
            if el.wait(timeout=1.2):
                el.click()
                print(f"[{emulator_name}] Allowed Chrome geolocation: '{txt}'")
                time.sleep(0.6)
                break

        for txt in DISMISS_NEAR_TEXTS:
            el = d(text=txt)
            if el.wait(timeout=1.0):
                el.click()
                print(f"[{emulator_name}] Dismissed 'near you' popup: '{txt}'")
                return True
    except Exception as e:
        print(f"[{emulator_name}] Location popup handle error: {e}")
    return False

def wake_and_unlock(d, emulator_name="", status_signal=None):
    """Bật sáng màn hình và vuốt mở khóa (nếu dùng swipe lướt lên)"""
    from app.automation.anti_detect import random_sleep
    if status_signal:
        status_signal.emit(emulator_name, "Waking screen...")
    try:
        d.screen_on()
        random_sleep(0.8, 1.5)
        try:
            d.unlock() # Thử mở khóa chuẩn bằng uiautomator2
        except:
            pass
        # Backup: Vuốt từ dưới lên trên
        w, h = d.window_size()
        d.swipe(w // 2, int(h * 0.95), w // 2, int(h * 0.05), duration=0.1)
        random_sleep(0.8, 1.5)
    except Exception as e:
        print(f"[{emulator_name}] Wake up error: {e}")

def handle_proxy_auth(d, proxy_string, emulator_name="", status_signal=None):
    """
    Xử lý popup proxy authentication của Chrome nếu proxy có dạng ip:port:user:pass
    """
    if not proxy_string or proxy_string.count(":") < 2:
        return
        
    parts = proxy_string.split(":")
    if len(parts) >= 4:
        user = parts[2]
        pwd = parts[3]
    else:
        return # Khong co user/pass
    
    from app.automation.anti_detect import random_sleep
    try:
        # Chờ 1 chút để popup có thể hiện lên
        edits = d(className="android.widget.EditText")
        # Timeout 5s để xem popup proxy có hiện không
        if edits.wait(timeout=5.0) and len(edits) >= 2:
            # Kiểm tra xem có vẻ là dialog proxy auth không (thường đi kèm nút Cancel/Log in)
            if not d(className="android.widget.Button").exists:
                return
                
            if status_signal:
                status_signal.emit(emulator_name, "Điền Proxy Auth...")
            
            # Điền username (ô đầu tiên ở proxy popup)
            edits[0].set_text(user)
            random_sleep(0.5, 1.0)
            
            # Điền password (ô thứ hai)
            edits[1].set_text(pwd)
            random_sleep(0.5, 1.0)
            
            # Click nút xác nhận
            for btn_txt in ["Sign in", "Sign In", "Đăng nhập", "Đăng Nhập", "Log in", "Log In", "Login", "OK", "Ok"]:
                btn = d(className="android.widget.Button", textContains=btn_txt)
                if btn.exists:
                    btn.click()
                    random_sleep(1, 2)
                    print(f"[{emulator_name}] Đã click '{btn_txt}' trong Proxy Auth")
                    break
                    
            print(f"[{emulator_name}] Đã xử lý Proxy Auth")
    except Exception as e:
        print(f"[{emulator_name}] Lỗi kiểm tra Proxy Auth: {e}")

