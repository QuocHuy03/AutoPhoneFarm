import time

# Resource-id của system permission dialog (com.android.permissioncontroller)
_RID_DENY    = "com.android.permissioncontroller:id/permission_deny_button"
_RID_ALLOW_FG = "com.android.permissioncontroller:id/permission_allow_foreground_only_button"
_RID_ALLOW_1X = "com.android.permissioncontroller:id/permission_allow_one_time_button"

ALLOW_GEO_TEXTS = [
    "Cho phép mỗi khi truy cập trang web", "Allow on every visit",
    "Cho phép lần này", "Allow this time",
    "Allow while using the app", "While using the app", "Allow",
]
DISMISS_NEAR_TEXTS = ["Để sau", "Not now", "No thanks"]


def dismiss_system_permission(d, emulator_name=""):
    """Dismiss system permission dialog — thử resource-id rồi fallback text."""
    candidates = [
        (_RID_DENY,     "Don't allow"),
        (_RID_ALLOW_FG, "While using the app"),
        (_RID_ALLOW_1X, "Only this time"),
    ]
    for rid, txt in candidates:
        # Thử resource-id trước (nhanh, không cần dump)
        try:
            el = d(resourceId=rid)
            if el.exists:
                # Scroll vào view nếu bị khuất
                try:
                    b = el.info.get("bounds", {})
                    _, h = d.window_size()
                    if b.get("bottom", 0) > h * 0.88:
                        d.swipe(720, int(h * 0.7), 720, int(h * 0.3), duration=0.25)
                        time.sleep(0.2)
                except Exception:
                    pass
                el.click()
                print(f"[{emulator_name}] Permission dismissed: '{txt}' (rid)")
                time.sleep(0.4)
                return True
        except Exception:
            pass
        # Fallback text
        try:
            el = d(text=txt)
            if el.exists:
                el.click()
                print(f"[{emulator_name}] Permission dismissed: '{txt}' (text)")
                time.sleep(0.4)
                return True
        except Exception:
            pass
    return False


def dismiss_location_popup(d, emulator_name=""):
    """Xử lý tất cả popup location: system permission + Google's own popup."""
    # 1. System permission dialog trước
    dismiss_system_permission(d, emulator_name)

    # 2. Google's own geo allow popup (Chrome/WebView geolocation)
    try:
        hierarchy = d.dump_hierarchy()
    except Exception:
        return False

    for txt in ALLOW_GEO_TEXTS:
        if f'text="{txt}"' not in hierarchy:
            continue
        try:
            el = d(text=txt)
            if el.exists:
                el.click()
                print(f"[{emulator_name}] Geo allow: '{txt}'")
                time.sleep(0.4)
                break
        except Exception:
            pass

    # 3. "Near you" popup
    try:
        hierarchy = d.dump_hierarchy()
    except Exception:
        return False

    for txt in DISMISS_NEAR_TEXTS:
        if f'text="{txt}"' not in hierarchy:
            continue
        try:
            el = d(text=txt)
            if el.exists:
                el.click()
                print(f"[{emulator_name}] Near popup: '{txt}'")
                return True
        except Exception:
            pass
    return False


def close_all_recent_apps(d, emulator_name=""):
    """Kill background apps + về home screen."""
    try:
        d.shell("am kill-all")
        time.sleep(0.3)
        d.press("home")
        time.sleep(0.5)
    except Exception as e:
        print(f"[{emulator_name}] close_all_recent_apps error: {e}")


def wake_and_unlock(d, emulator_name="", status_signal=None):
    """Bật màn hình + unlock."""
    if status_signal:
        status_signal.emit(emulator_name, "Waking screen...")
    try:
        d.screen_on()
        time.sleep(0.5)
        try:
            d.unlock()
        except Exception:
            pass
        w, h = d.window_size()
        d.swipe(w // 2, int(h * 0.95), w // 2, int(h * 0.05), duration=0.1)
        time.sleep(0.6)
    except Exception as e:
        print(f"[{emulator_name}] Wake up error: {e}")
