import sys
import os

# Thêm đường dẫn C:\adb vào PATH của môi trường thực thi để adb, uiautomator2 và adbutils có thể nhận diện được.
os.environ["PATH"] += os.pathsep + r"C:\adb"

from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import qInstallMessageHandler, QtMsgType
from app.gui import MainApp

# Danh sách các warning cần bỏ qua
_SUPPRESSED = [
    "QVector<int>",
    "qRegisterMetaType",
    "Unable to enumerate family",
    "FONTSPRING",
]

def _qt_message_handler(msg_type, context, msg):
    """Lọc Qt warnings không cần thiết, chỉ in error/critical thật sự."""
    for pattern in _SUPPRESSED:
        if pattern in msg:
            return  # bỏ qua silently
    # In các message khác bình thường
    if msg_type in (QtMsgType.QtCriticalMsg, QtMsgType.QtFatalMsg):
        print(f"[Qt CRITICAL] {msg}", file=sys.stderr)
    elif msg_type == QtMsgType.QtWarningMsg:
        print(f"[Qt Warning] {msg}", file=sys.stderr)

def main():
    os.environ.setdefault("QT_LOGGING_RULES", "qt.qpa.fonts=false")

    app = QApplication(sys.argv)

    # Cài message handler để lọc warnings thừa
    qInstallMessageHandler(_qt_message_handler)

    window = MainApp()
    window.show()
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()