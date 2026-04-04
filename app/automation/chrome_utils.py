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
    """Bỏ qua nhanh các màn hình chào mừng, Got it, và xin quyền thông báo của Chrome"""
    # 1. Use without an account (Setup)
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
            except: pass

    # 2. Ack button (Got it)
    el_ack = _wait(d, RID_ACK, timeout=1.5)
    if el_ack: 
        el_ack.click()
    else:
        for txt in ["Got it", "Tôi hiểu", "Tiếp tục", "OK"]:
            try:
                el = d(text=txt)
                if el.wait(timeout=0.5):
                    el.click()
                    break
            except: pass
    
    # 3. Notification prompt (Android 13+)
    try:
        for txt in ["Không cho phép", "Don't allow", "Từ chối", "Deny"]:
            el_perm = d(text=txt)
            if el_perm.wait(timeout=0.5):
                el_perm.click()
                break
    except: pass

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
