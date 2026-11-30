"""
IP → Location lookup helper.
Dùng ip-api.com (free, không cần API key, 45 req/min).
"""
import json
import requests


def get_location_by_ip(ip_or_proxy, timeout=8):
    """
    Lấy lat/lng/city từ IP. Nếu input là proxy 'host:port' hoặc
    'host:port:user:pass' thì sẽ extract host trước.

    Trả về dict: {ip, lat, lon, city, country, region, timezone}
    hoặc None nếu lỗi.
    """
    # Extract host nếu input là proxy
    if ":" in ip_or_proxy:
        ip = ip_or_proxy.split(":")[0]
    else:
        ip = ip_or_proxy

    if not ip:
        return None

    try:
        url = f"http://ip-api.com/json/{ip}"
        res = requests.get(url, timeout=timeout)
        data = res.json()
        if data.get("status") != "success":
            print(f"[ip_location] Lookup failed: {data.get('message', '?')}")
            return None
        return {
            "ip":       data.get("query", ip),
            "lat":      data.get("lat"),
            "lon":      data.get("lon"),
            "city":     data.get("city", ""),
            "country":  data.get("country", ""),
            "region":   data.get("regionName", ""),
            "timezone": data.get("timezone", ""),
            "isp":      data.get("isp", ""),
        }
    except Exception as e:
        print(f"[ip_location] Error: {e}")
        return None


def get_device_ip_location(serial, timeout=10):
    """
    Lấy vị trí theo IP thật của thiết bị Android (dùng khi 3G, không có proxy).
    Chạy curl trực tiếp trên thiết bị qua ADB shell.
    """
    try:
        from utils.cb_helper import ADB
        out = ADB.run(serial, "shell curl -s --max-time 8 http://ip-api.com/json/")
        if not out:
            return None
        data = json.loads(out.strip())
        if data.get("status") != "success":
            print(f"[ip_location] Device IP lookup fail: {data.get('message', '?')}")
            return None
        return {
            "ip":       data.get("query", ""),
            "lat":      data.get("lat"),
            "lon":      data.get("lon"),
            "city":     data.get("city", ""),
            "country":  data.get("country", ""),
            "region":   data.get("regionName", ""),
            "timezone": data.get("timezone", ""),
            "isp":      data.get("isp", ""),
        }
    except Exception as e:
        print(f"[ip_location] Device IP lookup err: {e}")
        return None


def get_location_via_proxy(proxy_str, timeout=10):
    """
    Lookup vị trí THẬT mà proxy đang xài (không phải vị trí của host proxy server).
    Bằng cách query ip-api qua chính proxy đó.
    """
    if not proxy_str:
        return None

    parts = proxy_str.split(":")
    if len(parts) < 2:
        return None
    host, port = parts[0], parts[1]

    if len(parts) >= 4:
        user, pwd = parts[2], parts[3]
        proxy_url = f"http://{user}:{pwd}@{host}:{port}"
    else:
        proxy_url = f"http://{host}:{port}"

    proxies = {"http": proxy_url, "https": proxy_url}
    try:
        res = requests.get("http://ip-api.com/json/", proxies=proxies, timeout=timeout)
        data = res.json()
        if data.get("status") != "success":
            return None
        return {
            "ip":       data.get("query", ""),
            "lat":      data.get("lat"),
            "lon":      data.get("lon"),
            "city":     data.get("city", ""),
            "country":  data.get("country", ""),
            "region":   data.get("regionName", ""),
            "timezone": data.get("timezone", ""),
            "isp":      data.get("isp", ""),
        }
    except Exception as e:
        print(f"[ip_location] Lookup via proxy err: {e}")
        return None
