import requests
from PySide6.QtCore import QThread, Signal

"""
RequestWorker 类：用于在后台线程中发送 HTTP 请求，避免阻塞主线程。
Qt 多线程的基本用法是：继承 QThread 在 run() 里执行耗时任务；
通过 Signal 把结果发回主线程，在 UI 中用 connect 绑定槽函数更新界面，启动时只调用 start()。

QThread, run() 干活, Signal 传结果, start() 才是真开线程, UI 只在主线程更新。
"""

class RequestWorker(QThread):
    # 定义信号，用于传递结果回主线程
    finished_signal = Signal(object) # 传递 response 对象
    error_signal = Signal(str)       # 传递错误信息

    def __init__(self, method, url, headers, body):
        super().__init__()
        self.method = method
        self.url = url
        self.headers = headers
        self.body = body

    def run(self):
        try:
            # 发送请求
            response = requests.request(
                self.method, 
                self.url, 
                headers=self.headers, 
                data=self.body.encode('utf-8') if self.body else None
            )
            # emit() = 发射信号 Qt 会自动把这个信号：送回 主线程， 调用绑定的函数（槽）
            self.finished_signal.emit(response)  # 传递 response 对象， 包含状态码、头信息、内容等
        except Exception as e:
            self.error_signal.emit(str(e)) # 传递错误信息字符串
