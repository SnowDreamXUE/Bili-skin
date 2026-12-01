import os
import sys
from typing import List, Dict

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QProgressBar, QTextEdit,
    QFileDialog, QMessageBox, QScrollArea, QFrame,
    QSizePolicy
)
from PySide6.QtCore import Qt, Signal, QSize, QSettings
from PySide6.QtGui import QFontMetrics

from gui_app.ui.icons import icon as app_icon
from gui_app.ui.style_utils import hard_shadow
from gui_app.ui.threads import DownloadThread


def compact_button_style(hover: str = "#f472b6", hover_text: str = "#ffffff") -> str:
    """下载行内的轻量按钮：细边、无阴影，避免一屏全是框。"""
    return f"""
        QPushButton {{
            background: #ffffff;
            border: 1px solid #262626;
            border-radius: 0px;
            color: #1a1a1a;
            font-size: 13px;
            font-weight: 700;
            padding: 4px 8px;
        }}
        QPushButton:hover {{ background: {hover}; color: {hover_text}; }}
        QPushButton:pressed {{ background: {hover}; color: {hover_text}; }}
        QPushButton:disabled {{
            background: #f5f5f5;
            color: #9ca3af;
            border-color: #9ca3af;
        }}
    """


def compact_progress_style(chunk: str) -> str:
    return f"""
        QProgressBar {{
            height: 6px;
            border: 1px solid #262626;
            border-radius: 0px;
            background: #f5f5f5;
            text-align: center;
            font-size: 10px;
            color: #1a1a1a;
        }}
        QProgressBar::chunk {{ background-color: {chunk}; border-radius: 0px; }}
    """


