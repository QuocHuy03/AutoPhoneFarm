"""
Anti-Detection Module  –  Mô phỏng hành vi người dùng thực
để tránh bị Google phát hiện là bot.
"""
import time
import random
import unicodedata

# ─────────────────────────────────────────────────────────────────
#  ORGANIC WARMUP KEYWORDS  –  tìm kiếm ngẫu nhiên trước keyword chính
# ─────────────────────────────────────────────────────────────────
WARMUP_KEYWORDS = [
    "thời tiết hôm nay",
    "tin tức mới nhất",
    "tỷ giá USD hôm nay",
    "lịch bóng đá hôm nay",
    "giá vàng hôm nay",
    "thời tiết Hà Nội",
    "thời tiết Sài Gòn",
    "kết quả xổ số",
    "phim hay 2025",
    "đọc báo online",
    "cách nấu phở",
    "review điện thoại mới",
    "mẹo tiết kiệm điện",
    "bài tập thể dục tại nhà",
    "công thức nấu ăn đơn giản",
    "du lịch Đà Nẵng",
    "học tiếng Anh online",
    "sức khỏe gia đình",
    "mua sắm online giá rẻ",
    "cách trồng rau sạch",
]


# ─────────────────────────────────────────────────────────────────
#  1. RANDOM SLEEP  –  thay thế time.sleep() cố định
# ─────────────────────────────────────────────────────────────────
def random_sleep(min_s, max_s):
    """Sleep khoảng thời gian ngẫu nhiên trong [min_s, max_s]."""
    duration = random.uniform(min_s, max_s)
    time.sleep(duration)
    return duration


# ─────────────────────────────────────────────────────────────────
#  2. HUMAN TYPE  –  gõ từng ký tự với delay ngẫu nhiên
# ─────────────────────────────────────────────────────────────────
def _normalize_to_ascii(text):
    """
    Chuẩn hóa text tiếng Việt thành ASCII gần nhất.
    VD: 'diệt mối' → 'diet moi'
    Dùng cho input qua bàn phím vật lý (không hỗ trợ dấu).
    """
    nfkd = unicodedata.normalize('NFKD', text)
    ascii_text = ''.join(c for c in nfkd if not unicodedata.combining(c))
    # Xử lý ký tự đặc biệt tiếng Việt không decompose được
    replacements = {'đ': 'd', 'Đ': 'D', 'ơ': 'o', 'Ơ': 'O', 'ư': 'u', 'Ư': 'U'}
    for vn, en in replacements.items():
        ascii_text = ascii_text.replace(vn, en)
    return ascii_text


def human_type(d, text, serial="", use_ascii=False):
    """
    Gõ text từng ký tự với delay ngẫu nhiên giống người thật.
    - Mỗi ký tự: 80-220ms
    - Sau dấu cách: 200-450ms (người thường dừng lâu hơn giữa từ)
    - Thỉnh thoảng dừng suy nghĩ: 400-900ms (~10% xác suất)
    """
    input_text = _normalize_to_ascii(text) if use_ascii else text
    print(f"[{serial}][ANTI] Typing char-by-char: '{input_text[:30]}...'")

    # Clear field trước
    try:
        d.clear_text()
    except Exception:
        pass

    for i, char in enumerate(input_text):
        d.send_keys(char, clear=False)

        # Delay giữa các ký tự
        if char == ' ':
            # Dừng lâu hơn giữa các từ
            time.sleep(random.uniform(0.20, 0.45))
        elif random.random() < 0.10:
            # 10% xác suất dừng "suy nghĩ"
            time.sleep(random.uniform(0.40, 0.90))
        else:
            # Tốc độ gõ bình thường
            time.sleep(random.uniform(0.08, 0.22))

    random_sleep(0.3, 0.7)


