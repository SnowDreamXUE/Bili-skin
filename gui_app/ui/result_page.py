import os

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QListWidget, QListWidgetItem, QPushButton, QLabel,
    QMessageBox, QCheckBox, QFrame, QSizePolicy
)
from PySide6.QtCore import (
    Qt, Signal, QUrl, QObject, QRunnable, QThreadPool, QSize, QRect, QPointF
)
from PySide6.QtGui import (
    QPixmap, QDesktopServices, QPainter, QColor, QBrush, QPen, QPolygonF, QFontMetrics
)

from gui_app.config.api import HEADERS
from gui_app.core.downloader import Downloader
from gui_app.ui.style_utils import hard_shadow


class CoverSignals(QObject):
    loaded = Signal(int, bytes)
    failed = Signal(int)


class CoverTask(QRunnable):
    """封面下载任务交给线程池托管，避免 QThread 对象被提前回收导致闪退。"""

    def __init__(self, token: int, url: str, signals: CoverSignals):
        super().__init__()
        self.token = token
        self.url = url
        self.signals = signals

    def run(self):
        import requests  # 延迟加载：启动时不导入网络栈

        try:
            resp = requests.get(self.url, headers=HEADERS, timeout=5)
            resp.raise_for_status()
            self.signals.loaded.emit(self.token, resp.content)
        except RuntimeError:
            # 应用关闭时信号对象已释放，直接忽略
            pass
        except Exception:
            try:
                self.signals.failed.emit(self.token)
            except RuntimeError:
                pass


class NiceCheckBox(QCheckBox):
    """柔和野兽派勾选框：零圆角、2px 深灰边、选中后柔粉填充。"""

    def __init__(self, text: str = "", object_name: str = "resourceCheck"):
        super().__init__(text)
        self.setObjectName(object_name)
        self.setCursor(Qt.PointingHandCursor)
        self.setProperty("softCheck", True)
        font = self.font()
        font.setPointSize(10)
        font.setBold(True)
        self.setFont(font)
        self.setStyleSheet(
            f"QCheckBox#{object_name} {{ color: #1a1a1a; font-size: 15px; font-weight: 700; }}"
        )

    def sizeHint(self):
        size = super().sizeHint()
        width = 30 + self.fontMetrics().horizontalAdvance(self.text()) + 8
        size.setWidth(max(size.width(), width))
        size.setHeight(max(size.height(), 32))
        return size

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        box = QRect(0, (self.height() - 20) // 2, 20, 20)
        state = self.checkState()
        checked = state == Qt.Checked
        partial = state == Qt.PartiallyChecked
        enabled = self.isEnabled()

        background = QColor("#f472b6") if checked else QColor("#38bdf8") if partial else QColor("#ffffff")
        border = QColor("#262626")
        mark_color = QColor("#1a1a1a")
        if not enabled:
            background = QColor("#f5f5f5")
            border = QColor("#9ca3af")
            mark_color = QColor("#9ca3af")

        painter.setBrush(QBrush(background))
        painter.setPen(QPen(border, 2))
        painter.drawRect(box)

        if checked:
            painter.setPen(QPen(mark_color, 2, Qt.SolidLine, Qt.SquareCap, Qt.MiterJoin))
            check = QPolygonF([
                QPointF(box.left() + 4, box.center().y()),
                QPointF(box.left() + 8, box.bottom() - 4),
                QPointF(box.right() - 4, box.top() + 4),
            ])
            painter.drawPolyline(check)
        elif partial:
            painter.setPen(QPen(mark_color, 2, Qt.SolidLine, Qt.SquareCap, Qt.MiterJoin))
            painter.drawLine(box.left() + 4, box.center().y(), box.right() - 4, box.center().y())

        painter.setPen(QColor("#1a1a1a") if enabled else QColor("#9ca3af"))
        painter.drawText(self.rect().adjusted(30, 0, -4, 0), Qt.AlignVCenter, self.text())


class ResourceCard(QWidget):
    """一个资源类别卡片：未下载可勾选，已下载改为“打开本地文件夹”。"""

    def __init__(self, key: str, label: str):
        super().__init__()
        self.resource_key = key
        self.item = None
        self.save_dir = ""
        self.path = ""
        self.setObjectName("resourceCard")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setMinimumHeight(64)
        self.setMinimumWidth(280)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        hard_shadow(self, offset=4)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(8)

        metrics = QFontMetrics(self.font())
        self.checkbox = NiceCheckBox("", object_name="resourceCheck")
        self.name_label = QLabel(label)
        self.name_label.setObjectName("resourceName")
        self.name_label.setMinimumWidth(60)
        self.name_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        layout.addWidget(self.checkbox)
        layout.addWidget(self.name_label, 1)

        self.status_label = QLabel("未下载")
        self.status_label.setObjectName("resourceStatus")
        self.status_label.setMinimumWidth(metrics.horizontalAdvance("未下载") + 24)
        layout.addWidget(self.status_label)

        self.open_btn = QPushButton("打开本地文件夹")
        self.open_btn.setObjectName("ghostButton")
        self.open_btn.setMinimumWidth(metrics.horizontalAdvance("打开本地文件夹") + 28)
        self.open_btn.hide()
        self.open_btn.clicked.connect(self._open_folder)
        layout.addWidget(self.open_btn)

    def set_downloaded(self, downloaded: bool, path: str):
        self.path = path
        self.checkbox.setVisible(not downloaded)
        self.name_label.setVisible(True)
        self.open_btn.setVisible(downloaded)
        self.status_label.setText("已下载" if downloaded else "未下载")
        self.setProperty("downloaded", downloaded)
        self.status_label.setProperty("downloaded", downloaded)
        self.name_label.setProperty("downloaded", downloaded)
        for widget in (self, self.status_label, self.name_label):
            widget.style().unpolish(widget)
            widget.style().polish(widget)

    def _open_folder(self):
        if self.path and os.path.isdir(self.path):
            QDesktopServices.openUrl(QUrl.fromLocalFile(self.path))


class ResultItemWidget(QWidget):
    """YarkText 风格列表行：类型图标 + 名称 + 状态徽标。"""

    def __init__(self, name: str, item_type: str, downloaded: bool):
        super().__init__()
        self.setObjectName("resultItemRow")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 3, 10, 3)
        layout.setSpacing(8)

        self.type_icon = QLabel("装" if item_type == "装扮" else "藏")
        self.type_icon.setObjectName("resultTypeIcon")
        self.type_icon.setFixedSize(20, 20)
        self.type_icon.setAlignment(Qt.AlignCenter)

        self.name_label = QLabel(name)
        self.name_label.setObjectName("resultName")
        self.name_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

        self.status_label = QLabel()
        self.status_label.setObjectName("resultStatus")
        self.set_downloaded(downloaded)

        layout.addWidget(self.type_icon)
        layout.addWidget(self.name_label, 1)
        layout.addWidget(self.status_label)

    def set_downloaded(self, downloaded: bool):
        self.status_label.setText("已下载" if downloaded else "未下载")
        self.status_label.setProperty("downloaded", downloaded)
        self.status_label.style().unpolish(self.status_label)
        self.status_label.style().polish(self.status_label)


