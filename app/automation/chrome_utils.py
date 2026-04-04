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