# ─────────────────────────────────────────────────────────────────
#  3. ORGANIC WARMUP  –  search ngẫu nhiên trước keyword chính
# ─────────────────────────────────────────────────────────────────
def organic_warmup(d, status_signal, emulator_name, stop_check=None):
    """
    Thực hiện 1 tìm kiếm ngẫu nhiên (tin tức, thời tiết...) để tạo
    lịch sử duyệt web tự nhiên trước khi search keyword mục tiêu.
    Giảm khả năng bị Google đánh dấu là "fresh bot session".
    """
    # 30% chance skip warmup (giống người bình thường đôi khi mở Chrome và search thẳng)
    if random.random() < 0.30:
        print(f"[{emulator_name}][ANTI] Skip warmup (natural variation)")
        return

    warmup_kw = random.choice(WARMUP_KEYWORDS)
    print(f"[{emulator_name}][ANTI] Organic warmup: '{warmup_kw}'")
    status_signal.emit(emulator_name, "Warming up...")

    try:
        # Tìm search box
        from app.automation.chrome_search import RID_SEARCHBOX, RID_URLBAR, _wait
        el = _wait(d, RID_SEARCHBOX, timeout=5)
        if not el:
            el = _wait(d, RID_URLBAR, timeout=3)
        if not el:
            print(f"[{emulator_name}][ANTI] Warmup: search box not found, skip")
            return

        el.click()
        random_sleep(0.3, 0.8)

        # Gõ keyword warmup kiểu người thật
        human_type(d, warmup_kw, serial=emulator_name)
        d.press("enter")
        random_sleep(3, 6)

        if stop_check and stop_check():
            return

        # Lướt nhẹ kết quả (giống đọc lướt)
        scroll_count = random.randint(1, 3)
        for _ in range(scroll_count):
            human_scroll(d)
            random_sleep(1.5, 3.5)

        # Đôi khi click 1 kết quả organic rồi quay lại (~25%)
        if random.random() < 0.25:
            try:
                # Click link đầu tiên trong kết quả
                w, h = d.window_size()
                d.click(random.randint(int(w * 0.1), int(w * 0.9)),
                        random.randint(int(h * 0.3), int(h * 0.5)))
                random_sleep(3, 7)
                d.press("back")
                random_sleep(1, 2)
            except Exception:
                pass

        # Quay về search mới
        el_url = _wait(d, RID_URLBAR, timeout=3)
        if not el_url:
            el_url = _wait(d, RID_SEARCHBOX, timeout=3)
        if el_url:
            el_url.click()
            random_sleep(0.3, 0.6)

        status_signal.emit(emulator_name, "Warmup done")
        print(f"[{emulator_name}][ANTI] Warmup completed")

    except Exception as e:
        print(f"[{emulator_name}][ANTI] Warmup error (non-fatal): {e}")


# ─────────────────────────────────────────────────────────────────
#  4. JITTER CLICK  –  click lệch tâm ngẫu nhiên
# ─────────────────────────────────────────────────────────────────
def jitter_click(d, bounds, serial=""):
    """
    Click vào vị trí ngẫu nhiên trong vùng element thay vì chính giữa.
    Offset ngẫu nhiên ±15-25% so với tâm (giống người click không chính xác).
    """
    left = bounds["left"]
    top = bounds["top"]
    right = bounds["right"]
    bottom = bounds["bottom"]

    # Tâm element
    cx = (left + right) // 2
    cy = (top + bottom) // 2

    # Kích thước element
    width = right - left
    height = bottom - top

    # Random offset trong vùng ±20% quanh tâm
    offset_x = random.randint(int(-width * 0.20), int(width * 0.20))
    offset_y = random.randint(int(-height * 0.20), int(height * 0.20))

    final_x = max(left + 5, min(right - 5, cx + offset_x))
    final_y = max(top + 5, min(bottom - 5, cy + offset_y))

    print(f"[{serial}][ANTI] Jitter click at ({final_x}, {final_y}) "
          f"[center=({cx},{cy}), offset=({offset_x},{offset_y})]")
    d.click(final_x, final_y)
    return final_x, final_y


# ─────────────────────────────────────────────────────────────────
#  5. HUMAN SCROLL  –  cuộn trang với tốc độ/khoảng cách ngẫu nhiên
# ─────────────────────────────────────────────────────────────────
def human_scroll(d, direction="down"):
    """
    Cuộn trang với khoảng cách và tốc độ ngẫu nhiên.
    - Khoảng cách: 20-55% màn hình (thay vì cố định 40%)
    - Tốc độ: 0.2-0.6s (thay vì 0.3s cố định)
    - 15% xác suất cuộn ngược (giống người cuộn quá rồi kéo lại)
    """
    try:
        w, h = d.window_size()

        # 15% xác suất đảo hướng (người thật hay cuộn quá rồi quay lại)
        if random.random() < 0.15:
            direction = "up" if direction == "down" else "down"

        # Khoảng cách cuộn ngẫu nhiên: 20%–55% màn hình
        scroll_pct = random.uniform(0.20, 0.55)
        duration = random.uniform(0.20, 0.60)

        # Vị trí bắt đầu/kết thúc x ngẫu nhiên (không luôn giữa)
        start_x = random.randint(int(w * 0.3), int(w * 0.7))

        if direction == "down":
            start_y = int(h * (0.5 + scroll_pct / 2))
            end_y = int(h * (0.5 - scroll_pct / 2))
        else:
            start_y = int(h * (0.5 - scroll_pct / 2))
            end_y = int(h * (0.5 + scroll_pct / 2))

        d.swipe(start_x, start_y, start_x, end_y, duration=duration)
    except Exception as e:
        print(f"[ANTI] Scroll warning: {e}")


