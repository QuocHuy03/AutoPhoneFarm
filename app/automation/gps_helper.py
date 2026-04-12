"""
Lexa Fake GPS automation helper.
Tự config vị trí giả qua app Fake GPS Location by Lexa (com.lexa.fakegps).

Lexa UI flow:
  1. Open app → màn hình map
  2. Search field ở top → nhập "lat,lng" hoặc tên địa điểm
  3. Tap vào kết quả gợi ý
  4. Tap nút Play (FAB ở góc dưới phải) để bật fake location

Yêu cầu:
- App phải được cài đặt
- Phải bật Mock Location: Settings → Developer Options → Select mock location app → chọn Lexa
- ADB grant: appops set com.lexa.fakegps android:mock_location allow
"""
import os
import random
import time
import uiautomator2 as u2
from utils.cb_helper import ADB

LEXA_PKG = "com.lexa.fakegps"
LEXA_ACTIVITY = ".ui.Main"  # Activity đúng (không phải .MainActivity)

# File toạ độ random — đặt ở root project (cạnh main.py / config.json)
GPS_COORDS_FILE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "gps_coords.txt",
)
_COORDS_CACHE = None  # cache list parse từ file để khỏi đọc lại mỗi lần


def load_random_coords(filepath=None, force_reload=False):
    """
    Đọc file gps_coords.txt → list[(lat, lon)].
    Bỏ dòng trống và dòng comment (bắt đầu '#'). Cache vào _COORDS_CACHE.
    """
    global _COORDS_CACHE
    if _COORDS_CACHE is not None and not force_reload:
        return _COORDS_CACHE

    fp = filepath or GPS_COORDS_FILE
    coords = []
    if not os.path.exists(fp):
        print(f"[GPS] coords file not found: {fp}")
        _COORDS_CACHE = []
        return _COORDS_CACHE

    try:
        with open(fp, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                parts = line.split(",")
                if len(parts) < 2:
                    continue
                try:
                    lat = float(parts[0].strip())
                    lon = float(parts[1].strip())
                    coords.append((lat, lon))
                except ValueError:
                    continue
    except Exception as e:
        print(f"[GPS] read coords file error: {e}")

    _COORDS_CACHE = coords
    print(f"[GPS] loaded {len(coords)} coords from {fp}")
    return _COORDS_CACHE


def pick_random_coord(filepath=None):
    """Random.choice() 1 toạ độ từ file. Trả về (lat, lon) hoặc None."""
    coords = load_random_coords(filepath)
    if not coords:
        return None
    return random.choice(coords)


def reload_coords_file():
    """Force reload cache (gọi sau khi user sửa file gps_coords.txt)."""
    return load_random_coords(force_reload=True)


def is_lexa_installed(d):
    """Check Lexa Fake GPS đã cài chưa."""
    try:
        pkgs = d.app_list()
        return LEXA_PKG in pkgs
    except Exception:
        try:
            return bool(d.app_info(LEXA_PKG))
        except Exception:
            return False


def grant_mock_location(serial):
    """
    Auto setup full quyền mock location cho Lexa qua ADB - không cần đụng tay
    vào Settings → Developer Options → Select mock location app.

    Quy trình:
      1. Bật Developer Options system-wide
      2. Bật mock location flag (Android cũ)
      3. Set Lexa làm mock location app qua appops (Android 6+)
      4. Grant runtime location permissions
      5. Set Lexa làm mock location qua settings (một số ROM)
      6. Verify lại bằng appops get để chắc chắn provider đã set
    """
    # 1. Bật developer options (để các settings dev có hiệu lực)
    ADB.run(serial, "shell settings put global development_settings_enabled 1")

    # 2. Mock location flag cho Android cũ (≤5)
    ADB.run(serial, "shell settings put secure mock_location 1")

    # 3. CHÍNH: Set Lexa làm mock location provider qua appops
    #    Đây chính xác là cái mà UI "Select mock location app" làm
    out_appops = ADB.run(serial, f"shell appops set {LEXA_PKG} android:mock_location allow")
    if out_appops and ("Error" in out_appops or "Exception" in out_appops):
        print(f"[Lexa][{serial}] appops mock_location err: {out_appops}")
    # Số op (58) cho mock_location trên Android 6-9 (dự phòng nếu tên không work)
    ADB.run(serial, f"shell appops set {LEXA_PKG} 58 allow")

    # 4. Một số ROM Samsung/Xiaomi cần set qua secure settings
    ADB.run(serial, f"shell settings put secure mock_location_app {LEXA_PKG}")
    ADB.run(serial, f"shell settings put global mock_location_app {LEXA_PKG}")

    # 5. Grant runtime location permissions
    ADB.run(serial, f"shell pm grant {LEXA_PKG} android.permission.ACCESS_FINE_LOCATION")
    ADB.run(serial, f"shell pm grant {LEXA_PKG} android.permission.ACCESS_COARSE_LOCATION")
    ADB.run(serial, f"shell pm grant {LEXA_PKG} android.permission.ACCESS_BACKGROUND_LOCATION")

    # 6. Bật GPS provider (location service)
    ADB.run(serial, "shell settings put secure location_providers_allowed +gps")
    ADB.run(serial, "shell settings put secure location_mode 3")  # 3 = High accuracy

    # 7. Pre-grant location cho Chrome để khỏi hiện popup geolocation khi search
    CHROME_PKG = "com.android.chrome"
    ADB.run(serial, f"shell pm grant {CHROME_PKG} android.permission.ACCESS_FINE_LOCATION")
    ADB.run(serial, f"shell pm grant {CHROME_PKG} android.permission.ACCESS_COARSE_LOCATION")
    ADB.run(serial, f"shell appops set {CHROME_PKG} android:fine_location allow")
    ADB.run(serial, f"shell appops set {CHROME_PKG} android:coarse_location allow")

    # 8. VERIFY: đọc lại appops & secure settings để chắc chắn Lexa đang là mock provider
    verify = ADB.run(serial, f"shell appops get {LEXA_PKG} android:mock_location")
    cur_app = ADB.run(serial, "shell settings get secure mock_location_app")
    is_allow = "allow" in (verify or "").lower()
    print(f"[Lexa][{serial}] mock_location verify: appops='{verify}' "
          f"mock_location_app='{cur_app}' → {'OK' if is_allow else 'FAIL'}")
    if not is_allow:
        print(f"[Lexa][{serial}] ⚠ Mock provider chưa enabled. Cần bật tay: "
              f"Settings → Developer Options → Select mock location app → Lexa")
    return is_allow


def open_lexa(d):
    """Mở Lexa Fake GPS app via đúng activity .ui.Main"""
    try:
        d.shell(f"am force-stop {LEXA_PKG}")
        time.sleep(0.3)
        d.shell(f"am start -n {LEXA_PKG}/{LEXA_ACTIVITY}")
    except Exception:
        try:
            d.shell(f"monkey -p {LEXA_PKG} -c android.intent.category.LAUNCHER 1")
        except Exception as e:
            print(f"[Lexa] Cannot start: {e}")
            return False
    time.sleep(3)
    return True


def stop_lexa(d):
    try:
        d.app_stop(LEXA_PKG)
        time.sleep(0.5)
    except Exception:
        pass


def _click_text(d, texts, timeout=2):
    if isinstance(texts, str):
        texts = [texts]
    for txt in texts:
        try:
            el = d(text=txt)
            if el.wait(timeout=timeout):
                el.click()
                return True
        except Exception:
            pass
        try:
            el = d(textContains=txt)
            if el.wait(timeout=0.5):
                el.click()
                return True
        except Exception:
            pass
    return False


def _dismiss_popups(d, rounds=3):
    """Bỏ qua các popup OK/Allow/Got it lúc mở Lexa lần đầu (loop nhiều lần)."""
    for _ in range(rounds):
        clicked = False
        # Permission dialog Android system (ưu tiên)
        for rid in [
            "com.android.permissioncontroller:id/permission_allow_button",
            "com.android.permissioncontroller:id/permission_allow_foreground_only_button",
            "com.android.permissioncontroller:id/permission_allow_one_time_button",
            "com.android.packageinstaller:id/permission_allow_button",
        ]:
            try:
                el = d(resourceId=rid)
                if el.wait(timeout=0.5):
                    el.click()
                    clicked = True
                    time.sleep(0.5)
            except Exception:
                pass
        for txt in ["OK", "Ok", "Allow", "ALLOW", "Cho phép", "Đồng ý",
                    "Got it", "Tôi hiểu", "Continue", "Tiếp tục", "GOT IT",
                    "Cho phép lần này", "Cho phép khi dùng ứng dụng",
                    "Allow only while using the app", "While using the app"]:
            try:
                el = d(text=txt)
                if el.wait(timeout=0.3):
                    el.click()
                    clicked = True
                    time.sleep(0.4)
            except Exception:
                pass
        if not clicked:
            break


def _check_mock_not_enabled_dialog(d):
    """
    Phát hiện dialog cảnh báo 'Mock location not enabled' của Lexa.
    Lexa hiện dialog có nút 'Settings' / 'Open settings' khi user chưa
    chọn Lexa làm mock app trong Developer Options.
    """
    for txt in ["Open settings", "Settings", "Allow mock locations",
                "mock location", "developer options", "Developer Options",
                "Mở cài đặt"]:
        try:
            el = d(textContains=txt)
            if el.exists:
                return True
        except Exception:
            pass
    return False


def set_fake_location(d, lat, lon):
    """
    Set fake location đến (lat, lon) trên Lexa.
    Flow CHÍNH XÁC theo UI dump:
      1. Mở Lexa (.ui.Main)
      2. Bấm hamburger drawer (content-desc="Open navigation drawer")
      3. Click menu "Go to"
      4. Trong dialog "Go to location" → nhập "lat,lng" vô EditText
      5. Click OK (android:id/button1)
      6. Click Play FAB (com.lexa.fakegps:id/action_start)
    """
    if lat is None or lon is None:
        return False

    if not open_lexa(d):
        return False

    # Lexa lần đầu chạy hiện 1-2 popup permission liên tiếp → loop dismiss
    time.sleep(1.0)
    _dismiss_popups(d, rounds=4)
    time.sleep(0.5)

    # Nếu Lexa đang stuck ở dialog 'mock location not enabled' → fail rõ ràng
    if _check_mock_not_enabled_dialog(d):
        print("[Lexa] ❌ Mock location chưa enabled — Lexa hiện dialog 'Settings'. "
              "Vào Settings → Developer Options → Select mock location app → chọn Lexa.")
        return False

    coord_str = f"{lat},{lon}"

    # 1. Mở drawer (hamburger) - thử content-desc trước, fallback toạ độ
    drawer_clicked = False
    try:
        drawer_btn = d(description="Open navigation drawer")
        if drawer_btn.wait(timeout=4):
            drawer_btn.click()
            drawer_clicked = True
            time.sleep(1.2)
    except Exception as e:
        print(f"[Lexa] Click drawer (desc) err: {e}")

    if not drawer_clicked:
        # Fallback: tap trực tiếp vào vị trí hamburger trong toolbar (XML dump: [0,48][112,160])
        try:
            d.click(56, 104)
            time.sleep(1.2)
            drawer_clicked = True
            print("[Lexa] Drawer fallback: tapped (56,104)")
        except Exception as e:
            print(f"[Lexa] Drawer fallback err: {e}")
            return False

    # 2. Click "Go to" — ưu tiên resource-id (an toàn hơn text)
    try:
        goto_item = d(resourceId="com.lexa.fakegps:id/menu_goto_location")
        if goto_item.wait(timeout=3):
            goto_item.click()
            time.sleep(1.5)
        else:
            goto_item = d(text="Go to")
            if goto_item.wait(timeout=2):
                goto_item.click()
                time.sleep(1.5)
            else:
                print("[Lexa] Không tìm thấy menu 'Go to'")
                return False
    except Exception as e:
        print(f"[Lexa] Click Go to err: {e}")
        return False

    # 3. Dialog "Go to location" → nhập tọa độ vô EditText
    try:
        # EditText có hint "latitude, longitude"
        edit = d(className="android.widget.EditText")
        if not edit.wait(timeout=3):
            print("[Lexa] Không tìm thấy EditText trong dialog Go to")
            return False
        edit.clear_text()
        time.sleep(0.3)
        edit.set_text(coord_str)
        time.sleep(0.5)
    except Exception as e:
        print(f"[Lexa] Nhập tọa độ err: {e}")
        return False

    # 4. Click OK (android:id/button1)
    try:
        ok_btn = d(resourceId="android:id/button1")
        if ok_btn.wait(timeout=2):
            ok_btn.click()
            time.sleep(2)
        else:
            # Fallback: tìm theo text
            for txt in ["OK", "Ok"]:
                try:
                    btn = d(text=txt)
                    if btn.wait(timeout=1):
                        btn.click()
                        time.sleep(2)
                        break
                except Exception:
                    pass
    except Exception as e:
        print(f"[Lexa] Click OK err: {e}")
        return False

    # 5. Click Play FAB (com.lexa.fakegps:id/action_start)
    try:
        play_btn = d(resourceId="com.lexa.fakegps:id/action_start")
        if play_btn.wait(timeout=3):
            play_btn.click()
            time.sleep(1.5)
        else:
            print("[Lexa] Không tìm thấy nút Play")
            return False
    except Exception as e:
        print(f"[Lexa] Click Play err: {e}")
        return False

    _dismiss_popups(d, rounds=2)

    # Sau khi Play, Lexa có thể hiện dialog 'Open settings' nếu mock chưa enabled
    if _check_mock_not_enabled_dialog(d):
        print(f"[Lexa] ❌ Click Play xong nhưng Lexa báo mock chưa enabled. "
              f"Cần vào Settings → Developer Options → Select mock location app → Lexa.")
        return False

    print(f"[Lexa] ✓ Set fake GPS -> {coord_str}")
    return True


def setup_fake_gps_by_ip(serial, proxy_or_ip):
    """
    Full flow:
    1. Lookup IP → lat/lng qua ip-api.com
    2. Mở Lexa, set fake GPS đến lat/lng đó
    Trả về (success: bool, location_dict or None)
    """
    from utils.ip_location import get_location_by_ip

    loc = get_location_by_ip(proxy_or_ip)
    if not loc or loc.get("lat") is None:
        print(f"[Lexa] Lookup IP {proxy_or_ip} thất bại")
        return False, None

    try:
        d = u2.connect(serial)
    except Exception as e:
        print(f"[Lexa] u2 connect err: {e}")
        return False, loc

    if not is_lexa_installed(d):
        print(f"[Lexa] App chưa cài trên {serial}")
        return False, loc

    # Cấp quyền mock location (idempotent, gọi lại không sao)
    grant_mock_location(serial)

    ok = set_fake_location(d, loc["lat"], loc["lon"])
    return ok, loc


def setup_fake_gps_random(serial):
    """
    Set fake GPS bằng toạ độ random từ gps_coords.txt.
    Trả về (success: bool, info: dict|None) — info có lat/lon/source.
    """
    coord = pick_random_coord()
    if not coord:
        print(f"[Lexa] Random coords file empty or missing")
        return False, None
    lat, lon = coord

    try:
        d = u2.connect(serial)
    except Exception as e:
        print(f"[Lexa] u2 connect err: {e}")
        return False, {"lat": lat, "lon": lon, "source": "random"}

    if not is_lexa_installed(d):
        print(f"[Lexa] App chưa cài trên {serial}")
        return False, {"lat": lat, "lon": lon, "source": "random"}

    grant_mock_location(serial)
    ok = set_fake_location(d, lat, lon)
    return ok, {"lat": lat, "lon": lon, "source": "random",
                "city": "random", "country": f"{lat:.4f},{lon:.4f}"}


def setup_fake_gps_smart(serial, proxy_or_ip, gps_mode="ip"):
    """
    Wrapper chính: chọn flow GPS theo mode của từng phone.
      - 'ip'         : lookup IP của proxy → set GPS theo vị trí thật của IP
      - 'random_file': random 1 toạ độ từ gps_coords.txt
    Trả về (success, info_dict).
    """
    if gps_mode == "random_file":
        return setup_fake_gps_random(serial)
    return setup_fake_gps_by_ip(serial, proxy_or_ip)