class DownloadItemWidget(QWidget):
    download_clicked = Signal(int)
    pause_clicked = Signal(int)
    terminate_clicked = Signal(int)
    delete_clicked = Signal(int)

    STATUS_WAITING = "waiting"
    STATUS_DOWNLOADING = "downloading"
    STATUS_PAUSED = "paused"
    STATUS_TERMINATED = "terminated"
    STATUS_COMPLETED = "completed"
    STATUS_FAILED = "failed"

    def __init__(self, task_id: int, name: str, item_type: str):
        super().__init__()
        self.task_id = task_id
        self.name = name
        self.item_type = item_type
        self.status = self.STATUS_WAITING
        self.setObjectName("downloadRow")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        top_layout = QHBoxLayout()
        top_layout.setSpacing(8)

        self.name_label = QLabel(f"[{self.item_type}] {self.name}")
        self.name_label.setStyleSheet("font-size: 14px; font-weight: 700; color: #1a1a1a;")
        self.name_label.setWordWrap(True)
        top_layout.addWidget(self.name_label, 1)

        self.download_btn = QPushButton("下载")
        self.download_btn.setIcon(app_icon("download", "#1a1a1a", 15))
        self.download_btn.setIconSize(QSize(15, 15))
        self.download_btn.setFixedWidth(76)
        self.download_btn.setStyleSheet(compact_button_style("#a3e635", "#1a1a1a"))
        self.download_btn.clicked.connect(self._on_download_clicked)
        top_layout.addWidget(self.download_btn)

        self.pause_btn = QPushButton("暂停")
        self.pause_btn.setIcon(app_icon("pause", "#1a1a1a", 15))
        self.pause_btn.setIconSize(QSize(15, 15))
        self.pause_btn.setFixedWidth(76)
        self.pause_btn.setStyleSheet(compact_button_style("#fbbf24", "#1a1a1a"))
        self.pause_btn.clicked.connect(self._on_pause_clicked)
        self.pause_btn.setEnabled(False)
        top_layout.addWidget(self.pause_btn)

        self.delete_btn = QPushButton("取消")
        self.delete_btn.setIcon(app_icon("trash", "#1a1a1a", 15))
        self.delete_btn.setIconSize(QSize(15, 15))
        self.delete_btn.setFixedWidth(76)
        self.delete_btn.setStyleSheet(compact_button_style("#f472b6", "#ffffff"))
        self.delete_btn.clicked.connect(self._on_delete_clicked)
        top_layout.addWidget(self.delete_btn)

        layout.addLayout(top_layout)

        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        self.progress_bar.setFormat("%p%")
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setStyleSheet(compact_progress_style("#a3e635"))
        layout.addWidget(self.progress_bar)

        self.setMinimumHeight(68)

    def _on_download_clicked(self):
        if self.status == self.STATUS_WAITING:
            self.download_clicked.emit(self.task_id)
        elif self.status == self.STATUS_PAUSED:
            self.pause_clicked.emit(self.task_id)

    def _on_pause_clicked(self):
        if self.status == self.STATUS_DOWNLOADING:
            self.pause_clicked.emit(self.task_id)
        elif self.status == self.STATUS_PAUSED:
            self.download_clicked.emit(self.task_id)

    def _on_delete_clicked(self):
        if self.status == self.STATUS_WAITING:
            self.delete_clicked.emit(self.task_id)
        elif self.status == self.STATUS_DOWNLOADING or self.status == self.STATUS_PAUSED:
            self.terminate_clicked.emit(self.task_id)
        elif self.status == self.STATUS_TERMINATED or self.status == self.STATUS_COMPLETED or self.status == self.STATUS_FAILED:
            self.delete_clicked.emit(self.task_id)

    def set_status(self, status: str):
        self.status = status

        if status == self.STATUS_DOWNLOADING:
            self.download_btn.setText("下载")
            self.download_btn.setEnabled(False)
            self.pause_btn.setText("暂停")
            self.pause_btn.setEnabled(True)
            self.delete_btn.setText("终止")
            self.delete_btn.setEnabled(True)
        elif status == self.STATUS_PAUSED:
            self.download_btn.setText("继续")
            self.download_btn.setEnabled(True)
            self.pause_btn.setText("暂停")
            self.pause_btn.setEnabled(False)
            self.delete_btn.setText("终止")
            self.delete_btn.setEnabled(True)
        elif status == self.STATUS_TERMINATED:
            self.download_btn.setText("下载")
            self.download_btn.setEnabled(True)
            self.pause_btn.setText("暂停")
            self.pause_btn.setEnabled(False)
            self.delete_btn.setText("删除")
            self.delete_btn.setEnabled(True)
        elif status == self.STATUS_COMPLETED:
            self.download_btn.setText("下载")
            self.download_btn.setEnabled(True)
            self.pause_btn.setText("暂停")
            self.pause_btn.setEnabled(False)
            self.delete_btn.setText("删除")
            self.delete_btn.setEnabled(True)
        elif status == self.STATUS_FAILED:
            self.download_btn.setText("下载")
            self.download_btn.setEnabled(True)
            self.pause_btn.setText("暂停")
            self.pause_btn.setEnabled(False)
            self.delete_btn.setText("删除")
            self.delete_btn.setEnabled(True)
        else:
            self.download_btn.setText("下载")
            self.download_btn.setEnabled(True)
            self.pause_btn.setText("暂停")
            self.pause_btn.setEnabled(False)
            self.delete_btn.setText("取消")
            self.delete_btn.setEnabled(True)

        chunk_colors = {
            self.STATUS_DOWNLOADING: "#a3e635",
            self.STATUS_PAUSED: "#fbbf24",
            self.STATUS_TERMINATED: "#9ca3af",
            self.STATUS_COMPLETED: "#a3e635",
            self.STATUS_FAILED: "#f472b6",
        }
        self.progress_bar.setStyleSheet(
            compact_progress_style(chunk_colors.get(status, "#a3e635"))
        )

        play_icon = "play" if status == self.STATUS_PAUSED else "download"
        self.download_btn.setIcon(app_icon(play_icon, "#1a1a1a", 15))
        self.pause_btn.setIcon(app_icon("pause", "#1a1a1a", 15))

    def set_progress(self, percent: int):
        self.progress_bar.setValue(percent)


