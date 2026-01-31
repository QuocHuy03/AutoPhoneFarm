import time
import uiautomator2 as u2
import random

def run_chrome_search(d, target_domain, emulator_name, status_signal, stay_time=60, keyword="diệt mối", xpath_timeout=20):
    """
    Specific automation logic for Chrome search and domain finding.
    Supports auto-retry setup if domain is not found.
    """
    app_package_name = "com.android.chrome"
    
    target_success = 1 # Only find once
    current_success = 0
    # consecutive_failures removed -> Infinite retry until success

    # Flag to indicate if we need to (re)start the browser and search
    needs_setup = True

    d.wait_timeout = xpath_timeout

    while current_success < target_success:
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
                    status_signal.emit(emulator_name, "Checking IP (ip.me)...")
                    d.xpath(url_bar_initial).click()
                    d.send_keys("ip.me", clear=True)
                    d.press("enter")
                    time.sleep(5)  # Đợi trang ip.me tải
                
                # Bước 4: Tìm kiếm keyword
                url_bar_active = '//*[@resource-id="com.android.chrome:id/url_bar"]'
                if d.xpath(url_bar_active).wait(xpath_timeout):
                    status_signal.emit(emulator_name, f"Searching: {keyword}")
                    d.xpath(url_bar_active).click()
                    time.sleep(1)
                    
                    # Robust Clear & Type
                    try:
                        d.xpath(url_bar_active).set_text(keyword)
                    except:
                        d.xpath(url_bar_active).click()
                        d.send_keys(keyword, clear=True)

                    time.sleep(1)
                    d.press("enter")
                    status_signal.emit(emulator_name, "Search Done")
                    time.sleep(3) # Wait for results
                
                needs_setup = False
            
            # --- START FIND DOMAIN PHASE ---
            if target_domain:
                status_signal.emit(emulator_name, f"Finding {target_domain}...")
                
                found = False
                # Scroll loop
                for _ in range(25): # Tăng số lần scroll
                    try:
                        el = d.xpath(f'//*[contains(@text, "{target_domain}")]')
                        if el.exists:
                            status_signal.emit(emulator_name, f"Found Domain!")
                            time.sleep(1) 
                            el.click()
                            found = True
                            break
                        
                        d.swipe_ext("up", scale=0.6)
                        time.sleep(1.5)
                    except Exception as swipe_err:
                        print(f"Swipe Error: {swipe_err}")
                        raise swipe_err

                if found:
                    consecutive_failures = 0
                    
                    # Chế độ thường: Đợi load và mô phỏng lướt web
                    status_signal.emit(emulator_name, f"Loading Website...")
                    time.sleep(10) 
                    
                    # Mô phỏng hành vi
                    status_signal.emit(emulator_name, f"Simulating ({stay_time}s)...")
                    start_time = time.time()
                    while time.time() - start_time < stay_time:
                        current_elapsed = int(time.time() - start_time)
                        action = random.choice(["up", "down", "click"])
                        try:
                            if action == "up":
                                d.swipe_ext("up", scale=random.uniform(0.3, 0.7))
                            elif action == "down":
                                d.swipe_ext("down", scale=random.uniform(0.3, 0.7))
                            elif action == "click":
                                width, height = d.window_size()
                                x = random.randint(int(width*0.2), int(width*0.8))
                                y = random.randint(int(height*0.3), int(height*0.7))
                                d.click(x, y)
                        except:
                            pass 
                        
                        time.sleep(random.randint(3, 7))
                    
                    status_signal.emit(emulator_name, "Simulation Done")
                    current_success += 1

                else:
                    # NOT FOUND -> Force Setup
                    status_signal.emit(emulator_name, f"Not Found -> Retrying...")
                    needs_setup = True
            else:
                 current_success = target_success # Finish

        except Exception as e:
            status_signal.emit(emulator_name, f"Err: {str(e)[:15]} -> Retry Setup")
            print(f"Exception in run_chrome_search: {e}")
            needs_setup = True
            time.sleep(2)
            
    status_signal.emit(emulator_name, "Loop Completed")
