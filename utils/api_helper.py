import requests
import time
import json

class TMProxy:
    def __init__(self, api_key):
        self.api_key = api_key
        self.base_url = "https://tmproxy.com/api/proxy"

    def get_new_proxy(self, status_signal=None, emulator_name="", id_location=0, id_isp=0):
        """
        Get a new proxy from TMProxy.
        If rate limited (code 5), waits and retries until success.
        Returns ip:port string on success, or None on other failures.
        """
        url = f"{self.base_url}/get-new-proxy"
        payload = {
            "api_key": self.api_key,
            "id_location": id_location,
            "id_isp": id_isp
        }
        headers = {
            'accept': 'application/json',
            'Content-Type': 'application/json'
        }

        while True:
            try:
                if status_signal:
                    status_signal.emit(emulator_name, "TMProxy: Requesting...")
                
                response = requests.post(url, headers=headers, json=payload, timeout=10)
                data = response.json()
                
                if data['code'] == 0:
                    # Success
                    proxy_data = data['data']
                    https_proxy = proxy_data.get('https')
                    if not https_proxy:
                        https_proxy = f"{proxy_data['public_ip']}:{proxy_data['https']}" if ':' not in proxy_data.get('https', '') else proxy_data['https']
                    
                    if status_signal:
                        status_signal.emit(emulator_name, f"TMProxy: OK ({https_proxy})")
                    return https_proxy
                
                elif data['code'] == 5:
                    # Rate limit -> Wait and Retry
                    msg = data.get('message', '')
                    # Try to parse seconds for cleaner display
                    import re
                    wait_time = 60 # Default
                    match = re.search(r'(\d+)', msg)
                    if match:
                        wait_time = int(match.group(1))
                    
                    # Log to terminal/debug
                    print(f"[{emulator_name}] TMProxy rate limit. Waiting {wait_time}s...")
                    
                    # Progress loop for UI status
                    for remaining in range(wait_time, 0, -1):
                        if status_signal:
                            status_signal.emit(emulator_name, f"TMProxy Wait {remaining}s...")
                        time.sleep(1)
                    
                    # Extra 1s buffer
                    if status_signal:
                        status_signal.emit(emulator_name, "TMProxy Retrying...")
                    time.sleep(1)
                    continue # Retry the request
                
                else:
                    # Other error (e.g., invalid key)
                    err_msg = data.get('message', 'Unknown Error')
                    if status_signal:
                        status_signal.emit(emulator_name, f"TMProxy Err: {err_msg}")
                    return None

            except Exception as e:
                if status_signal:
                    status_signal.emit(emulator_name, f"TMProxy Net Err: {str(e)[:20]}")
                # Don't loop infinitely on general exceptions (like connection refused)
                # Just return None so the automation can continue or fail gracefully
                return None

    @staticmethod
    def get_locations():
        """Fetch available locations from TMProxy API"""
        url = "https://tmproxy.com/api/proxy/location"
        try:
            res = requests.post(url, headers={'accept': 'application/json'}, json={}, timeout=5)
            data = res.json()
            if data.get('code') == 0 and 'data' in data and 'locations' in data['data']:
                return data['data']['locations']
        except Exception:
            pass
        return []

    @staticmethod
    def get_isps():
        """Fetch available ISPs from TMProxy API"""
        url = "https://tmproxy.com/api/proxy/isp"
        try:
            res = requests.post(url, headers={'accept': 'application/json'}, json={}, timeout=5)
            data = res.json()
            if data.get('code') == 0 and 'data' in data and 'list_isp' in data['data']:
                return data['data']['list_isp']
        except Exception:
            pass
        return []
