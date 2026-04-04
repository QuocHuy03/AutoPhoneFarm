import sys
import os
import time
import subprocess
import lxml.etree as ET
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
    QPushButton, QComboBox, QTextEdit, QLabel, QLineEdit, QTreeWidget, 
    QTreeWidgetItem, QSplitter, QMessageBox, QHeaderView
)
from PyQt5.QtCore import Qt, pyqtSignal, QObject
import uiautomator2 as u2

# Thêm đường dẫn C:\adb vào PATH
import os
os.environ["PATH"] += os.pathsep + r"C:\adb"

class XPathCatcher(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AutoPhone - XPath Catcher")
        self.resize(1000, 700)
        self.device = None
        self.current_xml = None
        self.initUI()
        self.refresh_devices()

    def initUI(self):
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        layout = QVBoxLayout(main_widget)

        # Top Bar: Device Selection
        top_layout = QHBoxLayout()
        self.device_combo = QComboBox()
        self.device_combo.setMinimumWidth(200)
        top_layout.addWidget(QLabel("Thiết bị:"))
        top_layout.addWidget(self.device_combo)
        
        self.refresh_btn = QPushButton("Làm mới")
        self.refresh_btn.clicked.connect(self.refresh_devices)
        top_layout.addWidget(self.refresh_btn)

        self.connect_btn = QPushButton("Kết nối")
        self.connect_btn.clicked.connect(self.connect_device)
        top_layout.addWidget(self.connect_btn)

        top_layout.addStretch()
        layout.addLayout(top_layout)

        # Middle Splitter: Tree View and Details
        splitter = QSplitter(Qt.Horizontal)
        
        # Left side: Tree View
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        
        search_layout = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Tìm kiếm text hoặc resource-id...")
        self.search_input.returnPressed.connect(self.search_xml)
        search_layout.addWidget(self.search_input)
        
        self.search_btn = QPushButton("Tìm")
        self.search_btn.clicked.connect(self.search_xml)
        search_layout.addWidget(self.search_btn)
        left_layout.addLayout(search_layout)

        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Giao diện UI (Hierarchy)"])
        self.tree.itemClicked.connect(self.on_item_clicked)
        left_layout.addWidget(self.tree)
        
        self.capture_btn = QPushButton("CHỤP MÀN HÌNH (CAPTURE)")
        self.capture_btn.setStyleSheet("height: 40px; font-weight: bold; background-color: #4CAF50; color: white;")
        self.capture_btn.clicked.connect(self.capture_ui)
        left_layout.addWidget(self.capture_btn)

        splitter.addWidget(left_widget)

        # Right side: Node Info
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        
        right_layout.addWidget(QLabel("Thuộc tính Element:"))
        self.attr_text = QTextEdit()
        self.attr_text.setReadOnly(True)
        right_layout.addWidget(self.attr_text)

        right_layout.addWidget(QLabel("XPath gợi ý:"))
        self.xpath_text = QLineEdit()
        right_layout.addWidget(self.xpath_text)
        
        self.copy_btn = QPushButton("Copy XPath")
        self.copy_btn.clicked.connect(self.copy_xpath)
        right_layout.addWidget(self.copy_btn)
        
        right_layout.addStretch()
        splitter.addWidget(right_widget)

        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        layout.addWidget(splitter)

    def refresh_devices(self):
        self.device_combo.clear()
        try:
            output = subprocess.check_output(["adb", "devices"]).decode()
            lines = output.strip().split('\n')[1:]
            for line in lines:
                if 'device' in line:
                    id = line.split('\t')[0]
                    self.device_combo.addItem(id)
        except Exception as e:
            print(f"Lỗi refresh adb: {e}")

    def connect_device(self):
        serial = self.device_combo.currentText()
        if not serial:
            QMessageBox.warning(self, "Lỗi", "Vui lòng chọn thiết bị!")
            return
        
        try:
            self.device = u2.connect(serial)
            QMessageBox.information(self, "Thành công", f"Đã kết nối tới {serial}")
        except Exception as e:
            QMessageBox.critical(self, "Lỗi", f"Không thể kết nối: {e}")

    def capture_ui(self):
        if not self.device:
            QMessageBox.warning(self, "Lỗi", "Chưa kết nối thiết bị!")
            return
        
        self.capture_btn.setText("ĐANG CHỤP...")
        self.capture_btn.setEnabled(False)
        QApplication.processEvents()

        try:
            xml_str = self.device.dump_hierarchy()
            self.current_xml = ET.fromstring(xml_str.encode('utf-8'))
            self.populate_tree(self.current_xml)
        except Exception as e:
            QMessageBox.critical(self, "Lỗi", f"Không thể dump UI: {e}")
        finally:
            self.capture_btn.setText("CHỤP MÀN HÌNH (CAPTURE)")
            self.capture_btn.setEnabled(True)

    def populate_tree(self, root_node):
        self.tree.clear()
        root_item = self.create_tree_item(root_node)
        self.tree.addTopLevelItem(root_item)
        self.tree.expandToDepth(2)

    def create_tree_item(self, xml_node):
        # Display label
        tag = xml_node.tag
        cls = xml_node.get("class", "").split('.')[-1]
        text = xml_node.get("text", "")
        desc = xml_node.get("content-desc", "")
        res_id = xml_node.get("resource-id", "").split('/')[-1]
        
        label = f"<{cls}>"
        if text: label += f' text="{text}"'
        if desc: label += f' desc="{desc}"'
        if res_id: label += f' id="{res_id}"'
        
        item = QTreeWidgetItem([label])
        item.setData(0, Qt.UserRole, xml_node)
        
        for child in xml_node:
            item.addChild(self.create_tree_item(child))
            
        return item

    def generate_xpath(self, node):
        text = node.get("text")
        res_id = node.get("resource-id")
        desc = node.get("content-desc")
        
        options = []
        if text:
            options.append(f'//*[@text="{text}"]')
            options.append(f'//*[contains(@text, "{text}")]')
        if desc:
            options.append(f'//*[@content-desc="{desc}"]')
            options.append(f'//*[contains(@content-desc, "{desc}")]')
        if res_id:
            options.append(f'//*[@resource-id="{res_id}"]')
        
        # Add case-insensitive option if text is present
        if text and len(text) > 2:
            lower_text = text.lower()
            case_xpath = f"//*[contains(translate(@text, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{lower_text}')]"
            options.append(case_xpath)

        if not options:
            cls = node.get("class")
            return f'//{cls}'
            
        # Return the best one (absolute text match preferred)
        return options[0]

    def on_item_clicked(self, item, column):
        node = item.data(0, Qt.UserRole)
        if node is None: return
        
        # Build attribute text
        attrs = []
        for key, value in node.attrib.items():
            attrs.append(f"{key}: {value}")
        self.attr_text.setText("\n".join(attrs))
        
        # Show multiple XPath options in a list-like way or just the best one
        xpath = self.generate_xpath(node)
        self.xpath_text.setText(xpath)

    def search_xml(self):
        query = self.search_input.text().lower()
        if not query or not self.current_xml: return
        
        # Recursive search in tree
        def find_in_tree(item):
            node = item.data(0, Qt.UserRole)
            if node is not None:
                text = node.get("text", "").lower()
                res_id = node.get("resource-id", "").lower()
                desc = node.get("content-desc", "").lower()
                
                if query in text or query in res_id or query in desc:
                    return item
            
            for i in range(item.childCount()):
                res = find_in_tree(item.child(i))
                if res: return res
            return None

        # Start from top-level
        found_item = None
        for i in range(self.tree.topLevelItemCount()):
            found_item = find_in_tree(self.tree.topLevelItem(i))
            if found_item: break
            
        if found_item:
            self.tree.setCurrentItem(found_item)
            self.tree.scrollToItem(found_item)
            self.on_item_clicked(found_item, 0)
        else:
            QMessageBox.information(self, "Thông báo", "Không tìm thấy element tương ứng.")

    def copy_xpath(self):
        xpath = self.xpath_text.text()
        if xpath:
            QApplication.clipboard().setText(xpath)
            # Subtle visual feedback
            self.copy_btn.setText("ĐÃ COPY!")
            time.sleep(0.5)
            self.copy_btn.setText("Copy XPath")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = XPathCatcher()
    window.show()
    sys.exit(app.exec_())
