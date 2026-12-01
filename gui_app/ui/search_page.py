from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFrame,
    QLineEdit, QPushButton, QMessageBox
)
from PySide6.QtCore import Signal

from gui_app.ui.threads import SearchThread
from gui_app.ui.result_page import ResultPage


class SearchPage(QWidget):
    """搜索框 + 结果列表 + 详情 + 资源类别，统一在一个页面内。"""

    search_finished = Signal(list)
    search_error = Signal(str)
    add_to_download = Signal(dict, list)

    def __init__(self):
        super().__init__()
        self.search_thread = None
        self.result_page = ResultPage()
        self.result_page.add_to_download.connect(self.add_to_download)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(10)

        search_bar = QFrame()
        search_bar.setObjectName("surface")
        bar_layout = QHBoxLayout(search_bar)
        bar_layout.setContentsMargins(14, 10, 14, 10)
        bar_layout.setSpacing(10)

        self.search_input = QLineEdit()
        self.search_input.setObjectName("searchInput")
        self.search_input.setPlaceholderText("搜索装扮 / 收藏集名称，回车即可搜索")
        self.search_input.returnPressed.connect(self.on_search)
        bar_layout.addWidget(self.search_input, 1)

        self.search_btn = QPushButton("搜索")
        self.search_btn.setObjectName("primaryButton")
        self.search_btn.setFixedWidth(100)
        self.search_btn.clicked.connect(self.on_search)
        bar_layout.addWidget(self.search_btn)

        layout.addWidget(search_bar)
        layout.addWidget(self.result_page, 1)

    def set_save_dir(self, save_dir: str):
        self.result_page.set_save_dir(save_dir)

    def refresh_status(self):
        self.result_page.refresh_status()

    @staticmethod
    def wait_covers():
        ResultPage.wait_covers()

    def on_search(self):
        keyword = self.search_input.text().strip()
        if not keyword:
            QMessageBox.warning(self, "提示", "请输入搜索关键词")
            return

        self.search_btn.setEnabled(False)
        self.search_btn.setText("搜索中...")
        self.search_input.setEnabled(False)

        self.search_thread = SearchThread(keyword)
        self.search_thread.finished.connect(self._on_search_finished)
        self.search_thread.error.connect(self._on_search_error)
        self.search_thread.start()

    def _on_search_finished(self, results: list):
        self.search_btn.setEnabled(True)
        self.search_btn.setText("搜索")
        self.search_input.setEnabled(True)
        self.result_page.set_results(results)
        self.search_finished.emit(results)

    def _on_search_error(self, error_msg: str):
        self.search_btn.setEnabled(True)
        self.search_btn.setText("搜索")
        self.search_input.setEnabled(True)
        self.search_error.emit(error_msg)
