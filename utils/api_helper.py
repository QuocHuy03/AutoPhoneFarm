import requests
import time
import json

class TMProxy:
    def __init__(self, api_key):
        self.api_key = api_key
        self.base_url = "https://tmproxy.com/api/proxy"

    def get_new_proxy(self, status_signal=None, emulator_name=""):
        """
        Get a new proxy from TMProxy.
        If rate limited (code 5), waits and retries.
        Returns ip:port string on success, or None on failure.
        """
        url = f"{self.base_url}/get-new-proxy"
        payload = {
            "api_key": self.api_key,
            "id_location": 0, # Random
            "id_isp": 0 # Random
        }
        headers = {
            'accept': 'application/json',
            'Content-Type': 'application/json'
        }

        # No retry loop, one attempt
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
                # Rate limit -> Return None to use old proxy
                msg = data.get('message', '')
                # Try to parse seconds for cleaner display
                import re
                wait_time = "?"
                match = re.search(r'(\d+)', msg)
                if match:
                    wait_time = match.group(1)
                
                if status_signal:
                    status_signal.emit(emulator_name, f"TMProxy Wait {wait_time}s -> Old IP")
                return None
            
            else:
                # Other error
                err_msg = data.get('message', 'Unknown Error')
                if status_signal:
                    status_signal.emit(emulator_name, f"TMProxy Err: {err_msg}")
                return None

        except Exception as e:
            if status_signal:
                status_signal.emit(emulator_name, f"TMProxy Net Err: {str(e)}")
            # Return None to use old proxy
            return None