class ResultPage(QWidget):
    add_to_download = Signal(dict, list)

    def __init__(self):
        super().__init__()
        self.search_results = []
        self.selected_item = None
        self.resource_cards = {}
        self.added_item_ids = set()
        self.save_dir = ""
        self._cover_token = 0
        self._cover_pixmap = None
        self._cover_url = ""
        self._cover_signals = CoverSignals()
        self._cover_signals.loaded.connect(self._on_cover_loaded)
        self._cover_signals.failed.connect(self._on_cover_failed)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(12)

        # 上半部分：搜索列表 + 详情/封面预览（占小比例）
        upper = QWidget()
        upper.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        upper_layout = QHBoxLayout(upper)
        upper_layout.setContentsMargins(0, 0, 0, 0)
        upper_layout.setSpacing(12)

        result_group = QWidget()
        result_group.setObjectName("surface")
        result_layout = QVBoxLayout(result_group)
        result_layout.setContentsMargins(0, 0, 0, 0)
        result_layout.setSpacing(0)

        result_header = QWidget()
        result_header.setObjectName("resourceHeader")
        result_header.setAttribute(Qt.WA_StyledBackground, True)
        header_row = QHBoxLayout(result_header)
        header_row.setContentsMargins(14, 10, 14, 10)
        header_row.setSpacing(8)

        result_title = QLabel("搜索结果")
        result_title.setObjectName("panelTitle")
        header_row.addWidget(result_title)

        self.count_label = QLabel("")
        self.count_label.setObjectName("panelHint")
        header_row.addWidget(self.count_label)
        header_row.addStretch()
        result_layout.addWidget(result_header)

        self.result_list = QListWidget()
        self.result_list.setObjectName("resultList")
        self.result_list.setSpacing(4)
        self.result_list.itemClicked.connect(self.on_select_item)
        result_layout.addWidget(self.result_list)
        self._show_empty_result_hint()
        upper_layout.addWidget(result_group, 1)

        # 详情区：左边封面大图，右边文字信息，去掉“详细信息”标题
        detail_group = QFrame()
        detail_group.setObjectName("surface")
        detail_layout = QHBoxLayout(detail_group)
        detail_layout.setContentsMargins(12, 12, 12, 12)
        detail_layout.setSpacing(12)

        self.cover_label = QLabel("暂无封面")
        self.cover_label.setObjectName("coverPreview")
        self.cover_label.setFixedWidth(140)
        self.cover_label.setMinimumHeight(180)
        self.cover_label.setScaledContents(False)
        self.cover_label.setAlignment(Qt.AlignCenter)
        detail_layout.addWidget(self.cover_label)

        info_column = QVBoxLayout()
        info_column.setContentsMargins(0, 0, 0, 0)
        info_column.setSpacing(6)

        self.info_name = QLabel("选择一个项目查看详情")
        self.info_name.setObjectName("detailName")
        self.info_name.setWordWrap(True)
        info_column.addWidget(self.info_name)

        self.info_type = QLabel("")
        self.info_type.setObjectName("detailType")
        info_column.addWidget(self.info_type)

        self.info_rows = QVBoxLayout()
        self.info_rows.setContentsMargins(0, 0, 0, 0)
        self.info_rows.setSpacing(4)
        info_column.addLayout(self.info_rows)
        info_column.addStretch()

        detail_layout.addLayout(info_column, 1)
        upper_layout.addWidget(detail_group, 1)
        layout.addWidget(upper, 1)

        # 下半部分：资源面板（YarkText 风格面板内标题，不用浮在边框上的 GroupBox）
        self.resource_group = QFrame()
        self.resource_group.setObjectName("resourcePanel")
        self.resource_group.setEnabled(False)
        self.resource_group.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        panel_layout = QVBoxLayout(self.resource_group)
        panel_layout.setContentsMargins(0, 0, 0, 0)
        panel_layout.setSpacing(0)

        resource_header = QWidget()
        resource_header.setObjectName("resourceHeader")
        resource_header.setAttribute(Qt.WA_StyledBackground, True)
        header_row = QHBoxLayout(resource_header)
        header_row.setContentsMargins(14, 10, 14, 10)
        header_row.setSpacing(8)

        panel_title = QLabel("下载资源")
        panel_title.setObjectName("panelTitle")
        header_row.addWidget(panel_title)

        self.resource_hint = QLabel("勾选要下载的资源")
        self.resource_hint.setObjectName("panelHint")
        header_row.addWidget(self.resource_hint)
        header_row.addStretch()
        panel_layout.addWidget(resource_header)

        grid_host = QWidget()
        self.resource_layout = QGridLayout(grid_host)
        self.resource_layout.setContentsMargins(14, 12, 14, 14)
        self.resource_layout.setSpacing(10)
        self.resource_layout.setAlignment(Qt.AlignTop)
        panel_layout.addWidget(grid_host, 1)

        action_row = QWidget()
        action_row.setObjectName("actionRow")
        action_row.setAttribute(Qt.WA_StyledBackground, True)
        action_layout = QHBoxLayout(action_row)
        action_layout.setContentsMargins(14, 10, 14, 10)
        action_layout.setSpacing(10)

        self.resource_summary = QLabel("请选择资源")
        self.resource_summary.setObjectName("panelHint")
        action_layout.addWidget(self.resource_summary)
        action_layout.addStretch()

        self.add_all_btn = QPushButton("一键添加所有")
        self.add_all_btn.setObjectName("ghostButton")
        self.add_all_btn.clicked.connect(self.on_add_all_to_download)
        self.add_all_btn.setEnabled(False)
        action_layout.addWidget(self.add_all_btn)

        self.add_btn = QPushButton("添加到下载列表")
        self.add_btn.setObjectName("primaryButton")
        self.add_btn.clicked.connect(self.on_add_to_download)
        self.add_btn.setEnabled(False)
        action_layout.addWidget(self.add_btn)
        panel_layout.addWidget(action_row)

        layout.addWidget(self.resource_group, 3)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._cover_pixmap is not None:
            self._show_pixmap(self._cover_pixmap)

    @staticmethod
    def wait_covers():
        QThreadPool.globalInstance().waitForDone()

    def _show_pixmap(self, pixmap: QPixmap):
        scaled = pixmap.scaled(
            self.cover_label.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation
        )
        self.cover_label.setPixmap(scaled)

    def _clear_resource_cards(self):
        for card in self.resource_cards.values():
            card.setParent(None)
        self.resource_cards.clear()

    def _clear_info_rows(self):
        while self.info_rows.count():
            item = self.info_rows.takeAt(0)
            widget = item.widget()
            if widget:
                widget.setParent(None)

    def _setup_resource_cards(self, resource_types: dict, defaults: list = None, item: dict = None):
        self._clear_resource_cards()
        row, col = 0, 0
        ordered = sorted(
            resource_types.items(),
            key=lambda kv: Downloader.is_resource_downloaded(item or {}, kv[0], self.save_dir)
        )
        for key, label in ordered:
            downloaded = Downloader.is_resource_downloaded(item or {}, key, self.save_dir)
            card = ResourceCard(key, label)
            card.checkbox.setChecked(not downloaded and key in (defaults or []))
            card.checkbox.stateChanged.connect(self._update_resource_summary)
            self.resource_cards[key] = card
            self.resource_layout.addWidget(card, row, col)
            col += 1
            if col >= 3:
                col = 0
                row += 1
        self._update_resource_summary()

    def _update_resource_summary(self, *args):
        selected = sum(1 for card in self.resource_cards.values()
                       if not card.checkbox.isHidden() and card.checkbox.isChecked())
        downloaded = sum(1 for card in self.resource_cards.values()
                         if card.checkbox.isHidden())
        parts = []
        if downloaded:
            parts.append(f"已下载 {downloaded} 类")
        parts.append(f"已选 {selected} 类")
        self.resource_summary.setText(" · ".join(parts))

    def set_save_dir(self, save_dir: str):
        self.save_dir = save_dir
        self.refresh_status()

    def refresh_status(self):
        """按本地文件夹刷新列表提示与资源卡片状态"""
        self._refresh_result_labels()
        for key, card in self.resource_cards.items():
            item = card.item or self.selected_item
            if not item:
                card.set_downloaded(False, "")
                continue
            path = Downloader.resource_dir(item, key, self.save_dir)
            card.path = path
            card.set_downloaded(Downloader.is_resource_downloaded(item, key, self.save_dir), path)
        self._update_resource_summary()

    def _refresh_result_labels(self):
        for i in range(self.result_list.count()):
            list_item = self.result_list.item(i)
            item = list_item.data(Qt.UserRole)
            if not item:
                continue

            root = Downloader.item_dir(item, self.save_dir)
            try:
                downloaded = os.path.isdir(root) and any(os.scandir(root))
            except OSError:
                downloaded = False

            row = self.result_list.itemWidget(list_item)
            if row:
                row.set_downloaded(downloaded)
            if downloaded:
                keys = Downloader.COLLECTIBLE_RESOURCE_TYPES if item.get("part_id", 0) == 0 else Downloader.SUIT_RESOURCE_TYPES
                done = [label for key, label in keys.items()
                        if Downloader.is_resource_downloaded(item, key, self.save_dir)]
                list_item.setToolTip("已下载本地资源：" + "、".join(done))
            else:
                list_item.setToolTip("")

    def set_results(self, results: list):
        self.search_results = results
        self.result_list.clear()
        self._clear_info_rows()
        self.info_name.setText("选择一个项目查看详情")
        self.info_type.setText("")
        self.selected_item = None
        self._cover_token += 1
        self._cover_url = ""
        self._cover_pixmap = None
        self.cover_label.setPixmap(QPixmap())
        self.cover_label.setText("暂无封面")
        self.add_btn.setEnabled(False)
        self.add_all_btn.setEnabled(len(results) > 0)
        self.resource_group.setEnabled(False)
        self._clear_resource_cards()
        self.resource_summary.setText("请选择资源")
        self.added_item_ids.clear()

        if not results:
            self._show_empty_result_hint()
            self.count_label.setText("")
            return

        self.count_label.setText(f"共 {len(results)} 条结果")
        for item in results:
            name = item.get("name", "未知")
            item_type = "收藏集" if item.get("part_id", 0) == 0 else "装扮"
            list_item = QListWidgetItem()
            list_item.setData(Qt.UserRole, item)
            list_item.setSizeHint(QSize(200, 36))
            self.result_list.addItem(list_item)
            self.result_list.setItemWidget(list_item, ResultItemWidget(name, item_type, False))
        self.refresh_status()

    def _show_empty_result_hint(self):
        hint_item = QListWidgetItem("在上方输入关键词开始搜索")
        hint_item.setForeground(Qt.GlobalColor.gray)
        hint_item.setFlags(hint_item.flags() & ~Qt.ItemIsSelectable & ~Qt.ItemIsEnabled)
        self.result_list.addItem(hint_item)

    def on_select_item(self, item: QListWidgetItem):
        data = item.data(Qt.UserRole)
        if not data:
            return

        self.selected_item = data
        self.add_btn.setEnabled(True)

        name = data.get("name", "未知")
        part_id = data.get("part_id", 0)
        item_type = "收藏集" if part_id == 0 else "装扮"
        properties = data.get("properties", {})
        cover = properties.get("image_cover", "")
        item_id = data.get("item_id", "")

        self.info_name.setText(name)
        self.info_type.setText(f"类型：{item_type}")
        self._clear_info_rows()
        if item_type == "收藏集":
            rows = [
                ("act_id", properties.get("dlc_act_id", "未知")),
                ("lottery_id", properties.get("dlc_lottery_id", "未知"))
            ]
            self._setup_resource_cards(
                Downloader.COLLECTIBLE_RESOURCE_TYPES,
                defaults=["card_img", "video_list"],
                item=data
            )
        else:
            rows = [("item_id", item_id)]
            self._setup_resource_cards(
                Downloader.SUIT_RESOURCE_TYPES,
                defaults=["emoji_package", "space_bg"],
                item=data
            )
        for key, value in rows:
            row_label = QLabel(f"{key}：{value}")
            row_label.setObjectName("detailRow")
            self.info_rows.addWidget(row_label)
        self.cover_label.setToolTip(cover)
        self.resource_group.setEnabled(True)
        for card in self.resource_cards.values():
            card.item = data

        self.refresh_status()
        self._load_cover(cover)

    def _load_cover(self, url: str):
        self._cover_token += 1
        token = self._cover_token
        self._cover_url = url
        self._cover_pixmap = None
        self.cover_label.setPixmap(QPixmap())

        if not url:
            self.cover_label.setText("暂无封面")
            return

        self.cover_label.setText("封面加载中...")
        QThreadPool.globalInstance().start(CoverTask(token, url, self._cover_signals))

    def _on_cover_loaded(self, token: int, data: bytes):
        if token != self._cover_token:
            return
        pixmap = QPixmap()
        if not data or not pixmap.loadFromData(data):
            self.cover_label.setText("封面不可用")
            return

        self._cover_pixmap = pixmap
        self._show_pixmap(pixmap)

    def _on_cover_failed(self, token: int):
        if token == self._cover_token:
            self.cover_label.setText("封面不可用")

    def get_selected_resource_types(self) -> list:
        types = []
        for key, card in self.resource_cards.items():
            if not card.checkbox.isHidden() and card.checkbox.isChecked():
                types.append(key)
        return types

    def _get_unique_id(self, item: dict) -> str:
        part_id = item.get("part_id", 0)
        if part_id == 0:
            properties = item.get("properties", {})
            return f"collect_{properties.get('dlc_act_id', '')}_{properties.get('dlc_lottery_id', '')}"
        return f"suit_{item.get('item_id', '')}"

    def on_add_to_download(self):
        if self.selected_item:
            resource_types = self.get_selected_resource_types()
            if not resource_types:
                QMessageBox.warning(self, "提示", "请至少选择一个未下载的资源类别")
                return
            unique_id = self._get_unique_id(self.selected_item)
            if unique_id:
                self.added_item_ids.add(unique_id)
            self.add_to_download.emit(self.selected_item, resource_types)
            self.add_btn.setEnabled(False)
            self.selected_item = None
            self.resource_group.setEnabled(False)

    def on_add_all_to_download(self):
        if not self.search_results:
            return

        added_count = 0
        for item in self.search_results:
            unique_id = self._get_unique_id(item)
            if unique_id and unique_id in self.added_item_ids:
                continue

            part_id = item.get("part_id", 0)
            resource_types = ["card_img", "video_list"] if part_id == 0 else ["emoji_package", "space_bg"]
            resource_types = [key for key in resource_types
                              if not Downloader.is_resource_downloaded(item, key, self.save_dir)]
            if not resource_types:
                continue

            self.add_to_download.emit(item, resource_types)
            if unique_id:
                self.added_item_ids.add(unique_id)
            added_count += 1

        if added_count == 0:
            QMessageBox.information(self, "提示", "所有任务已添加或资源已下载")
        self.add_all_btn.setEnabled(False)
