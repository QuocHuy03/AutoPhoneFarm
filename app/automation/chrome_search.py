import time
import uiautomator2 as u2

import random

def run_chrome_search(d, target_domain, emulator_name, status_signal, stay_time=60, keyword="diệt mối", xpath_timeout=20):
    """
    Specific automation logic for Chrome search and domain finding.
    """
    app_package_name = "com.android.chrome"
    
    # Set global wait timeout for u2
    d.wait_timeout = xpath_timeout

    status_signal.emit(emulator_name, "Cleaning Chrome...")
    d.app_stop(app_package_name)
    d.app_clear(app_package_name)
    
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
        d.send_keys(keyword, clear=True)
        d.press("enter")
        status_signal.emit(emulator_name, "Search Done")

    # Bước 5: Scroll tìm domain
    if target_domain:
        status_signal.emit(emulator_name, f"Finding {target_domain}...")
        found = False
        for _ in range(15): # Tăng số lần scroll để tìm kỹ hơn
            el = d.xpath(f'//*[contains(@text, "{target_domain}")]')
            if el.exists:
                status_signal.emit(emulator_name, "Found Domain!")
                time.sleep(2) # Dừng lại 2 giây để "nhìn" rõ domain trước khi click
                el.click()
                found = True
                break
            d.swipe_ext("up", scale=0.6) # Scroll xuống từng đoạn ngắn để không bị lướt qua
            time.sleep(1.5)
        
        if found:
            # Đợi trang web tải xong mới bắt đầu mô phỏng
            status_signal.emit(emulator_name, "Loading Website...")
            time.sleep(10) 
            
            # Bước 6: Mô phỏng hành vi trên trang (Simulation)
            status_signal.emit(emulator_name, f"Simulating ({stay_time}s)...")
            start_time = time.time()
            while time.time() - start_time < stay_time:
                current_elapsed = int(time.time() - start_time)
                # Ngẫu nhiên cuộn lên hoặc xuống
                action = random.choice(["up", "down", "click"])
                if action == "up":
                    status_signal.emit(emulator_name, f"Scrolling Up ({current_elapsed}/{stay_time}s)")
                    d.swipe_ext("up", scale=random.uniform(0.3, 0.7))
                elif action == "down":
                    status_signal.emit(emulator_name, f"Scrolling Down ({current_elapsed}/{stay_time}s)")
                    d.swipe_ext("down", scale=random.uniform(0.3, 0.7))
                elif action == "click":
                    status_signal.emit(emulator_name, f"Random Click ({current_elapsed}/{stay_time}s)")
                    width, height = d.window_size()
                    x = random.randint(int(width*0.2), int(width*0.8))
                    y = random.randint(int(height*0.3), int(height*0.7))
                    d.click(x, y)
                
                # Nghỉ ngẫu nhiên giữa các thao tác
                wait_time = random.randint(3, 7)
                time.sleep(wait_time)
                
            status_signal.emit(emulator_name, "Simulation Done")
        else:
            status_signal.emit(emulator_name, "Domain Not Found")
