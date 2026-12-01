import os
import sys

from PySide6.QtCore import Qt, QSize
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QFrame, QHBoxLayout, QVBoxLayout,
    QLabel, QToolButton, QSizeGrip
)
from PySide6.QtGui import QIcon

from gui_app.config.style import YARKDOWN_STYLE
from gui_app.ui.icons import icon as app_icon
from gui_app.ui.library_page import LibraryPage


class TitleBar(QFrame):
    """自绘窗口标题栏：零圆角、硬边框，用应用自己的图标语言。"""

    def __init__(self, host: QMainWindow):
        super().__init__()
        self.host = host
        self.setObjectName("titleBar")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFixedHeight(40)
        self._drag_pos = None

        row = QHBoxLayout(self)
        row.setContentsMargins(12, 0, 6, 0)
        row.setSpacing(8)

        brand = QLabel()
        brand.setObjectName("titleIcon")
        if not host.windowIcon().isNull():
            brand.setPixmap(host.windowIcon().pixmap(18, 18))
        row.addWidget(brand)

        title = QLabel(host.windowTitle())
        title.setObjectName("titleText")
        row.addWidget(title)
        row.addStretch()

        self.min_btn = self._add_control("minimize", "windowControl", host.showMinimized, "最小化")
        self.max_btn = self._add_control("maximize", "windowControl", self._toggle_maximized, "最大化")
        self.close_btn = self._add_control("close", "closeControl", host.close, "关闭")
        self._update_maximize_icon()

    def _add_control(self, icon_name: str, object_name: str, callback, tip: str) -> QToolButton:
        button = QToolButton()
        button.setObjectName(object_name)
        button.setIcon(app_icon(icon_name, "#1a1a1a", 16))
        button.setIconSize(QSize(16, 16))
        button.setToolButtonStyle(Qt.ToolButtonIconOnly)
        button.setCursor(Qt.PointingHandCursor)
        button.setToolTip(tip)
        button.clicked.connect(callback)
        self.layout().addWidget(button)
        return button

    def _toggle_maximized(self):
        if self.host.isMaximized():
            self.host.showNormal()
        else:
            self.host.showMaximized()
        self._update_maximize_icon()

    def _update_maximize_icon(self):
        maximized = self.host.isMaximized()
        self.max_btn.setIcon(app_icon("restore" if maximized else "maximize", "#1a1a1a", 16))
        self.max_btn.setToolTip("还原" if maximized else "最大化")

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and not self.host.isMaximized():
            self._drag_pos = event.globalPosition().toPoint() - self.host.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_pos is not None and event.buttons() & Qt.LeftButton:
            self.host.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_pos = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._toggle_maximized()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)


class BiliGarbGUI(QMainWindow):
    """单一素材库窗口：左侧皮肤列表，右侧封面墙 / 详情 / 下载队列。"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Bili-skin · 装扮素材库")
        self.setMinimumSize(1040, 720)
        self.resize(1280, 820)
        self.setWindowFlags(self.windowFlags() | Qt.FramelessWindowHint)
        self._backdrop_applied = False
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAutoFillBackground(False)
        self._set_window_icon()
        self._init_ui()
        self.setStyleSheet(YARKDOWN_STYLE)

    def _init_ui(self):
        root = QWidget()
        root.setObjectName("appRoot")
        root.setAttribute(Qt.WA_StyledBackground, True)
        self._root = root

        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(2, 2, 2, 2)
        root_layout.setSpacing(0)

        self.title_bar = TitleBar(self)
        root_layout.addWidget(self.title_bar)

        self.library_page = LibraryPage()
        root_layout.addWidget(self.library_page, 1)
        self.setCentralWidget(root)

        # Frameless 窗口没有系统边框，右下角补一个尺寸拖拽手柄。
        self._size_grip = QSizeGrip(root)
        self._size_grip.setFixedSize(16, 16)
        self._size_grip.raise_()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        grip = getattr(self, "_size_grip", None)
        if grip is not None and self._root is not None:
            grip.move(self._root.width() - grip.width() - 2, self._root.height() - grip.height() - 2)
            grip.raise_()

    def showEvent(self, event):
        super().showEvent(event)
        if not self._backdrop_applied:
            self._backdrop_applied = True
            self._apply_windows_backdrop()

    def _apply_windows_backdrop(self):
        """Windows 11 原生 Acrylic 背景模糊；不支持时退回 Mica。"""
        if sys.platform != "win32":
            return
        try:
            import ctypes
            from ctypes import wintypes

            hwnd = int(self.winId())
            dwm = ctypes.windll.dwmapi

            def set_attr(attribute: int, value: int) -> int:
                data = wintypes.DWORD(value)
                return dwm.DwmSetWindowAttribute(
                    hwnd, attribute, ctypes.byref(data), ctypes.sizeof(data)
                )

            set_attr(20, 0)  # DWMWA_USE_IMMERSIVE_DARK_MODE：浅色标题栏
            hr = set_attr(38, 2)  # DWMWA_SYSTEMBACKDROP_TYPE：Acrylic 高斯模糊
            if hr != 0:
                set_attr(38, 3)  # 退回 Mica
            set_attr(33, 1)  # 直角窗口，配合柔和野兽派
        except Exception:
            pass

    def _set_window_icon(self):
        if getattr(sys, 'frozen', False):
            base_path = sys._MEIPASS
        else:
            base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        icon_path = os.path.join(base_path, "icon.ico")
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))

    def closeEvent(self, event):
        self.library_page.wait_covers()
        super().closeEvent(event)
