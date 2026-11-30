"""
Anti-Detection Module  –  Mô phỏng hành vi người dùng thực
để tránh bị Google phát hiện là bot.
"""
import time
import random
import unicodedata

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
#  6b. RANDOM TAP  –  tap đại 1 chỗ, phát hiện có vào trang con không
# ─────────────────────────────────────────────────────────────────
def _capture(d):
    """Chụp màn hình trả về numpy array (BGR). None nếu lỗi."""
    try:
        return d.screenshot(format="opencv")
    except Exception:
        return None


def _frame_diff_ratio(a, b):
    """Tỉ lệ pixel khác biệt giữa 2 frame (0..1). 1.0 nếu không so được."""
    try:
        import numpy as np
        if a is None or b is None or a.shape != b.shape:
            return 1.0
        diff = np.abs(a.astype("int16") - b.astype("int16")).max(axis=2)
        return float((diff > 30).mean())
    except Exception:
        return 1.0


def random_tap_maybe_subpage(d, stop_check=None, serial="", remaining=10):
    """
    Tap random vào vùng nội dung trang web.
    - Không trúng link (màn hình gần như không đổi) → bỏ qua, đi tiếp.
    - Trúng → vào trang con: cuộn đọc vài giây rồi back ra (giống người thật).
    Trả về True nếu đã vào trang con.
    """
    try:
        w, h = d.window_size()
    except Exception:
        return False

    # Vùng an toàn: tránh thanh URL (trên ~15%) và thanh điều hướng (dưới ~88%)
    x = random.randint(int(w * 0.12), int(w * 0.88))
    y = random.randint(int(h * 0.18), int(h * 0.82))

    before = _capture(d)
    try:
        pkg_before = d.current_app().get("package", "")
    except Exception:
        pkg_before = ""

    print(f"[{serial}][ANTI] Random tap ({x},{y})")
    try:
        d.click(x, y)
    except Exception:
        return False
    random_sleep(1.5, 2.5)  # đợi trang con load nếu trúng link

    try:
        pkg_after = d.current_app().get("package", "")
    except Exception:
        pkg_after = pkg_before

    # Nếu tap mở app ngoài (dialer tel:, store...) → back về ngay, không tính
    if pkg_after and pkg_before and pkg_after != pkg_before:
        print(f"[{serial}][ANTI] Tap mở app khác ({pkg_after}) → back")
        try:
            d.press("back")
        except Exception:
            pass
        random_sleep(0.8, 1.5)
        return False

    after = _capture(d)
    if before is None or after is None:
        return False  # không chụp được → không đoán mò, coi như không trúng
    ratio = _frame_diff_ratio(before, after)
    if ratio < 0.35:
        # Màn hình gần như không đổi → không trúng link
        print(f"[{serial}][ANTI] Tap không trúng link (diff={ratio:.2f})")
        return False

    # Trúng → đang ở trang con: đọc lướt vài giây
    print(f"[{serial}][ANTI] Vào trang con (diff={ratio:.2f}) → đọc lướt")
    sub_time = min(remaining, random.uniform(5, 12))
    sub_start = time.time()
    while time.time() - sub_start < sub_time:
        if stop_check and stop_check():
            return True
        if random.random() < 0.75:
            human_scroll(d, "down")
            random_sleep(1.0, 2.5)
        else:
            random_sleep(1.5, 3.0)

    # 75% back ra trang đích, 25% ở lại trang con
    if random.random() < 0.75:
        try:
            d.press("back")
        except Exception:
            pass
        random_sleep(0.8, 1.5)
    return True


# ─────────────────────────────────────────────────────────────────
#  6. SIMULATE READING  –  ở lại trang với hành vi đọc thực
# ─────────────────────────────────────────────────────────────────
def simulate_reading(d, duration, stop_check=None, serial=""):
    """
    Ở lại trang với hành vi giống người dùng tương tác thực:
    - Cuộn xuống + idle trong suốt stay_time
    - Thỉnh thoảng tap random; nếu trúng link thì vào trang con đọc rồi back
    """
    print(f"[{serial}][ANTI] Simulating reading for ~{duration}s")
    start = time.time()
    random_sleep(0.8, 1.5)

    # scroll_down chiếm đa số, thỉnh thoảng idle — bỏ tap random
    actions = [
        "scroll_down", "scroll_down", "scroll_down", "scroll_down",
        "idle", "idle",
    ]

    while time.time() - start < duration:
        if stop_check and stop_check():
            return

        action = random.choice(actions)
        try:
            if action == "scroll_down":
                human_scroll(d, "down")
                random_sleep(1.0, 3.0)

            elif action == "idle":
                random_sleep(1.5, 4.0)

            elif action == "tap":
                remaining = duration - (time.time() - start)
                random_tap_maybe_subpage(
                    d, stop_check=stop_check, serial=serial,
                    remaining=max(0, remaining),
                )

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