class DownloadPage(QWidget):
    save_dir_changed = Signal(str)
    download_finished = Signal(dict, list)
    queue_changed = Signal()

    def __init__(self):
        super().__init__()
        self.download_queue: List[Dict] = []
        self.download_thread = None
        self.current_task_id = -1
        self._settings = QSettings("Bili-skin", "BiliGarbGUI")
        if getattr(sys, 'frozen', False):
            default_dir = os.path.dirname(sys.executable)
        else:
            default_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

        saved_dir = self._settings.value("downloadDir", "", type=str)
        self.save_dir = saved_dir if saved_dir and os.path.isdir(saved_dir) else default_dir
        self.task_widgets: Dict[int, DownloadItemWidget] = {}
        self.next_task_id = 0
        self.all_download_mode = False
        self.all_download_queue = []
        self.all_download_index = -1
        self.is_paused = False
        self.is_terminated = False
        self._init_ui()
        self.queue_changed.connect(self._update_pending_hint)
        self._update_pending_hint()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(12)

        toolbar_widget = QWidget()
        toolbar_layout = QHBoxLayout(toolbar_widget)
        toolbar_layout.setContentsMargins(0, 0, 0, 0)
        toolbar_layout.setSpacing(10)

        self.all_download_btn = QPushButton("全部下载")
        self.all_download_btn.setObjectName("primaryButton")
        self.all_download_btn.setIcon(app_icon("download", "#1a1a1a", 18))
        self.all_download_btn.setIconSize(QSize(18, 18))
        hard_shadow(self.all_download_btn, 4)
        self.all_download_btn.clicked.connect(self.on_all_download)
        toolbar_layout.addWidget(self.all_download_btn)

        self.clear_btn = QPushButton("清空列表")
        self.clear_btn.setObjectName("dangerButton")
        self.clear_btn.setIcon(app_icon("trash", "#1a1a1a", 18))
        self.clear_btn.setIconSize(QSize(18, 18))
        hard_shadow(self.clear_btn, 4)
        self.clear_btn.clicked.connect(self.on_clear_queue)
        toolbar_layout.addWidget(self.clear_btn)

        toolbar_layout.addStretch()

        self.path_btn = QPushButton()
        self.path_btn.setObjectName("pathButton")
        self.path_btn.setIcon(app_icon("folder", "#1a1a1a", 16))
        self.path_btn.setIconSize(QSize(16, 16))
        self.path_btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.path_btn.setMinimumWidth(280)
        self.path_btn.clicked.connect(self.on_select_save_dir)
        toolbar_layout.addWidget(self.path_btn)
        self._refresh_path_text()
        layout.addWidget(toolbar_widget, 1)

        list_panel = QFrame()
        list_panel.setObjectName("resourcePanel")
        list_panel_layout = QVBoxLayout(list_panel)
        list_panel_layout.setContentsMargins(0, 0, 0, 0)
        list_panel_layout.setSpacing(0)

        list_header = QWidget()
        list_header.setObjectName("resourceHeader")
        list_header.setAttribute(Qt.WA_StyledBackground, True)
        list_header_layout = QHBoxLayout(list_header)
        list_header_layout.setContentsMargins(14, 10, 14, 10)
        list_header_layout.setSpacing(8)
        pending_title = QLabel("待下载")
        pending_title.setObjectName("panelTitle")
        self.pending_hint = QLabel("共 0 项")
        self.pending_hint.setObjectName("panelHint")
        list_header_layout.addWidget(pending_title)
        list_header_layout.addWidget(self.pending_hint)
        list_header_layout.addStretch()
        list_panel_layout.addWidget(list_header)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setStyleSheet("""
            QScrollArea { border: none; background: transparent; }
            QScrollBar:vertical {
                width: 12px;
                background: transparent;
                margin: 0px;
            }
            QScrollBar::handle:vertical {
                background: #262626;
                border-radius: 0px;
                min-height: 32px;
            }
            QScrollBar::handle:vertical:hover { background: #f472b6; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
        """)

        self.scroll_content = QWidget()
        self.scroll_content.setStyleSheet("background: #ffffff;")
        scroll_area.viewport().setStyleSheet("background: #ffffff;")
        self.scroll_content.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        self.scroll_layout = QVBoxLayout(self.scroll_content)
        self.scroll_layout.setContentsMargins(12, 10, 12, 10)
        self.scroll_layout.setSpacing(8)
        self.scroll_layout.setAlignment(Qt.AlignTop)

        self.empty_hint_label = QLabel("暂无下载任务，请在左侧选中皮肤后添加")
        self.empty_hint_label.setStyleSheet("""
            QLabel {
                color: #6b7280;
                font-size: 13px;
                font-weight: 500;
                padding: 24px;
            }
        """)
        self.empty_hint_label.setAlignment(Qt.AlignCenter)
        self.scroll_layout.addWidget(self.empty_hint_label)

        scroll_area.setWidget(self.scroll_content)
        list_panel_layout.addWidget(scroll_area, 1)
        hard_shadow(list_panel, 4)
        layout.addWidget(list_panel, 5)

        log_panel = QFrame()
        log_panel.setObjectName("resourcePanel")
        log_layout = QVBoxLayout(log_panel)
        log_layout.setContentsMargins(0, 0, 0, 0)
        log_layout.setSpacing(0)

        log_header = QWidget()
        log_header.setObjectName("resourceHeader")
        log_header.setAttribute(Qt.WA_StyledBackground, True)
        log_header_layout = QHBoxLayout(log_header)
        log_header_layout.setContentsMargins(14, 10, 14, 10)
        log_header_layout.setSpacing(8)
        log_title = QLabel("下载日志")
        log_title.setObjectName("panelTitle")
        log_hint = QLabel("实时记录")
        log_hint.setObjectName("panelHint")
        log_header_layout.addWidget(log_title)
        log_header_layout.addWidget(log_hint)
        log_header_layout.addStretch()
        log_layout.addWidget(log_header)

        self.log_text = QTextEdit()
        self.log_text.setObjectName("logText")
        self.log_text.setReadOnly(True)
        self.log_text.setStyleSheet("""
            QTextEdit#logText {
                border: none;
                border-radius: 0px;
                font-size: 13px;
                font-family: Consolas, monospace;
                color: #1a1a1a;
                background-color: #ffffff;
                padding: 12px 14px;
            }
            QScrollBar:vertical {
                width: 12px;
                background: transparent;
                margin: 0px;
            }
            QScrollBar::handle:vertical {
                background: #262626;
                border-radius: 0px;
                min-height: 32px;
            }
            QScrollBar::handle:vertical:hover { background: #f472b6; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
        """)
        log_layout.addWidget(self.log_text, 1)
        hard_shadow(log_panel, 4)
        layout.addWidget(log_panel, 4)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._refresh_path_text()

    def _persist_save_dir(self):
        self._settings.setValue("downloadDir", self.save_dir)
        self._settings.sync()

    def _refresh_path_text(self):
        text = f"下载路径：{self.save_dir}"
        metrics = QFontMetrics(self.path_btn.font())
        available = max(120, self.path_btn.width() - 32)
        self.path_btn.setText(metrics.elidedText(text, Qt.ElideRight, available))
        self.path_btn.setToolTip(f"点击选择下载路径：{self.save_dir}")

    def _update_pending_hint(self):
        self.pending_hint.setText(f"共 {len(self.download_queue)} 项")

    def add_task(self, item: dict, resource_types: list):
        task_id = self.next_task_id
        self.next_task_id += 1

        name = item.get("name", "未知")
        part_id = item.get("part_id", 0)
        item_type = "收藏集" if part_id == 0 else "装扮"

        task_data = {
            "task_id": task_id,
            "item": item,
            "resource_types": resource_types
        }
        self.download_queue.append(task_data)

        self.empty_hint_label.hide()

        widget = DownloadItemWidget(task_id, name, item_type)
        widget.download_clicked.connect(self.on_single_download)
        widget.pause_clicked.connect(self.on_pause_download)
        widget.terminate_clicked.connect(self.on_terminate_download)
        widget.delete_clicked.connect(self.on_delete_task)
        self.task_widgets[task_id] = widget

        self.scroll_layout.addWidget(widget)
        self.queue_changed.emit()

    def on_select_save_dir(self, event=None):
        dir_path = QFileDialog.getExistingDirectory(self, "选择保存目录", self.save_dir)
        if dir_path:
            self.save_dir = dir_path
            self._persist_save_dir()
            self._refresh_path_text()
            self.save_dir_changed.emit(dir_path)

    def on_clear_queue(self):
        if self.download_thread and self.download_thread.isRunning():
            QMessageBox.warning(self, "提示", "正在下载中，无法清空队列")
            return

        for widget in self.task_widgets.values():
            widget.setParent(None)
        self.task_widgets.clear()
        self.download_queue.clear()
        self.next_task_id = 0
        self.current_task_id = -1
        self.all_download_mode = False
        self.all_download_queue = []
        self.all_download_index = -1

        self.empty_hint_label.show()
        self.queue_changed.emit()

    def on_delete_task(self, task_id: int):
        if self.download_thread and self.download_thread.isRunning() and self.current_task_id == task_id:
            QMessageBox.warning(self, "提示", "该任务正在下载中，请先终止")
            return

        widget = self.task_widgets.get(task_id)
        if widget:
            widget.setParent(None)
            del self.task_widgets[task_id]

        self.download_queue = [t for t in self.download_queue if t["task_id"] != task_id]

        if self.all_download_mode and task_id in self.all_download_queue:
            self.all_download_queue.remove(task_id)

        if len(self.task_widgets) == 0:
            self.empty_hint_label.show()
        self.queue_changed.emit()

    def on_terminate_download(self, task_id: int):
        if self.download_thread and self.download_thread.isRunning() and self.current_task_id == task_id:
            self.is_terminated = True
            self.download_thread.stop()
            self.log_text.append("下载已终止")

    def on_single_download(self, task_id: int):
        if self.all_download_mode:
            QMessageBox.warning(self, "提示", "全部下载模式下，请使用全部下载控制")
            return

        if self.download_thread and self.download_thread.isRunning() and self.current_task_id == task_id:
            if self.is_paused:
                self.is_paused = False
                self.download_thread.resume()
                self._update_widget_status(task_id, DownloadItemWidget.STATUS_DOWNLOADING)
                self.log_text.append("继续下载")
                return

        self._start_download(task_id, False)

    def on_pause_download(self, task_id: int):
        if self.download_thread and self.download_thread.isRunning() and self.current_task_id == task_id:
            self.is_paused = not self.is_paused
            if self.is_paused:
                self.download_thread.pause()
                self._update_widget_status(task_id, DownloadItemWidget.STATUS_PAUSED)
                self.log_text.append("下载已暂停")
            else:
                self.download_thread.resume()
                self._update_widget_status(task_id, DownloadItemWidget.STATUS_DOWNLOADING)
                self.log_text.append("继续下载")

    def on_all_download(self):
        if self.download_thread and self.download_thread.isRunning():
            if self.is_paused:
                self.is_paused = False
                self.download_thread.resume()
                self._update_widget_status(self.current_task_id, DownloadItemWidget.STATUS_DOWNLOADING)
                self.log_text.append("继续下载...")
                return
            return

        waiting_tasks = [t for t in self.download_queue if self.task_widgets[t["task_id"]].status == DownloadItemWidget.STATUS_WAITING]
        if not waiting_tasks:
            QMessageBox.warning(self, "提示", "没有等待下载的任务")
            return

        self.all_download_mode = True
        self.all_download_queue = [t["task_id"] for t in waiting_tasks]
        self.all_download_index = 0

        self.all_download_btn.setEnabled(False)
        self.clear_btn.setEnabled(False)

        self._start_next_all_download()

    def _start_next_all_download(self):
        if self.all_download_index >= len(self.all_download_queue):
            self.log_text.append("所有任务下载完成！")
            self.all_download_mode = False
            self.all_download_queue = []
            self.all_download_index = -1
            self.all_download_btn.setEnabled(True)
            self.clear_btn.setEnabled(True)
            return

        task_id = self.all_download_queue[self.all_download_index]
        self._start_download(task_id, True)

    def _start_download(self, task_id: int, is_all_download: bool):
        task_data = next((t for t in self.download_queue if t["task_id"] == task_id), None)
        if not task_data:
            return

        if self.download_thread and self.download_thread.isRunning():
            return

        self.current_task_id = task_id
        self.is_paused = False
        self.is_terminated = False

        widget = self.task_widgets.get(task_id)
        if widget:
            widget.set_status(DownloadItemWidget.STATUS_DOWNLOADING)
            widget.set_progress(0)

        current_item = task_data["item"]
        resource_types = task_data["resource_types"]
        name = current_item.get("name", "未知")
        part_id = current_item.get("part_id", 0)
        item_type = "收藏集" if part_id == 0 else "装扮"

        self.log_text.append(f"开始下载：[{item_type}] {name}")

        self.download_thread = DownloadThread(current_item, self.save_dir, resource_types)
        self.download_thread.progress.connect(lambda p, f, tid=task_id: self.on_download_progress(tid, p, f))
        self.download_thread.finished.connect(lambda c, tid=task_id, all_dl=is_all_download: self.on_download_finished(tid, c, all_dl))
        self.download_thread.error.connect(lambda e, tid=task_id, all_dl=is_all_download: self.on_download_error(tid, e, all_dl))
        self.download_thread.log.connect(self.on_download_log)
        self.download_thread.start()

    def _update_widget_status(self, task_id: int, status: str):
        widget = self.task_widgets.get(task_id)
        if widget:
            widget.set_status(status)

    def on_download_progress(self, task_id: int, percent: int, file_name: str):
        widget = self.task_widgets.get(task_id)
        if widget:
            widget.set_progress(percent)

    def on_download_log(self, log_msg: str):
        self.log_text.append(log_msg)

    def on_download_finished(self, task_id: int, count: int, is_all_download: bool):
        if self.is_terminated:
            self._update_widget_status(task_id, DownloadItemWidget.STATUS_TERMINATED)
            self.log_text.append("下载已终止")
        else:
            widget = self.task_widgets.get(task_id)
            if widget:
                widget.set_status(DownloadItemWidget.STATUS_COMPLETED)
                widget.set_progress(100)

            task_data = next((t for t in self.download_queue if t["task_id"] == task_id), None)
            if task_data:
                item = task_data["item"]
                name = item.get("name", "未知")
                part_id = item.get("part_id", 0)
                item_type = "收藏集" if part_id == 0 else "装扮"
                self.log_text.append(f"✓ [{item_type}] {name} 下载完成，共 {count} 个文件")
                self.download_finished.emit(item, task_data["resource_types"])

        if is_all_download:
            self.all_download_index += 1
            self._start_next_all_download()
        else:
            self.current_task_id = -1

    def on_download_error(self, task_id: int, error_msg: str, is_all_download: bool):
        if self.is_terminated:
            self._update_widget_status(task_id, DownloadItemWidget.STATUS_TERMINATED)
        else:
            widget = self.task_widgets.get(task_id)
            if widget:
                widget.set_status(DownloadItemWidget.STATUS_FAILED)

            task_data = next((t for t in self.download_queue if t["task_id"] == task_id), None)
            if task_data and not self.is_terminated:
                item = task_data["item"]
                name = item.get("name", "未知")
                part_id = item.get("part_id", 0)
                item_type = "收藏集" if part_id == 0 else "装扮"
                self.log_text.append(f"✗ [{item_type}] {name} 下载失败：{error_msg}")

        if is_all_download:
            self.all_download_index += 1
            self._start_next_all_download()
        else:
            self.current_task_id = -1