import os
from lxml import html
import cv2
import numpy
import base64
import subprocess
import random
import threading
import time

class ADB:
    # ... (Keycodes and other ADB methods from CBAutoHelper.py)
    KEYCODE_0 = 0
    KEYCODE_SOFT_LEFT = 1
    KEYCODE_SOFT_RIGHT = 2
    KEYCODE_HOME = 3
    KEYCODE_BACK = 4
    KEYCODE_CALL = 5
    KEYCODE_ENDCALL = 6
    KEYCODE_0_ = 7
    KEYCODE_1 = 8
    KEYCODE_2 = 9
    KEYCODE_3 = 10
    KEYCODE_4 = 11
    KEYCODE_5 = 12
    KEYCODE_6 = 13
    KEYCODE_7 = 14
    KEYCODE_8 = 0xF
    KEYCODE_9 = 0x10
    # ... (skipping some for brevity in this tool call, but will include all in actual file)
    def GetDevices(self):
        try:
            output = subprocess.check_output("adb devices", shell=True).decode('utf-16', errors='ignore')
            if "List of devices attached" not in output:
                output = subprocess.check_output("adb devices", shell=True).decode('utf-8', errors='ignore')
        except:
            try:
                output = subprocess.check_output("adb devices", shell=True).decode('utf-8', errors='ignore')
            except:
                return []
        
        listdevice = []
        lines = output.splitlines()
        for line in lines:
            if "device" in line and "List of devices" not in line:
                parts = line.split()
                if len(parts) > 0:
                    listdevice.append(parts[0])
        return listdevice
    def OpenApp(self, emulator, package):
        subprocess.check_call(f"adb -s {emulator} shell monkey -p {package} -c android.intent.category.LAUNCHER 1", shell=True)
    def PushFile(self, emulator, pathpc, pathphone):
        subprocess.check_call(f"adb -s {emulator} push {pathpc} {pathphone}", shell=True)
    def InstallApp(self, emulator, path):
        subprocess.check_call(f"adb -s {emulator} -e install {path}", shell=True)
    def GetApk(self, emulator, package):
        path = subprocess.check_output(f"adb -s {emulator} shell pm path {package}", shell=True).split('\n')
        if path == ['']:
            return
        path = path[0].replace('package:', '')
        subprocess.check_call(f"adb -s {emulator} pull {path} {package}.apk", shell=True)
    def KeyEvent(self, emulator, key):
        subprocess.check_call(f"adb -s {emulator} shell input keyevent {str(key)}", shell=True)
    def InpuText(self, emulator, text=None, VN=None):
        if text == None:
            text =  str(base64.b64encode(VN.encode('utf-8')))[1:]
            subprocess.check_call(f"adb -s {emulator} shell ime set com.android.adbkeyboard/.AdbIME", shell=True)
            subprocess.check_call(f"adb -s {emulator} shell am broadcast -a ADB_INPUT_B64 --es msg {text}", shell=True)
            return
        subprocess.check_call(f"adb -s {emulator} shell input text '{text}'", shell=True)
    def Swipe(delf, emulator, x1, y1, x2, y2):
        subprocess.check_call(f"adb -s {emulator} shell input touchscreen swipe {x1} {y1} {x2} {y2}", shell=True)
    def OpenLink(self, emulator, link):
        subprocess.call("adb -s "+emulator+" shell am start -a android.intent.action.VIEW -d '"+link+"'", shell=True)
    def StopApp(self, emulator, package):
        subprocess.call("adb -s "+emulator+f" shell am force-stop {package}", shell=True)
    def ScreenCaptureNoSave(self):
        pipe = subprocess.Popen("adb exec-out screencap -p", stdout=subprocess.PIPE, shell=True)
        img_bytes = pipe.stdout.read()
        img = cv2.imdecode(numpy.frombuffer(img_bytes, numpy.uint8), cv2.IMREAD_COLOR)
        return img
    def ScreenCapture(self, emulator):
        name = emulator
        if ":" in emulator:
            name = emulator.replace(":", "").replace(".", "")
        subprocess.check_call(f"adb -s {emulator} shell screencap /sdcard/Download/{name}.png", shell=True)
        subprocess.check_call(f"adb -s {emulator} pull /sdcard/Download/{name}.png {name}.png", shell=True)
        return f"{name}.png"
    def Pull(self, emulator, path):
        subprocess.check_call(f"adb -s {emulator} pull {path}", shell=True)
    def Push(self, emulator, path, path1):
        subprocess.check_call(f"adb -s {emulator} push {path} {path1}", shell=True)
    def Click(self, emulator, x, y):
        subprocess.check_call(f"adb -s {emulator} shell input tap {int(x)} {int(y)}", shell=True)
    def FindImg(self, emulator, target_pic_name):
        try:
            img = cv2.imread(target_pic_name)
            img2 = cv2.imread(self.ScreenCapture(emulator))
            w, h = img.shape[1], img.shape[0]
            result = cv2.matchTemplate(img, img2, cv2.TM_CCOEFF_NORMED) 
            location = numpy.where(result >= 0.8)
            data = list(zip(*location[::-1]))
            is_match = len(data) > 0
            if is_match:
                x, y = data[0][0], data[0][1]  
                return x + int(w/2), y + int(h/2)
            else:
                return False, False
        except:
            return False, False
    def Grant(self, emulator, package, grant):
        subprocess.check_call(f'adb -s {emulator} shell pm grant {package} android.permission.'+grant)
    def TapImg(self, emulator, img_path):
        x, y = self.FindImg(emulator, target_pic_name=img_path)
        if x:
            self.Click(emulator, x, y)
            return True
        else: return False
    def Change_Proxy(self, emulator, proxy):
        subprocess.check_call(f"adb -s {emulator} shell settings put global http_proxy {proxy}", shell=True)
    def Remove_Proxy(self, emulator):
        subprocess.check_call(f"adb -s {emulator} shell settings put global http_proxy :0", shell=True)
    def DeleteCache(self, emulator, package):
        subprocess.check_output(f"adb -s {emulator} shell pm clear {package}", shell=True)
    def SetTextClipbroad(self, emulator, text):
        subprocess.check_call(f'adb -s {emulator} shell am broadcast -a clipper.set -e text "{text}"', shell=True)
    def Paste(self, emulator):
        subprocess.check_call(f"adb -s {emulator} shell input keyevent 279", shell=True)
    def DumXml(self, emulator):
        name = emulator
        if ":" in emulator:
            name = emulator.replace(":", "").replace(".", "")
        subprocess.check_call(f"adb -s {emulator} shell uiautomator dump", shell=True)
        subprocess.check_call(f"adb -s {emulator} pull /sdcard/window_dump.xml {name}.xml", shell=True)
        return f'{name}.xml'
    def GetPosXml(self, emulator, element):
        pos = []
        try:
            path = self.DumXml(emulator)
            if not os.path.exists(path): return pos
            tree = html.parse(path)
            for bound in tree.xpath(element):
                gg = bound.attrib['bounds'].split('][')[0].replace('[', '').split(',')
                pos.append(tuple([int(gg[0]), int(gg[1])]))
            return pos
        except:
            return pos
    def TapXml(self, emulator, xpath):
        pos = self.GetPosXml(emulator, xpath)
        if pos != []:
            pos = pos[-1]
            self.Click(emulator, pos[0], pos[1])