# ─────────────────────────────────────────────────────────────────
#  6. SIMULATE READING  –  ở lại trang với hành vi đọc thực
# ─────────────────────────────────────────────────────────────────
def simulate_reading(d, duration, stop_check=None, serial=""):
    """
    Ở lại trang với hành vi giống người dùng tương tác thực:
    - Cuộn liên tục xuống/lên trong suốt stay_time
    - Random click vào nội dung trang với tần suất cao (~65%)
    - Đôi khi back lại rồi vào tiếp (giống đọc nhiều tab)
    - Idle ngắn giữa các hành động
    """
    print(f"[{serial}][ANTI] Simulating reading for ~{duration}s")
    start = time.time()

    # Đợi trang tải xong (2-4s)
    random_sleep(2.0, 4.0)

    # Trọng số action: scroll nhiều, click thường xuyên (~65% theo xác suất tích lũy)
    actions = [
        "scroll_down", "scroll_down", "scroll_down", "scroll_down",  # 4/10
        "scroll_up",                                                   # 1/10
        "click_random",  "click_random", "click_random",              # 3/10
        "idle",                                                        # 1/10
        "scroll_and_click",                                            # 1/10
    ]

    while time.time() - start < duration:
        if stop_check and stop_check():
            return

        action = random.choice(actions)
        try:
            w, h = d.window_size()

            if action == "scroll_down":
                human_scroll(d, "down")
                random_sleep(1.0, 3.0)

            elif action == "scroll_up":
                human_scroll(d, "up")
                random_sleep(0.8, 2.5)

            elif action == "click_random":
                # Click ngẫu nhiên vào vùng nội dung trang (không click back/toolbar)
                click_x = random.randint(int(w * 0.10), int(w * 0.90))
                click_y = random.randint(int(h * 0.20), int(h * 0.75))
                print(f"[{serial}][ANTI] Random click on page at ({click_x}, {click_y})")
                d.click(click_x, click_y)
                random_sleep(1.5, 4.0)
                # 30% back về trang quảng cáo sau khi click link
                if random.random() < 0.30:
                    d.press("back")
                    random_sleep(1.0, 2.5)

            elif action == "scroll_and_click":
                # Scroll rồi click ngay sau — giống người đọc thấy link thú vị
                human_scroll(d, "down")
                random_sleep(0.5, 1.5)
                click_x = random.randint(int(w * 0.15), int(w * 0.85))
                click_y = random.randint(int(h * 0.30), int(h * 0.70))
                print(f"[{serial}][ANTI] Scroll-then-click at ({click_x}, {click_y})")
                d.click(click_x, click_y)
                random_sleep(2.0, 5.0)
                d.press("back")
                random_sleep(1.0, 2.0)

            elif action == "idle":
                # Dừng đọc ngắn
                random_sleep(1.5, 4.0)

        except Exception:
            random_sleep(0.5, 1.5)

    elapsed = time.time() - start
    print(f"[{serial}][ANTI] Reading simulation completed ({elapsed:.0f}s)")


# ─────────────────────────────────────────────────────────────────
#  7. RANDOMIZE DATA ORDER  –  xáo trộn thứ tự dữ liệu
# ─────────────────────────────────────────────────────────────────
def randomize_data_order(data_list):
    """
    Xáo trộn thứ tự keyword/domain list để không lặp lại
    cùng pattern mỗi lần chạy.
    """
    shuffled = data_list.copy()
    random.shuffle(shuffled)
    return shuffled


# ─────────────────────────────────────────────────────────────────
#  8. INTER-TASK DELAY  –  delay giữa các tác vụ
# ─────────────────────────────────────────────────────────────────
def inter_task_delay(serial=""):
    """
    Delay ngẫu nhiên giữa các keyword/domain task.
    Giống người dùng nghỉ tay giữa các lần tìm kiếm.
    """
    delay = random.uniform(8, 25)
    print(f"[{serial}][ANTI] Inter-task delay: {delay:.1f}s")
    time.sleep(delay)
