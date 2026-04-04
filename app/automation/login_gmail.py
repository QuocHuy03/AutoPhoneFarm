import time
import requests
from app.automation.anti_detect import human_type, random_sleep

# ─────────────────────────────────────────────────────────────────
#  CONSTANTS
# ─────────────────────────────────────────────────────────────────
RID_DISMISS  = "com.android.chrome:id/signin_fre_dismiss_button"
RID_ACK      = "com.android.chrome:id/ack_button"

def _wait(d, selector, timeout=6, by="resource-id"):
    try:
        el = d(resourceId=selector) if by == "resource-id" else d.xpath(selector)
        if el.wait(timeout=timeout):
            return el
    except:
        pass
    return None

def run_login_gmail(d, account_data, emulator_name, status_signal, xpath_timeout=20, stop_check=None):
    """
    1. Clear & Open Chrome (always clean Chrome to ensure no account is logged in).
    2. Go to Google Login.
    3. Input Email & Password & Recovery.
    """
    app_pkg = "com.android.chrome"
    d.wait_timeout = xpath_timeout

    # Parse account (Email|Password|Recovery|2FA)
    parts = account_data.split("|")
    email = parts[0].strip() if len(parts) > 0 else ""
    password = parts[1].strip() if len(parts) > 1 else ""
    recovery = ""
    secret_2fa = ""
    
    for p in parts[2:]:
        p = p.strip()
        if "@" in p:
            recovery = p
        elif p:
            secret_2fa = p

    if not email or not password:
        status_signal.emit(emulator_name, "Thiếu Email/Pass")
        print(f"[{emulator_name}] Missing email or password in: {account_data}")
        return

    try:
        status_signal.emit(emulator_name, "Bắt đầu Login Gmail...")
        
        # 1. Wake + unlock
        try:
            d.screen_on()
            random_sleep(0.8, 1.5)
            w, h = d.window_size()
            d.swipe(w // 2, int(h * 0.95), w // 2, int(h * 0.05), duration=0.1)
            random_sleep(0.8, 1.5)
        except:
            pass

        # 2. Clear Chrome (Always clear for fresh login)
        status_signal.emit(emulator_name, "Dọn dẹp Chrome...")
        try:
            d.app_stop(app_pkg)
            d.app_clear(app_pkg)
        except:
            pass
        d.app_start(app_pkg)
        random_sleep(3, 5)

        if stop_check and stop_check(): return

        # 3. Dismiss Chrome setup
        el_dismiss = _wait(d, RID_DISMISS, timeout=2)
        if el_dismiss: el_dismiss.click()
        else:
            for txt in ["Use without an account", "Sử dụng mà không cần tài khoản"]:
                try:
                    el = d(text=txt)
                    if el.wait(timeout=0.5):
                        el.click()
                        break
                except: pass

        el_ack = _wait(d, RID_ACK, timeout=2)
        if el_ack: el_ack.click()
        else:
            for txt in ["Got it", "Tôi hiểu", "Tiếp tục", "OK"]:
                try:
                    el = d(text=txt)
                    if el.wait(timeout=0.5):
                        el.click()
                        break
                except: pass
        
        # Handle notification prompt
        try:
            for txt in ["Không cho phép", "Don't allow", "Từ chối", "Deny"]:
                el_perm = d(text=txt)
                if el_perm.wait(timeout=0.5):
                    el_perm.click()
                    break
        except: pass

        if stop_check and stop_check(): return

        # 4. Navigate to Login Page
        status_signal.emit(emulator_name, "Mở trang đăng nhập...")
        d.shell(f"am start -a android.intent.action.VIEW -d \"https://accounts.google.com/ServiceLogin\" {app_pkg}")
        random_sleep(5, 8)

        # Xử lý Bottom Sheet "Đăng nhập vào Chrome" (Account Picker) nếu nó hiên lên
        try:
            # Ưu tiên theo ID trước, sau đó fallback theo text đa ngôn ngữ
            picker_dismiss = d.xpath('//android.widget.Button[contains(@resource-id, "account_picker_dismiss_button") or contains(@text, "Bỏ qua") or contains(@text, "Dismiss") or contains(@text, "Skip") or contains(@text, "No thanks")]')
            if picker_dismiss.exists:
                picker_dismiss.click()
                random_sleep(2, 4)
        except: pass

        # 5. Enter Email
        status_signal.emit(emulator_name, "Nhập Email...")
        email_input_found = False
        
        try:
            # Chờ sự xuất hiện của ô EditText nhập Email
            email_el = d.xpath('//android.widget.EditText[@resource-id="identifierId"] | //android.widget.EditText')
            if email_el.wait(timeout=10.0):
                email_el.click()
                email_el.set_text("") # Xoá trắng thay vì gọi clear_text() của uiobject
                d.send_keys(email, clear=False)
                d.press('enter')
                email_input_found = True
        except Exception as e:
            print(f"[{emulator_name}] Lỗi khi nhập Email: {e}")

        if not email_input_found:
            status_signal.emit(emulator_name, "Lỗi: Không thấy ô Email")
            return
        
        random_sleep(3, 5)
        if stop_check and stop_check(): return

        # 6. Enter Password
        status_signal.emit(emulator_name, "Nhập Password...")
        pwd_input_found = False
        try:
            for _ in range(3):
                pwd_el = d.xpath('//android.widget.EditText[@resource-id="password" or @password="true"] | //android.widget.EditText[contains(@resource-id, "Passwd")] | //android.widget.EditText')
                if pwd_el.exists:
                    pwd_el.click()
                    pwd_el.set_text("")
                    d.send_keys(password, clear=False)
                    d.press('enter')
                    pwd_input_found = True
                    break
                random_sleep(2, 3)
        except Exception as e:
            print(f"[{emulator_name}] Lỗi khi nhập Password: {e}")

        # Click Next for Password
        try:
            next_btn = d.xpath('//android.widget.Button[contains(@text, "Next") or contains(@text, "Tiếp theo") or contains(@text, "Tiếp")]')
            if next_btn.exists:
                next_btn.click()
                random_sleep(3, 5)
        except: pass

        if not pwd_input_found:
            status_signal.emit(emulator_name, "Lỗi: Không thấy ô Password")
            return

        random_sleep(5, 7)
        if stop_check and stop_check(): return

        # Xử lý 2FA nếu có
        try:
            totp_pin = d.xpath('//android.widget.EditText[@resource-id="totpPin"]')
            if totp_pin.wait(timeout=3.0):
                if secret_2fa:
                    status_signal.emit(emulator_name, "Lấy mã 2FA...")
                    try:
                        url = f"https://2fa.live/tok/{secret_2fa}"
                        resp = requests.get(url, timeout=10)
                        if resp.status_code == 200:
                            data = resp.json()
                            token = data.get("token")
                            if token:
                                totp_pin.click()
                                random_sleep(0.5, 1)
                                d.send_keys(token, clear=True)
                                d.press('enter')
                                random_sleep(2, 4)
                                
                                # Click Next for 2FA
                                next_btn = d.xpath('//android.widget.Button[contains(@text, "Next") or contains(@text, "Tiếp theo") or contains(@text, "Tiếp")]')
                                if next_btn.exists:
                                    next_btn.click()
                                    random_sleep(3, 5)
                            else:
                                print(f"[{emulator_name}] Lỗi API 2FA: {data}")
                    except Exception as e:
                        print(f"[{emulator_name}] Lỗi gọi API 2fa.live: {e}")
                else:
                    status_signal.emit(emulator_name, "Bị hỏi 2FA (không có secret)")
                    print(f"[{emulator_name}] Hỏi 2FA nhưng không có secret_2fa.")
        except Exception as e:
            print(f"[{emulator_name}] Lỗi check 2FA: {e}")

        # 7. Post-login actions (Recovery / Add home address / Agree to terms)
        status_signal.emit(emulator_name, "Xử lý sau đăng nhập...")
        
        # Check if login success by seeing if we are at myaccount or google homepage,
        # or checking for "I agree", etc.
        for _ in range(3):
            # "I agree" / "Tôi đồng ý"
            try:
                agree = d.xpath('//android.widget.Button[contains(@text, "I agree") or contains(@text, "Tôi đồng ý")]')
                if agree.exists:
                    agree.click()
                    random_sleep(4, 6)
            except: pass

            # Recovery email prompt
            if recovery:
                try:
                    # Sometimes it asks to confirm recovery email
                    rec_btn = d.xpath('//android.view.View[contains(@text, "Confirm your recovery email") or contains(@text, "Xác nhận email khôi phục")]')
                    if rec_btn.exists:
                        rec_btn.click()
                        random_sleep(2, 3)
                        
                        rec_input = d(className="android.widget.EditText")
                        if rec_input.exists:
                            rec_input.click()
                            rec_input.set_text("")
                            d.send_keys(recovery, clear=False)
                            d.press('enter')
                            random_sleep(2, 4)
                            try:
                                next_rec = d.xpath('//android.widget.Button[contains(@text, "Next") or contains(@text, "Tiếp theo")]')
                                if next_rec.exists: next_rec.click()
                            except: pass
                except: pass
            
            # Not now / Để sau
            try:
                not_now = d.xpath('//*[contains(@text, "Not now") or contains(@text, "Để sau") or contains(@text, "Skip") or contains(@text, "Bỏ qua")]')
                if not_now.exists:
                    not_now.click()
                    random_sleep(2, 4)
            except: pass

            # Cancel / Hủy (thường xuất hiện sau 2FA hoặc Passkey)
            try:
                cancel_btn = d.xpath('//android.widget.Button[contains(@text, "Cancel") or contains(@content-desc, "Cancel") or contains(@text, "Hủy") or contains(@content-desc, "Hủy")]')
                if cancel_btn.exists:
                    cancel_btn.click()
                    random_sleep(2, 4)
            except: pass

            # Skip / Bỏ qua (thường xuất hiện màn cài Passkey)
            try:
                skip_btn = d.xpath('//android.widget.Button[contains(@content-desc, "Skip") or contains(@text, "Skip") or contains(@content-desc, "Bỏ qua") or contains(@text, "Bỏ qua")]')
                if skip_btn.exists:
                    skip_btn.click()
                    random_sleep(2, 4)
            except: pass

            random_sleep(2, 3)

        # Kiểm tra trạng thái login thành công hay thất bại
        status_signal.emit(emulator_name, "Kiểm tra kết quả...")
        
        # Mở trang tài khoản Google để chắc chắn hiển thị Email
        d.shell(f"am start -a android.intent.action.VIEW -d \"https://myaccount.google.com/\" {app_pkg}")
        random_sleep(5, 7)

        try:
            check_email = d.xpath(f'//*[@text="{email}"]')
            if check_email.wait(timeout=5.0):
                status_signal.emit(emulator_name, "Login Thành Công ✓")
                print(f"[{emulator_name}] Gmail login thành công: {email}")
            else:
                status_signal.emit(emulator_name, "Login Thất Bại ✗")
                print(f"[{emulator_name}] Gmail login thất bại (Không thấy {email} trên màn hình)")
        except Exception as e:
            status_signal.emit(emulator_name, "Lỗi kiểm tra kết quả")
            print(f"[{emulator_name}] Lỗi check email: {e}")

    except Exception as e:
        status_signal.emit(emulator_name, f"Lỗi Login: {str(e)[:15]}")
        print(f"[{emulator_name}] Login Gmail error: {e}")