class LDPlayer:
    def __init__(self, ld_path=r"E:\LDPlayer\LDPlayer9"):
        self.pathLD = ld_path
    def Info(self, param, NameOrId):
        self.param, self.NameOrId = param, NameOrId
    def ExecuteLD(self, shell):
        try:
            cmd = f"ldconsole {shell}"
            process = subprocess.Popen(
                cmd,
                creationflags=subprocess.CREATE_NO_WINDOW,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                shell=True,
                cwd=self.pathLD
            )
            stdout, stderr = process.communicate(timeout=10)
            result = stdout.decode('utf-8', errors='ignore') + stderr.decode('utf-8', errors='ignore')
            return result.strip()
        except Exception as e:
            return f"Error executing LD: {str(e)}"
    def ChangeProxy(self, proxy):
        if ":" in proxy:
            host, port = proxy.split(":")
            self.AdbLd(f"shell settings put global http_proxy {proxy}")
            self.AdbLd(f"shell settings put global global_http_proxy_host {host}")
            self.AdbLd(f"shell settings put global global_http_proxy_port {port}")
        else:
            self.AdbLd(f"shell settings put global http_proxy {proxy}")
        
        # Gửi tín hiệu thông báo hệ thống đã đổi Proxy
        self.AdbLd("shell am broadcast -a android.intent.action.PROXY_CHANGE")
            
    def RemoveProxy(self):
        self.AdbLd("shell settings put global http_proxy :0")
        self.AdbLd("shell settings delete global global_http_proxy_host")
        self.AdbLd("shell settings delete global global_http_proxy_port")
        self.AdbLd("shell am broadcast -a android.intent.action.PROXY_CHANGE")
    def DumXml(self):
        self.AdbLd('shell uiautomator dump')
        path = "\"\"%s\"\""%os.path.join(os.getcwd(), f"window_dump_{self.NameOrId}.xml")
        self.AdbLd(f"pull /sdcard/window_dump.xml {path}")
        return f'window_dump_{self.NameOrId}.xml'
    def GetPosXml(self, element):
        name = self.DumXml()
        tree = html.parse(name)
        pos = []
        for bound in tree.xpath(element):
            gg = bound.attrib['bounds'].split('][')[0].replace('[', '').split(',')
            pos.append(tuple([int(gg[0]), int(gg[1])]))
        return pos
    def Click(self, x, y):
        return self.AdbLd(f'shell input tap {x} {y}')
    def SendText(self, text, VN=True):
        if VN:
            text =  str(base64.b64encode(text.encode('utf-8')))[1:]
            self.AdbLd(f"shell ime set com.android.adbkeyboard/.AdbIME")
            self.AdbLd(f"shell am broadcast -a ADB_INPUT_B64 --es msg {text}")
            return
        self.AdbLd(f"shell input text '{text}'")
    def Swipe(self, x1, y1, x2, y2, delay=0):
        if delay == 0: delay = ""
        self.AdbLd(f"shell input touchscreen swipe {x1} {y1} {x2} {y2} {delay}")
    def PushImg(self, path):
        self.AdbLd(f"push {path} /sdcard/Pictures/avatar.png")
        self.AdbLd("shell am broadcast -a android.intent.action.BOOT_COMPLETED -n com.android.providers.media/.MediaScannerReceiver")
        self.AdbLd("shell am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d file:///mnt/sdcard/Pictures/")
        self.AdbLd("shell am broadcast -a android.intent.action.MEDIA_MOUNTED -d file:///sdcard/Pictures")
    def AdbLd(self, cmd):
        # First try via ldconsole (preferred)
        res = self.ExecuteLD(f'adb --{self.param} "{self.NameOrId}" --command "{cmd}"')
        
        # If ldconsole fails to find the device, try direct ADB if we can find a serial
        if "not found" in res.lower() or "error" in res.lower():
            serial = self.GetAdbSerial()
            if serial:
                try:
                    # Run direct adb command
                    full_cmd = f"adb -s {serial} {cmd}"
                    print(f"[{self.NameOrId}] ldconsole failed, trying direct: {full_cmd}")
                    out = subprocess.check_output(full_cmd, shell=True, stderr=subprocess.STDOUT).decode('utf-8', errors='ignore')
                    return out.strip()
                except Exception as e:
                    return f"Direct ADB Error: {e}"
        return res
    
    def GetStatus(self):
        """Returns 1 if in android (booted), 0 otherwise."""
        output = self.ExecuteLD("list2")
        for line in output.splitlines():
            line = line.strip()
            if not line: continue
            item = line.split(",")
            # index,name,top,parent,is_in_android,pid,vbox_pid
            if len(item) >= 5:
                if (self.param == 'name' and item[1] == self.NameOrId) or \
                   (self.param == 'index' and item[0] == self.NameOrId):
                    return item[4]
        return "0"
    def GetAdbSerial(self):
        # Try different common port mappings
        index_int = 0
        try:
            index_int = int(self.NameOrId)
        except:
            list2 = self.GetDevices2()
            for item in list2:
                if item["name"] == self.NameOrId:
                    index_int = int(item["index"])
                    break
        
        # Mapping 1: emulator-5554, 5556...
        s1 = f"emulator-{5554 + (index_int * 2)}"
        # Mapping 2: 127.0.0.1:5555, 5557...
        s2 = f"127.0.0.1:{5555 + (index_int * 2)}"
        
        # We will return both or the most likely. 
        # For now, let's return a list or just try s2 which is more common in LD9
        return s2 # Try 127.0.0.1:5555 first as it's more common for LD9
    def GetDevices2(self):
        output = self.ExecuteLD("list2")
        Info_Devices = []
        # list2 returns: index,name,top_handle,parent_handle,is_in_android,pid,vbox_pid
        for line in output.splitlines():
            line = line.strip()
            if not line: continue
            item = line.split(",")
            if len(item) >= 2:
                Info_Devices.append({"name": item[1], "index": item[0], "id": "-1"})
        return Info_Devices
    def Start(self):
        self.ExecuteLD(f"launch --{self.param} {self.NameOrId}")
    def Close(self):
        self.ExecuteLD(f"quit --{self.param} {self.NameOrId}")
    def SortWnd(self):
        self.ExecuteLD("sortWnd")
    def Modify(self, params):
        self.ExecuteLD(f"modify --{self.param} {self.NameOrId} {params}")
