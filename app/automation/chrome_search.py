import time
import uiautomator2 as u2
import random

def run_chrome_search(d, target_domain, emulator_name, status_signal, stay_time=60, keyword="diệt mối", xpath_timeout=20, repeat_count=1, stop_check=None):
    """
    Specific automation logic for Chrome search and domain finding.
    Supports auto-retry setup if domain is not found.
    """
    app_package_name = "com.android.chrome"
    
    target_success = repeat_count # Run multiple times
    current_success = 0
    # consecutive_failures removed -> Infinite retry until success

    # Flag to indicate if we need to (re)start the browser and search
    needs_setup = True

    d.wait_timeout = xpath_timeout

    while current_success < target_success:
        if stop_check and stop_check():
            print(f"[{emulator_name}] Search loop stopped.")
            return
        # Loop forever until success
        try:
            if needs_setup:
                # --- START SETUP PHASE ---
                status_signal.emit(emulator_name, "Cleaning Chrome...")
                try:
                    d.app_stop(app_package_name)
                    d.app_clear(app_package_name)
                except Exception as e:
                    print(f"Cleanup error: {e}")
                
                status_signal.emit(emulator_name, "Opening Chrome...")
                d.app_start(app_package_name)
                
                # Bước 1: Bỏ qua màn hình đăng nhập
                if d.xpath('//*[@text="Sử dụng mà không cần tài khoản"]').wait(xpath_timeout):
                    status_signal.emit(emulator_name, "Bypassing login...")
                    d.xpath('//*[@text="Sử dụng mà không cần tài khoản"]').click()
                    
                # Bước 2: Bấm "Xem thêm" (nếu có) rồi mới bấm "Tôi hiểu"
                if d.xpath('//*[@text="Xem thêm"]').wait(5):
                    status_signal.emit(emulator_name, "Clicking See more...")
                    d.xpath('//*[@text="Xem thêm"]').click()

                if d.xpath('//*[@text="Tôi hiểu"]').wait(5):
                    status_signal.emit(emulator_name, "Clicking Got it...")
                    d.xpath('//*[@text="Tôi hiểu"]').click()

                # Bước 3: Vào ip.me trước để kiểm tra IP/Proxy
                url_bar_initial = '//*[@text="Tìm kiếm hoặc nhập URL"]'
                if d.xpath(url_bar_initial).wait(xpath_timeout):
                    status_signal.emit(emulator_name, f"[{current_success+1}/{target_success}] Checking IP...")
                    d.xpath(url_bar_initial).click()
                    d.send_keys("ip.me", clear=True)
                    d.press("enter")
                    time.sleep(5)  # Đợi trang ip.me tải
                
                # Bước 4: Tìm kiếm keyword
                status_signal.emit(emulator_name, f"[{current_success+1}/{target_success}] Search: {keyword}")
                url_bar_active = '//*[@resource-id="com.android.chrome:id/url_bar"]'
                if d.xpath(url_bar_active).wait(xpath_timeout):
                    # Ultra-Robust Clear: Clear + Explicit overwrite
                    try:
                        node = d(resourceId="com.android.chrome:id/url_bar")
                        if node.exists:
                            node.click()
                            time.sleep(0.5)
                            node.clear_text()
                            time.sleep(0.2)
                            # Extra safety: backspaces
                            for _ in range(5): d.press("backspace")
                            
                            time.sleep(0.2)
                            node.set_text(keyword) 
                        else:
                             d.xpath(url_bar_active).set_text(keyword)
                    except Exception as e:
                        print(f"Aggressive clear error: {e}")
                        d.xpath(url_bar_active).set_text(keyword)

                    time.sleep(0.5)
                    d.press("enter")
                    time.sleep(5) # Wait for results

                    # Check if "Kết quả được tài trợ" exists in current view
                    status_signal.emit(emulator_name, f"[{current_success+1}/{target_success}] Verifying Ads...")
                    if not d.xpath('//*[@text="Kết quả được tài trợ"]').exists:
                        status_signal.emit(emulator_name, f"No Ads -> Restarting...")
                        needs_setup = True
                        continue
                
                needs_setup = False
            
            # --- START FIND DOMAIN PHASE ---
            if target_domain:
                status_signal.emit(emulator_name, f"[{current_success+1}/{target_success}] Find: {target_domain}")
                
                # Faster detection: Cache the XPath
                domain_xpath = (
                    f"//*[contains(translate(@text, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{target_domain.lower()}') "
                    f"or contains(translate(@content-desc, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{target_domain.lower()}')]"
                )
                
                found = False
                # Scroll loop: Fluid and Stable
                for i in range(20):
                    if stop_check and stop_check(): return
                    try:
                        el = d.xpath(domain_xpath)
                        if el.exists:
                            status_signal.emit(emulator_name, f"[{current_success+1}/{target_success}] Found! Clicking...")
                            el.click()
                            found = True
                            break
                        
                        # --- TURBO SCROLL ---
                        # Increased scale for more distance, duration for speed, less sleep
                        d.swipe_ext("up", scale=0.7, duration=0.3)
                        time.sleep(0.6)
                    except Exception as scroll_err:
                        print(f"Scroll Err: {scroll_err}")
                        time.sleep(0.5)

                if found:
                    status_signal.emit(emulator_name, f"[{current_success+1}/{target_success}] Simulating...")
                    time.sleep(5) 
                    
                    start_time = time.time()
                    while time.time() - start_time < stay_time:
                        if stop_check and stop_check(): return
                        action = random.choice(["up", "down", "click", "idle"])
                        try:
                            if action == "up":
                                d.swipe_ext("up", scale=random.uniform(0.3, 0.6))
                            elif action == "down":
                                d.swipe_ext("down", scale=random.uniform(0.3, 0.6))
                            elif action == "click":
                                w, h = d.window_size()
                                d.click(random.randint(int(w*0.2), int(w*0.8)), random.randint(int(h*0.4), int(h*0.6)))
                            else:
                                time.sleep(random.randint(2, 4))
                        except: pass
                        time.sleep(random.randint(3, 6))
                    
                    current_success += 1
                    status_signal.emit(emulator_name, f"Done Repetition {current_success}")
                    needs_setup = True # Restart for next repetition

                else:
                    status_signal.emit(emulator_name, f"Not Found -> Retrying...")
                    needs_setup = True
            else:
                 current_success = target_success

        except Exception as e:
            status_signal.emit(emulator_name, f"Err: {str(e)[:15]}")
            needs_setup = True
            time.sleep(2)
            
    status_signal.emit(emulator_name, "All Repeats Done")
