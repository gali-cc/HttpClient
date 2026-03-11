import os
import sys
import json
from pathlib import Path

from PySide6.QtWidgets import (QApplication, QMainWindow, QPushButton,
                               QLineEdit, QComboBox, QTableWidget, QTextBrowser, QLabel,
                               QHeaderView, QMessageBox, QTableWidgetItem, QTextEdit)
from PySide6.QtUiTools import QUiLoader
from PySide6.QtCore import QFile
from requestWorker import RequestWorker

HEADER_PRESETS = {
    "Content-Type": "application/json",  # 常用 JSON 请求
    "Accept": "application/json, text/plain, */*",  # 支持返回 JSON / 文本
    "Accept-Encoding": "gzip, deflate, br",  # 浏览器常用压缩
    "Accept-Language": "zh-CN,zh;q=0.9,en-US;q=0.8,en;q=0.7",  # 中文 + 英文
    "Authorization": "Bearer <your_token_here>",  # Bearer Token，可替换
    "Cookie": "sessionid=123456789; token=abcdefg",  # 模拟登录后的 Cookie
    "Cache-Control": "no-cache",
    "Pragma": "no-cache",
    "Connection": "keep-alive",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/117.0.0.0 Safari/537.36",  # 浏览器 UA
    "Referer": "https://example.com",  # 来源 URL，可自定义
    "Origin": "https://example.com",   # 跨域请求 Origin
    "X-Requested-With": "XMLHttpRequest",  # AJAX 请求标识
    "X-Custom-Header": ""  # 自定义，可空
}

def resource_path(relative_path):
    """
    兼容 开发环境 / PyInstaller 打包环境
    """
    if hasattr(sys, "_MEIPASS"):
        # PyInstaller 解包后的临时目录
        return Path(sys._MEIPASS) / relative_path
    return Path(__file__).parent / relative_path

class HttpClientWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        
        # 加载 UI 文件
        loader = QUiLoader()
        # base_path = os.path.dirname(__file__)
        # ui_file = QFile(os.path.join(base_path, 'ui/httpclient.ui'))
        # ui_file.open(QFile.ReadOnly)
        # self.ui = loader.load(ui_file)
        # ui_file.close()
        ui_path = resource_path("ui/httpclient.ui") # 获取 UI 文件路径

        ui_file = QFile(str(ui_path))
        if not ui_file.open(QFile.ReadOnly):
            raise RuntimeError(f"Cannot open UI file: {ui_path}")
        self.ui = loader.load(ui_file, self)
        ui_file.close()
        
        # 获取控件引用
        self.url_line = self.ui.findChild(QLineEdit, 'URLLine')
        self.methods_box = self.ui.findChild(QComboBox, 'methodComboBox')
        self.send_button = self.ui.findChild(QPushButton, 'SendButton')
        self.headers_table = self.ui.findChild(QTableWidget, 'Headers')
        self.add_header_btn = self.ui.findChild(QPushButton, 'AddHeaderButton')
        self.del_header_btn = self.ui.findChild(QPushButton, 'DelHeaderButton')
        self.body_edit = self.ui.findChild(QTextEdit, 'MessageBody')
             
        self.response_browser = self.ui.findChild(QTextBrowser, 'Response')
        self.status_label = self.ui.findChild(QLabel, 'StatusCode')
        self.clear_button = self.ui.findChild(QPushButton, 'ClearButton')

        # 初始化 HTTP 方法
        self.methods_box.addItems(['GET', 'POST', 'PUT', 'DELETE', 'PATCH', 'HEAD', 'OPTIONS'])
        
        # 连接信号与槽
        self.send_button.clicked.connect(self.send_request)
        self.add_header_btn.clicked.connect(self.add_header)
        self.del_header_btn.clicked.connect(self.del_header)
        self.clear_button.clicked.connect(self.clear_response)
        
        # 显示窗口
        self.ui.show()

    def add_header(self):
        """添加请求头行"""
        row_count = self.headers_table.rowCount() # 获取当前行数
        self.headers_table.insertRow(row_count) # 插入新行

        # 1. Key 列：可编辑下拉
        combo = QComboBox()
        combo.addItems(HEADER_PRESETS.keys())
        combo.setEditable(True) # 允许用户输入自定义头
        combo.setInsertPolicy(QComboBox.NoInsert) # 用户输入的新内容 不会添加到下拉列表。下拉列表保持原来的预设项不变。
        self.headers_table.setCellWidget(row_count, 0, combo) # 插入下拉列表到 Key 列

        # 2. Value 列：普通可编辑单元格
        key = combo.currentText()
        default_value = HEADER_PRESETS.get(key, "")
        self.headers_table.setItem(row_count, 1, QTableWidgetItem(default_value))

        # 3️. 如果 Key 改变，自动更新 Value, 并保持下拉列表的原始项
        combo.currentTextChanged.connect(
            lambda text, r=row_count: self.headers_table.setItem(
                r, 1, QTableWidgetItem(HEADER_PRESETS.get(text, ""))
            )
        )


    def del_header(self):
        """删除选中的请求头行"""
        current_row = self.headers_table.currentRow()
        if current_row >= 0:
            self.headers_table.removeRow(current_row)

    def clear_response(self):
        """清除响应区域"""
        self.response_browser.clear()
        self.status_label.setText("")

    def get_headers(self):
        """从表格中获取请求头"""
        headers = {}
        row_count = self.headers_table.rowCount()
        for i in range(row_count):
            key_item = self.headers_table.item(i, 0)
            value_item = self.headers_table.item(i, 1)
            if key_item and value_item and key_item.text().strip():
                headers[key_item.text().strip()] = value_item.text().strip()
        return headers

    def send_request(self):
        """发送 HTTP 请求"""
        url = self.url_line.text().strip()
        method = self.methods_box.currentText()
        headers = self.get_headers()
        body = self.body_edit.toPlainText()
        
        if not url:
            QMessageBox.warning(self.ui, "警告", "请输入 URL")
            return

        # 禁用发送按钮，防止重复点击
        self.send_button.setEnabled(False)
        self.send_button.setText("发送中...")
        self.status_label.setText("Sending...")
        self.response_browser.clear()

        # 创建并启动线程
        self.worker = RequestWorker(method, url, headers, body)
        self.worker.finished_signal.connect(self.handle_response) # 连接成功信号槽
        self.worker.error_signal.connect(self.handle_error)   # 连接错误信号槽
        self.worker.finished.connect(self.worker.deleteLater) # 线程结束后清理
        self.worker.start() # 启动线程

    def handle_response(self, response):
        """处理请求成功响应"""
        try:
            # 恢复按钮状态
            self.send_button.setEnabled(True)
            self.send_button.setText("发送")

            # 更新状态码
            self.status_label.setText(str(response.status_code))
            
            # 构建响应头部分
            # 尝试获取 HTTP 版本
            http_version = "HTTP/1.1"
            if hasattr(response.raw, 'version'):
                if response.raw.version == 10:
                    http_version = "HTTP/1.0"
                elif response.raw.version == 11:
                    http_version = "HTTP/1.1"
            
            full_response = f"{http_version} {response.status_code} {response.reason}\n"
            
            for key, value in response.headers.items():
                full_response += f"{key}: {value}\n"
            
            full_response += "\n" # 空行分隔头部和主体

            # 更新响应内容
            # 尝试格式化 JSON
            try:
                json_data = response.json()
                formatted_json = json.dumps(json_data, indent=4, ensure_ascii=False)
                full_response += formatted_json
            except ValueError:
                # 如果不是 JSON，直接显示文本
                full_response += response.text
                
            self.response_browser.setPlainText(full_response)
        except Exception as e:
            self.handle_error(f"处理响应时出错: {str(e)}")

    def handle_error(self, error_msg):
        """处理请求错误"""
        self.send_button.setEnabled(True)
        self.send_button.setText("发送")
        self.response_browser.setPlainText(f"请求发生错误: {error_msg}")
        self.status_label.setText("Error")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = HttpClientWindow()
    sys.exit(app.exec())
