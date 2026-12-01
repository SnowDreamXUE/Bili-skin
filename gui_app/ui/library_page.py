import json
import math
import os
import shutil
import weakref

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QListWidget, QListWidgetItem, QLineEdit, QPushButton, QLabel,
    QFrame, QScrollArea, QStackedWidget, QSizePolicy, QMessageBox,
    QMenu, QGraphicsDropShadowEffect
)
from PySide6.QtCore import (
    Qt, QObject, QRunnable, QThreadPool, QSize, QUrl, Signal, QRectF, QPointF,
    Property, QPropertyAnimation, QEasingCurve
)
from PySide6.QtGui import (
    QPixmap, QDesktopServices, QPainter, QLinearGradient, QColor, QIcon,
    QTransform, QPolygonF
)

from gui_app.config.api import HEADERS
from gui_app.core.downloader import Downloader
from gui_app.ui.icons import icon as app_icon
from gui_app.ui.download_page import DownloadPage
from gui_app.ui.result_page import NiceCheckBox, ResourceCard
from gui_app.ui.style_utils import hard_shadow
from gui_app.ui.threads import SearchThread


class CoverSignals(QObject):
    loaded = Signal(str, bytes)
    failed = Signal(str)


class CoverTask(QRunnable):
    """封面下载交给线程池，避免线程对象被提前回收。"""

    def __init__(self, key: str, url: str, signals: CoverSignals):
        super().__init__()
        self.key = key
        self.url = url
        self.signals = signals

    def run(self):
        import requests  # 延迟加载：启动时不导入网络栈

        try:
            resp = requests.get(self.url, headers=HEADERS, timeout=8)
            resp.raise_for_status()
            self.signals.loaded.emit(self.key, resp.content)
        except RuntimeError:
            pass
        except Exception:
            try:
                self.signals.failed.emit(self.key)
            except RuntimeError:
                pass


class GroupHeader(QWidget):
    def __init__(self, text: str, icon_name: str = "grid"):
        super().__init__()
        self.setObjectName("groupHeader")
        self.setAttribute(Qt.WA_StyledBackground, True)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 4)
        layout.setSpacing(6)

        icon_label = QLabel()
        icon_label.setObjectName("groupHeaderIcon")
        icon_label.setPixmap(app_icon(icon_name, "#262626", 14).pixmap(14, 14))
        layout.addWidget(icon_label)

        label = QLabel(text)
        label.setObjectName("groupHeaderLabel")
        layout.addWidget(label)
        layout.addStretch()


class SkinRow(QWidget):
    def __init__(self, name: str, item_type: str, downloaded: bool):
        super().__init__()
        self.setObjectName("skinRow")
        self.setAttribute(Qt.WA_StyledBackground, True)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 5, 10, 5)
        layout.setSpacing(9)

        type_icon = QLabel()
        type_icon.setObjectName("skinTypeIcon")
        kind = "collection" if item_type == "收藏集" else "shirt"
        type_icon.setPixmap(app_icon(kind, "#1a1a1a", 15).pixmap(15, 15))
        type_icon.setFixedSize(24, 24)
        type_icon.setAlignment(Qt.AlignCenter)

        name_label = QLabel(name)
        name_label.setObjectName("skinName")
        name_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

        badge = QLabel("已下载" if downloaded else "")
        badge.setObjectName("skinBadge")
        badge.setProperty("downloaded", downloaded)
        layout.addWidget(type_icon)
        layout.addWidget(name_label, 1)
        layout.addWidget(badge)


class CoverTile(QLabel):
    """按 vanilla-tilt.js 1.8.1 的真实公式实现封面 3D 悬浮。"""

    clicked = Signal(object)
    hovered = Signal(object, bool)
    hoverLeft = Signal()

    MAX_TILT = 15.0
    PERSPECTIVE = 1000.0
    HOVER_SCALE = 1.05
    MAX_GLARE = 0.4
    SPEED = 400

    def __init__(self, item: dict, downloaded: bool = False):
        super().__init__()
        self.item = item
        self.downloaded = downloaded
        self.setObjectName("coverTile")
        self.setAlignment(Qt.AlignCenter)
        self.setScaledContents(False)
        self.setCursor(Qt.PointingHandCursor)
        self.setMouseTracking(True)
        self.setMinimumSize(120, 80)

        self._base_pixmap = QPixmap()
        self._zoom = 1.0
        self._tilt_x = 0.0  # vanilla-tilt 的 tiltX，对应 rotateY
        self._tilt_y = 0.0  # vanilla-tilt 的 tiltY，对应 rotateX
        self._glare_opacity = 0.0
        self._glare_angle = 180.0
        self._hovering = False

        self._zoom_anim = self._smooth_animation(b"zoom")
        self._tilt_x_anim = self._smooth_animation(b"tiltX")
        self._tilt_y_anim = self._smooth_animation(b"tiltY")
        self._glare_anim = self._smooth_animation(b"glareOpacity")

        # HTML 里的 box-shadow: 0 15px 35px rgba(0,0,0,.5)，是静态的
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(35)
        shadow.setOffset(0, 15)
        shadow.setColor(QColor(0, 0, 0, 128))
        self.setGraphicsEffect(shadow)

    def _smooth_animation(self, prop: bytes) -> QPropertyAnimation:
        animation = QPropertyAnimation(self, prop, self)
        animation.setDuration(self.SPEED)
        animation.setEasingCurve(QEasingCurve.OutExpo)
        return animation

    def _animate_to(self, animation: QPropertyAnimation, end, animate: bool = True):
        animation.stop()
        if animate:
            animation.setStartValue(self._value_for(animation))
            animation.setEndValue(end)
            animation.start()
        else:
            self.setProperty(bytes(animation.propertyName()).decode(), end)

    def _value_for(self, animation: QPropertyAnimation):
        if animation == self._zoom_anim:
            return self._zoom
        if animation == self._tilt_x_anim:
            return self._tilt_x
        if animation == self._tilt_y_anim:
            return self._tilt_y
        return self._glare_opacity

    # ---- Qt 动画属性 ----
    def get_zoom(self):
        return self._zoom

    def set_zoom(self, value):
        self._zoom = float(value)
        self.update()

    zoom = Property(float, get_zoom, set_zoom)

    def get_tilt_x(self):
        return self._tilt_x

    def set_tilt_x(self, value):
        self._tilt_x = float(value)
        self.update()

    tiltX = Property(float, get_tilt_x, set_tilt_x)

    def get_tilt_y(self):
        return self._tilt_y

    def set_tilt_y(self, value):
        self._tilt_y = float(value)
        self.update()

    tiltY = Property(float, get_tilt_y, set_tilt_y)

    def get_glare_opacity(self):
        return self._glare_opacity

    def set_glare_opacity(self, value):
        self._glare_opacity = max(0.0, min(1.0, float(value)))
        self.update()

    glareOpacity = Property(float, get_glare_opacity, set_glare_opacity)

    def set_cover(self, pixmap: QPixmap):
        scaled = pixmap.scaled(190, 230, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self._base_pixmap = scaled
        self.setFixedSize(scaled.width() + 32, scaled.height() + 32)
        self.setText("")
        self.update()

    def clear_cover(self):
        self._base_pixmap = QPixmap()
        self.setText("")
        self.update()

    def _cover_rect(self) -> QRectF:
        w = max(1, round(self._base_pixmap.width() * self._zoom))
        h = max(1, round(self._base_pixmap.height() * self._zoom))
        return QRectF((self.width() - w) / 2.0, (self.height() - h) / 2.0, w, h)

    def _project_point(self, u: float, v: float, rect: QRectF) -> QPointF:
        """把卡片局部坐标 (u,v) 按 vanilla-tilt 的 rotateX/rotateY/perspective 投影。"""
        px = (u - 0.5) * rect.width()
        py = (v - 0.5) * rect.height()

        ry = math.radians(self._tilt_x)
        rx = math.radians(self._tilt_y)

        x1 = px * math.cos(ry)
        z1 = -px * math.sin(ry)
        y2 = py * math.cos(rx) - z1 * math.sin(rx)
        z2 = py * math.sin(rx) + z1 * math.cos(rx)

        factor = self.PERSPECTIVE / max(1.0, self.PERSPECTIVE - z2)
        center = rect.center()
        return QPointF(center.x() + x1 * factor, center.y() + y2 * factor)

    def paintEvent(self, event):
        if self._base_pixmap.isNull():
            super().paintEvent(event)
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.setRenderHint(QPainter.Antialiasing)

        rect = self._cover_rect()
        source = QPolygonF([
            QPointF(0, 0),
            QPointF(self._base_pixmap.width(), 0),
            QPointF(self._base_pixmap.width(), self._base_pixmap.height()),
            QPointF(0, self._base_pixmap.height()),
        ])
        target = QPolygonF([
            self._project_point(0, 0, rect),
            self._project_point(1, 0, rect),
            self._project_point(1, 1, rect),
            self._project_point(0, 1, rect),
        ])

        transform = QTransform.quadToQuad(source, target)
        painter.save()
        painter.setTransform(transform)
        painter.drawPixmap(0, 0, self._base_pixmap)
        painter.restore()

        if self._glare_opacity > 0.001:
            # vanilla-tilt 的 glare：2 倍边长、中心定位、线性渐变，
            # 再按鼠标相对中心的角度旋转；透明度 = y * max-glare。
            half = max(rect.width(), rect.height())
            center = rect.center()
            gradient = QLinearGradient(
                QPointF(center.x(), center.y() + half),
                QPointF(center.x(), center.y() - half),
            )
            gradient.setColorAt(0.0, QColor(255, 255, 255, 0))
            gradient.setColorAt(1.0, QColor(255, 255, 255, 255))

            rotation = QTransform()
            rotation.translate(center.x(), center.y())
            rotation.rotate(self._glare_angle)
            rotation.translate(-center.x(), -center.y())

            painter.save()
            painter.setClipRect(rect)
            painter.setTransform(rotation)
            painter.setOpacity(self._glare_opacity)
            painter.fillRect(
                QRectF(center.x() - half, center.y() - half, half * 2, half * 2),
                gradient,
            )
            painter.restore()

        painter.end()

    def _update_from_position(self, pos: QPointF, animate: bool = False):
        rect = self._cover_rect()
        px = max(0.0, min(1.0, (pos.x() - rect.left()) / max(1.0, rect.width())))
        py = max(0.0, min(1.0, (pos.y() - rect.top()) / max(1.0, rect.height())))

        # vanilla-tilt getValues() 原始公式
        tilt_x = self.MAX_TILT - px * self.MAX_TILT * 2
        tilt_y = py * self.MAX_TILT * 2 - self.MAX_TILT
        self._glare_angle = math.degrees(math.atan2(
            pos.x() - rect.center().x(),
            -(pos.y() - rect.center().y()),
        ))

        self._animate_to(self._tilt_x_anim, tilt_x, animate)
        self._animate_to(self._tilt_y_anim, tilt_y, animate)
        self._animate_to(self._glare_anim, py * self.MAX_GLARE, animate)

    def _start_hover_effect(self, pos: QPointF):
        self._hovering = True
        self._animate_to(self._zoom_anim, self.HOVER_SCALE)
        self._update_from_position(pos, animate=True)

    def _stop_hover_effect(self):
        self._hovering = False
        self._animate_to(self._zoom_anim, 1.0)
        self._animate_to(self._tilt_x_anim, 0.0)
        self._animate_to(self._tilt_y_anim, 0.0)
        self._animate_to(self._glare_anim, 0.0)
        self._glare_angle = 180.0

    def enterEvent(self, event):
        self._start_hover_effect(event.position())
        self.hovered.emit(self.item, self.downloaded)
        super().enterEvent(event)

    def mouseMoveEvent(self, event):
        if self._hovering:
            self._update_from_position(event.position(), animate=False)
        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        self._stop_hover_effect()
        self.hoverLeft.emit()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        super().mousePressEvent(event)
        self.clicked.emit(self.item)


class LibraryPage(QWidget):
    """Steam 风格的统一页面：左侧皮肤列表，右侧封面墙 / 详情 / 下载队列。"""

    def __init__(self):
        super().__init__()
        self.setObjectName("libraryPage")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.save_dir = ""
        self.search_results = []
        self.current_items = []
        self.current_item = None
        self.only_downloaded = False
        self.search_thread = None
        self._grid_column_count = 0
        self._resource_cards = []
        self._resource_column_count = 0
        self._banner_pixmap = None

        self.cover_cache = {}
        self._cover_targets = {}
        self._cover_pending = set()
        self._cover_signals = CoverSignals(self)
        self._cover_signals.loaded.connect(self._on_cover_loaded)
        self._cover_signals.failed.connect(self._on_cover_failed)

        self.download_page = DownloadPage()
        self.save_dir = self.download_page.save_dir
        self.download_page.save_dir_changed.connect(self.set_save_dir)
        self.download_page.download_finished.connect(self._on_download_finished)

        self._init_ui()
        self.download_page.queue_changed.connect(self._update_queue_count)
        self._rebuild_all()

    def _init_ui(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # 左侧：搜索 + 皮肤文字列表
        left = QWidget()
        left.setObjectName("leftPanel")
        left.setAttribute(Qt.WA_StyledBackground, True)
        left.setFixedWidth(288)
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(16, 16, 16, 16)
        left_layout.setSpacing(12)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(8)
        brand_icon = QLabel()
        brand_icon.setObjectName("brandIcon")
        brand_icon.setPixmap(app_icon("brand", "#1a1a1a", 24).pixmap(24, 24))
        brand_title = QLabel("素材库")
        brand_title.setObjectName("brandTitle")
        brand_sub = QLabel("Bili-skin")
        brand_sub.setObjectName("brandSub")
        brand_row.addWidget(brand_icon)
        brand_row.addWidget(brand_title)
        brand_row.addWidget(brand_sub)
        brand_row.addStretch()
        left_layout.addLayout(brand_row)
        left_layout.addSpacing(2)

        search_row = QHBoxLayout()
        search_row.setSpacing(6)
        self.search_input = QLineEdit()
        self.search_input.setObjectName("searchInput")
        self.search_input.setPlaceholderText("搜索装扮 / 收藏集")
        search_icon = QIcon(app_icon("search", "#262626", 18).pixmap(18, 18))
        self.search_input.addAction(search_icon, QLineEdit.LeadingPosition)
        self.search_input.returnPressed.connect(self.on_search)
        hard_shadow(self.search_input, 4)
        search_row.addWidget(self.search_input, 1)

        self.filter_btn = QPushButton()
        self.filter_btn.setObjectName("filterButton")
        self.filter_btn.setIcon(app_icon("filter", "#1a1a1a", 18))
        self.filter_btn.setIconSize(QSize(18, 18))
        self.filter_btn.setFixedSize(38, 38)
        self.filter_btn.setCheckable(True)
        self.filter_btn.setToolTip("只看已下载")
        self.filter_btn.clicked.connect(self._on_filter_toggled)
        hard_shadow(self.filter_btn, 4)
        search_row.addWidget(self.filter_btn)
        left_layout.addLayout(search_row)

        self.skin_list = QListWidget()
        self.skin_list.setObjectName("skinList")
        self.skin_list.setSpacing(4)
        self.skin_list.itemClicked.connect(self._on_skin_clicked)
        self.skin_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.skin_list.customContextMenuRequested.connect(self._on_skin_context_menu)
        left_layout.addWidget(self.skin_list, 1)

        self.add_all_btn = QPushButton("添加所有到下载 (0)")
        self.add_all_btn.setObjectName("addAllButton")
        self.add_all_btn.setIcon(app_icon("plus", "#1a1a1a", 18))
        self.add_all_btn.setIconSize(QSize(18, 18))
        self.add_all_btn.setToolTip("把所有还没下载的项目加入下载队列")
        self.add_all_btn.clicked.connect(self._add_all_to_download)
        hard_shadow(self.add_all_btn, 4)
        left_layout.addWidget(self.add_all_btn)

        self.queue_btn = QPushButton("下载队列 (0)")
        self.queue_btn.setObjectName("queueButton")
        self.queue_btn.setIcon(app_icon("download", "#1a1a1a", 18))
        self.queue_btn.setIconSize(QSize(18, 18))
        self.queue_btn.setCheckable(True)
        self.queue_btn.clicked.connect(self._show_downloads)
        hard_shadow(self.queue_btn, 4)
        left_layout.addWidget(self.queue_btn)
        hard_shadow(left, 4)
        root.addWidget(left)

        # 右侧：封面墙 / 详情 / 下载队列
        self.stack = QStackedWidget()
        self.stack.setObjectName("contentStack")

        grid_view = QWidget()
        grid_view.setObjectName("contentView")
        grid_layout = QVBoxLayout(grid_view)
        grid_layout.setContentsMargins(0, 0, 0, 0)
        grid_scroll = QScrollArea()
        grid_scroll.setObjectName("contentScroll")
        grid_scroll.setWidgetResizable(True)
        grid_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        grid_scroll.viewport().setObjectName("contentViewport")
        self.grid_host = QWidget()
        self.grid_host.setObjectName("contentHost")
        self.grid_layout = QGridLayout(self.grid_host)
        self.grid_layout.setContentsMargins(18, 18, 18, 18)
        self.grid_layout.setSpacing(14)
        self.grid_layout.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        grid_scroll.setWidget(self.grid_host)
        grid_layout.addWidget(grid_scroll, 1)

        hover_info_bar = QFrame()
        hover_info_bar.setObjectName("hoverInfoBar")
        hover_info_bar.setAttribute(Qt.WA_StyledBackground, True)
        hover_info_bar.setFixedHeight(46)
        hover_info_layout = QHBoxLayout(hover_info_bar)
        hover_info_layout.setContentsMargins(12, 6, 12, 6)
        hover_info_layout.setSpacing(8)

        self.hover_info_icon = QLabel()
        self.hover_info_icon.setObjectName("hoverInfoIcon")
        self.hover_info_icon.setPixmap(app_icon("info", "#1a1a1a", 16).pixmap(16, 16))
        self.hover_info_text = QLabel("悬停封面查看详情")
        self.hover_info_text.setObjectName("hoverInfoText")
        hover_info_layout.addWidget(self.hover_info_icon)
        hover_info_layout.addWidget(self.hover_info_text, 1)
        grid_layout.addWidget(hover_info_bar)
        self.stack.addWidget(grid_view)

        detail_view = QWidget()
        detail_view.setObjectName("contentView")
        detail_scroll = QScrollArea()
        detail_scroll.setObjectName("contentScroll")
        detail_scroll.setWidgetResizable(True)
        detail_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        detail_scroll.viewport().setObjectName("contentViewport")
        detail_host = QWidget()
        detail_host.setObjectName("contentHost")
        detail_host.setAttribute(Qt.WA_StyledBackground, True)
        self.detail_host = detail_host
        detail = QVBoxLayout(detail_host)
        detail.setContentsMargins(18, 12, 18, 20)
        detail.setSpacing(12)

        nav_row = QHBoxLayout()
        self.back_btn = QPushButton("返回封面墙")
        self.back_btn.setObjectName("ghostButton")
        self.back_btn.setIcon(app_icon("back", "#1a1a1a", 18))
        self.back_btn.setIconSize(QSize(18, 18))
        self.back_btn.clicked.connect(self._show_grid)
        nav_row.addWidget(self.back_btn)
        nav_row.addStretch()
        detail.addLayout(nav_row)

        self.detail_banner = QLabel("")
        self.detail_banner.setObjectName("detailBanner")
        self.detail_banner.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.detail_banner.setFixedHeight(220)
        self.detail_banner.setScaledContents(False)
        self.detail_banner.setAlignment(Qt.AlignCenter)
        detail.addWidget(self.detail_banner)

        self.detail_name = QLabel("选择一个皮肤查看详情")
        self.detail_name.setObjectName("detailName")
        detail.addWidget(self.detail_name)
        self.detail_type = QLabel("")
        self.detail_type.setObjectName("detailType")
        self.detail_type.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        detail.addWidget(self.detail_type)
        self.detail_ids = QLabel("")
        self.detail_ids.setObjectName("detailRow")
        detail.addWidget(self.detail_ids)

        resource_panel = QFrame()
        resource_panel.setObjectName("resourcePanel")
        panel_layout = QVBoxLayout(resource_panel)
        panel_layout.setContentsMargins(0, 0, 0, 0)
        panel_layout.setSpacing(0)

        header = QWidget()
        header.setObjectName("resourceHeader")
        header.setAttribute(Qt.WA_StyledBackground, True)
        header_row = QHBoxLayout(header)
        header_row.setContentsMargins(14, 10, 14, 10)
        title = QLabel("下载资源")
        title.setObjectName("panelTitle")
        header_row.addWidget(title)
        self.resource_hint = QLabel("勾选要下载的资源")
        self.resource_hint.setObjectName("panelHint")
        header_row.addWidget(self.resource_hint)
        header_row.addStretch()

        self.select_all_check = NiceCheckBox("全选", object_name="selectAllCheck")
        self.select_all_check.setTristate(True)
        self.select_all_check.setToolTip("全选或取消全选未下载资源")
        self.select_all_check.stateChanged.connect(self._on_select_all_toggled)
        header_row.addWidget(self.select_all_check)
        panel_layout.addWidget(header)

        grid_host = QWidget()
        self.detail_resource_layout = QGridLayout(grid_host)
        self.detail_resource_layout.setContentsMargins(14, 12, 14, 12)
        self.detail_resource_layout.setSpacing(10)
        self.detail_resource_layout.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        panel_layout.addWidget(grid_host, 1)
        hard_shadow(resource_panel, 4)
        detail.addWidget(resource_panel, 1)

        detail_scroll.setWidget(detail_host)

        action_widget = QWidget()
        action_widget.setObjectName("actionRow")
        action_widget.setAttribute(Qt.WA_StyledBackground, True)
        action_row = QHBoxLayout(action_widget)
        action_row.setContentsMargins(14, 10, 14, 10)
        action_row.setSpacing(10)

        self.resource_summary = QLabel("请选择资源")
        self.resource_summary.setObjectName("panelHint")
        action_row.addWidget(self.resource_summary)
        action_row.addStretch()

        self.open_folder_btn = QPushButton("打开本地文件夹")
        self.open_folder_btn.setObjectName("ghostButton")
        self.open_folder_btn.setIcon(app_icon("folder", "#1a1a1a", 18))
        self.open_folder_btn.setIconSize(QSize(18, 18))
        self.open_folder_btn.clicked.connect(self._open_item_folder)
        self.open_folder_btn.hide()
        action_row.addWidget(self.open_folder_btn)

        self.add_btn = QPushButton("添加到下载列表")
        self.add_btn.setObjectName("primaryButton")
        self.add_btn.setIcon(app_icon("download", "#1a1a1a", 18))
        self.add_btn.setIconSize(QSize(18, 18))
        self.add_btn.clicked.connect(self._add_to_download)
        action_row.addWidget(self.add_btn)

        detail_view_layout = QVBoxLayout(detail_view)
        detail_view_layout.setContentsMargins(0, 0, 0, 0)
        detail_view_layout.setSpacing(0)
        detail_view_layout.addWidget(detail_scroll, 1)
        hard_shadow(action_widget, 4)
        detail_view_layout.addWidget(action_widget)
        self.stack.addWidget(detail_view)
        self.stack.addWidget(self.download_page)

        root.addWidget(self.stack, 1)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        columns = self._grid_columns()
        if columns != self._grid_column_count:
            self._grid_column_count = columns
            if self.stack.currentIndex() == 0:
                self._rebuild_grid()

        resource_columns = self._resource_columns()
        if resource_columns != self._resource_column_count:
            self._resource_column_count = resource_columns
            if self.stack.currentIndex() == 1:
                self._relayout_resource_cards()

        if self.stack.currentIndex() == 1 and self._banner_pixmap is not None:
            self._apply_cover(self.detail_banner, self._banner_pixmap)

    def _grid_columns(self):
        right_width = max(360, self.width() - 288)
        return max(2, min(6, (right_width - 36 + 14) // 200))

    def _resource_columns(self):
        width = self.detail_host.width() if self.detail_host is not None else max(360, self.width() - 288)
        available = max(260, width - 36)
        return max(1, min(3, (available + 12) // 292))

    def _relayout_resource_cards(self):
        while self.detail_resource_layout.count():
            self.detail_resource_layout.takeAt(0)
        columns = self._resource_column_count or self._resource_columns()
        for index, card in enumerate(self._resource_cards):
            self.detail_resource_layout.addWidget(card, index // columns, index % columns)

    @staticmethod
    def _find_local_cover(directory: str) -> str:
        if not directory or not os.path.isdir(directory):
            return ""
        image_exts = (".png", ".jpg", ".jpeg", ".webp", ".bmp")
        candidates = []
        try:
            for root, _, files in os.walk(directory):
                for name in files:
                    ext = os.path.splitext(name)[1].lower()
                    if ext not in image_exts:
                        continue
                    lower = name.lower()
                    if lower.startswith("cover."):
                        score = 0
                    elif "cover" in lower:
                        score = 1
                    elif "preview" in lower:
                        score = 2
                    else:
                        score = 3
                    candidates.append((score, os.path.join(root, name)))
        except OSError:
            return ""

        # 优先 cover.* / *cover* / preview，且跳过损坏的图片文件
        for _, path in sorted(candidates, key=lambda pair: (pair[0], pair[1])):
            if not QPixmap(path).isNull():
                return path
        return ""

    def cover_source(self, item: dict) -> str:
        local_dir = item.get("_local_dir", "")
        if not local_dir and self.save_dir:
            local_dir = Downloader.item_dir(item, self.save_dir)
        local_cover = self._find_local_cover(local_dir)
        if local_cover:
            return local_cover
        properties = item.get("properties", {})
        return properties.get("image_cover") or properties.get("image_cover_long", "")

    def _drop_cover_cache_for(self, directory: str):
        prefix = os.path.abspath(directory) + os.sep
        for key in list(self.cover_cache):
            if os.path.abspath(key).startswith(prefix):
                self.cover_cache.pop(key, None)
        for key in list(self._cover_targets):
            if os.path.abspath(key).startswith(prefix):
                self._cover_targets.pop(key, None)

    def _forget_label(self, label: QLabel):
        for key, refs in list(self._cover_targets.items()):
            remaining = [ref for ref in refs if ref() is not label]
            if remaining:
                self._cover_targets[key] = remaining
            else:
                self._cover_targets.pop(key, None)

    def _show_cover_info(self, item: dict, downloaded: bool):
        name = item.get("name", "未知")
        item_type = "收藏集" if item.get("part_id", 0) == 0 else "装扮"
        status = "已下载" if downloaded else "未下载"
        properties = item.get("properties", {})
        if item.get("part_id", 0) == 0:
            ids = (f"act_id {properties.get('dlc_act_id', '未知')} · "
                   f"lottery_id {properties.get('dlc_lottery_id', '未知')}")
        else:
            ids = f"item_id {item.get('item_id', '未知')}"
        self.hover_info_text.setText(f"{name} · {item_type} · {status} · {ids} · 点击查看详情")
        self.hover_info_text.setProperty("hasInfo", True)
        self.hover_info_text.style().unpolish(self.hover_info_text)
        self.hover_info_text.style().polish(self.hover_info_text)

    def _clear_cover_info(self):
        self.hover_info_text.setText("悬停封面查看详情")
        self.hover_info_text.setProperty("hasInfo", False)
        self.hover_info_text.style().unpolish(self.hover_info_text)
        self.hover_info_text.style().polish(self.hover_info_text)

    def _show_grid(self):
        self._clear_cover_info()
        self.queue_btn.setChecked(False)
        self.stack.setCurrentIndex(0)

    # ---------- 本地已下载皮肤 ----------

    @staticmethod
    def _item_key(item: dict):
        return (item.get("name", ""), item.get("part_id", 0))

    def _queued_item_keys(self):
        return {self._item_key(task["item"]) for task in self.download_page.download_queue}

    def _pending_add_all(self):
        """返回点击“添加所有到下载”真正会新增的任务列表。"""
        queued = self._queued_item_keys()
        pending = []
        for item in self.current_items:
            if self._item_key(item) in queued:
                continue
            resource_types = (Downloader.COLLECTIBLE_RESOURCE_TYPES
                              if item.get("part_id", 0) == 0
                              else Downloader.SUIT_RESOURCE_TYPES)
            types = [key for key in resource_types
                     if not Downloader.is_resource_downloaded(item, key, self.save_dir)]
            if types:
                pending.append((item, types))
        return pending

    def is_downloaded(self, item: dict) -> bool:
        if not self.save_dir:
            return False
        root = Downloader.item_dir(item, self.save_dir)
        try:
            return os.path.isdir(root) and any(os.scandir(root))
        except OSError:
            return False

    def scan_downloaded(self):
        items = []
        for category, part_id in (("装扮", 6), ("收藏集", 0)):
            root = os.path.join(self.save_dir, category)
            if not os.path.isdir(root):
                continue
            for name in sorted(os.listdir(root)):
                directory = os.path.join(root, name)
                if not os.path.isdir(directory):
                    continue
                try:
                    if not os.listdir(directory):
                        continue
                except OSError:
                    continue

                item = None
                meta_path = os.path.join(directory, "info.json")
                if os.path.isfile(meta_path):
                    try:
                        with open(meta_path, encoding="utf-8") as f:
                            item = json.load(f).get("item")
                    except Exception:
                        item = None
                if not isinstance(item, dict):
                    item = {"name": name, "part_id": part_id, "properties": {}}
                item = dict(item)
                item["_local_dir"] = directory
                items.append(item)
        return items

    def write_metadata(self, item: dict, resource_types: list):
        try:
            directory = Downloader.item_dir(item, self.save_dir)
            os.makedirs(directory, exist_ok=True)
            with open(os.path.join(directory, "info.json"), "w", encoding="utf-8") as f:
                json.dump({"item": item, "resource_types": resource_types}, f,
                          ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _on_download_finished(self, item: dict, resource_types: list):
        self.write_metadata(item, resource_types)
        self._rebuild_all()
        self._update_queue_count()

    def set_save_dir(self, save_dir: str):
        self.save_dir = save_dir
        self._rebuild_all()

    def _update_queue_count(self):
        self.queue_btn.setText(f"下载队列 ({len(self.download_page.download_queue)})")
        self._update_add_all_count()

    def _update_add_all_count(self):
        count = len(self._pending_add_all())
        self.add_all_btn.setText(f"添加所有到下载 ({count})")
        self.add_all_btn.setToolTip(f"把 {count} 个项目加入下载队列")
        self.add_all_btn.setEnabled(count > 0)

    # ---------- 列表 / 封面墙 ----------

    def _merge_items(self):
        seen = set()
        merged = []
        for item in self.scan_downloaded() + self.search_results:
            key = self._item_key(item)
            if key in seen:
                continue
            seen.add(key)
            merged.append(item)
        merged.sort(key=lambda item: not self.is_downloaded(item))
        self.current_items = merged

    def _rebuild_all(self):
        self._merge_items()
        self._rebuild_list()
        self._rebuild_grid()
        self._update_add_all_count()
        if self.current_item is not None:
            self._build_detail(self.current_item)

    def _rebuild_list(self):
        self.skin_list.clear()
        downloaded = [i for i in self.current_items if self.is_downloaded(i)]
        others = [i for i in self.current_items if not self.is_downloaded(i)]

        def add_header(text, icon_name):
            item = QListWidgetItem()
            item.setFlags(item.flags() & ~Qt.ItemIsSelectable & ~Qt.ItemIsEnabled)
            item.setSizeHint(QSize(200, 30))
            item.setData(Qt.UserRole, None)
            self.skin_list.addItem(item)
            self.skin_list.setItemWidget(item, GroupHeader(text, icon_name))

        def add_row(item):
            list_item = QListWidgetItem()
            list_item.setData(Qt.UserRole, item)
            list_item.setSizeHint(QSize(240, 36))
            item_type = "收藏集" if item.get("part_id", 0) == 0 else "装扮"
            self.skin_list.addItem(list_item)
            self.skin_list.setItemWidget(
                list_item, SkinRow(item.get("name", "未知"), item_type, self.is_downloaded(item))
            )

        add_header(f"已下载 ({len(downloaded)})", "download")
        for item in downloaded:
            add_row(item)

        if not self.only_downloaded:
            add_header(f"搜索结果 ({len(others)})", "search")
            for item in others:
                add_row(item)

        if not downloaded and (self.only_downloaded or not others):
            hint = QListWidgetItem("在上方输入关键词搜索皮肤")
            hint.setFlags(hint.flags() & ~Qt.ItemIsSelectable & ~Qt.ItemIsEnabled)
            hint.setForeground(Qt.GlobalColor.gray)
            self.skin_list.addItem(hint)

    def _rebuild_grid(self):
        self._clear_cover_info()
        self._grid_column_count = self._grid_columns()
        while self.grid_layout.count():
            layout_item = self.grid_layout.takeAt(0)
            widget = layout_item.widget()
            if isinstance(widget, CoverTile):
                self._forget_label(widget)
            if widget:
                widget.setParent(None)
                widget.deleteLater()

        visible = [i for i in self.current_items
                   if not self.only_downloaded or self.is_downloaded(i)]
        columns = self._grid_column_count
        if not visible:
            hint = QLabel("暂无皮肤，先搜索或下载一个吧")
            hint.setObjectName("panelHint")
            hint.setAlignment(Qt.AlignCenter)
            self.grid_layout.addWidget(hint, 0, 0, 1, columns)
            return

        for index, item in enumerate(visible):
            downloaded = self.is_downloaded(item)
            tile = CoverTile(item, downloaded)
            tile.clicked.connect(self._on_tile_clicked)
            tile.hovered.connect(self._show_cover_info)
            tile.hoverLeft.connect(self._clear_cover_info)
            self.grid_layout.addWidget(tile, index // columns, index % columns)
            self.request_cover(self.cover_source(item), tile, "tile")

    def _on_filter_toggled(self, checked: bool):
        self.only_downloaded = checked
        color = "#ffffff" if checked else "#1a1a1a"
        self.filter_btn.setIcon(app_icon("filter", color, 18))
        self.queue_btn.setChecked(False)
        self._rebuild_list()
        self._rebuild_grid()

    # ---------- 详情 ----------

    def _on_skin_clicked(self, list_item: QListWidgetItem):
        item = list_item.data(Qt.UserRole)
        if isinstance(item, dict):
            self._show_detail(item)

    def _on_skin_context_menu(self, pos):
        list_item = self.skin_list.itemAt(pos)
        if list_item is None:
            return
        item = list_item.data(Qt.UserRole)
        if not isinstance(item, dict) or not self.is_downloaded(item):
            return

        menu = QMenu(self)
        action = menu.addAction("删除已下载内容")
        action.triggered.connect(lambda: self._delete_downloaded_item(item))
        menu.exec(self.skin_list.viewport().mapToGlobal(pos))

    def _delete_downloaded_item(self, item: dict):
        local_dir = item.get("_local_dir", "")
        directory = local_dir if os.path.isdir(local_dir) else Downloader.item_dir(item, self.save_dir)
        if not os.path.isdir(directory):
            QMessageBox.information(self, "提示", "没有找到本地下载目录")
            return

        name = item.get("name", "未知")
        answer = QMessageBox.question(
            self,
            "删除已下载内容",
            f"确定删除“{name}”的本地下载文件吗？\n\n{directory}",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return

        try:
            shutil.rmtree(directory)
        except OSError as exc:
            QMessageBox.warning(self, "删除失败", str(exc))
            return

        self._drop_cover_cache_for(directory)
        item_key = self._item_key(item)
        if self.current_item is not None and self._item_key(self.current_item) == item_key:
            self.current_item = None
            self.stack.setCurrentIndex(0)
        self._rebuild_all()
        self._update_queue_count()

    def _on_tile_clicked(self, item: dict):
        self._show_detail(item)

    def _show_detail(self, item: dict):
        self._clear_cover_info()
        self.current_item = item
        self.queue_btn.setChecked(False)
        self.stack.setCurrentIndex(1)
        self._build_detail(item)

    def _clear_resource_cards(self):
        while self.detail_resource_layout.count():
            layout_item = self.detail_resource_layout.takeAt(0)
            widget = layout_item.widget()
            if widget:
                widget.setParent(None)
                widget.deleteLater()
        self._resource_cards = []

    def _build_detail(self, item: dict):
        if not isinstance(item, dict):
            return

        item_type = "收藏集" if item.get("part_id", 0) == 0 else "装扮"
        downloaded = self.is_downloaded(item)
        self.detail_name.setText(item.get("name", "未知"))
        self.detail_type.setText(f"{item_type} · " + ("已下载" if downloaded else "未下载"))
        properties = item.get("properties", {})
        if item.get("part_id", 0) == 0:
            ids = f"act_id：{properties.get('dlc_act_id', '未知')}    lottery_id：{properties.get('dlc_lottery_id', '未知')}"
        else:
            ids = f"item_id：{item.get('item_id', '未知')}"
        self.detail_ids.setText(ids)
        self.open_folder_btn.setVisible(downloaded)

        self._clear_resource_cards()
        resource_types = (Downloader.COLLECTIBLE_RESOURCE_TYPES if item.get("part_id", 0) == 0
                          else Downloader.SUIT_RESOURCE_TYPES)
        defaults = (list(Downloader.COLLECTIBLE_RESOURCE_TYPES)
                    if item.get("part_id", 0) == 0
                    else ["emoji_package", "space_bg"])
        ordered = sorted(resource_types.items(),
                         key=lambda kv: Downloader.is_resource_downloaded(item, kv[0], self.save_dir))
        for key, label in ordered:
            card = ResourceCard(key, label)
            card.item = item
            card.save_dir = self.save_dir
            is_done = Downloader.is_resource_downloaded(item, key, self.save_dir)
            card.checkbox.setChecked(not is_done and key in defaults)
            card.checkbox.stateChanged.connect(self._update_resource_summary)
            card.set_downloaded(is_done, Downloader.resource_dir(item, key, self.save_dir))
            self._resource_cards.append(card)

        self._resource_column_count = self._resource_columns()
        self._relayout_resource_cards()
        self._update_resource_summary()
        self._forget_label(self.detail_banner)
        self._banner_pixmap = None
        self.request_cover(self.cover_source(item), self.detail_banner, "banner")

    def _selectable_resource_cards(self):
        return [c for c in self._resource_cards if not c.checkbox.isHidden()]

    def _sync_select_all_state(self):
        cards = self._selectable_resource_cards()
        previous = self.select_all_check.blockSignals(True)
        try:
            if not cards:
                self.select_all_check.setEnabled(False)
                self.select_all_check.setCheckState(Qt.Unchecked)
                return
            self.select_all_check.setEnabled(True)
            checked = sum(1 for c in cards if c.checkbox.isChecked())
            if checked == len(cards):
                self.select_all_check.setCheckState(Qt.Checked)
            elif checked:
                self.select_all_check.setCheckState(Qt.PartiallyChecked)
            else:
                self.select_all_check.setCheckState(Qt.Unchecked)
        finally:
            self.select_all_check.blockSignals(previous)

    def _on_select_all_toggled(self, state):
        # stateChanged 传的是 int：0=未选，1=半选，2=全选
        check_all = bool(state)
        for card in self._selectable_resource_cards():
            card.checkbox.blockSignals(True)
            card.checkbox.setChecked(check_all)
            card.checkbox.blockSignals(False)
        self._update_resource_summary()

    def _update_resource_summary(self, *args):
        cards = self._resource_cards
        selected = sum(1 for c in cards if not c.checkbox.isHidden() and c.checkbox.isChecked())
        done = sum(1 for c in cards if c.checkbox.isHidden())
        parts = []
        if done:
            parts.append(f"已下载 {done} 类")
        parts.append(f"已选 {selected} 类")
        self.resource_summary.setText(" · ".join(parts))
        self._sync_select_all_state()

    def _selected_resource_types(self):
        return [c.resource_key for c in self._resource_cards
                if not c.checkbox.isHidden() and c.checkbox.isChecked()]

    def _open_item_folder(self):
        if self.current_item and self.is_downloaded(self.current_item):
            QDesktopServices.openUrl(QUrl.fromLocalFile(
                Downloader.item_dir(self.current_item, self.save_dir)))

    def _add_to_download(self):
        if not self.current_item:
            return

        all_types = (Downloader.COLLECTIBLE_RESOURCE_TYPES if self.current_item.get("part_id", 0) == 0
                     else Downloader.SUIT_RESOURCE_TYPES)
        pending_types = [key for key in all_types
                         if not Downloader.is_resource_downloaded(self.current_item, key, self.save_dir)]

        queued_types = set()
        for task in self.download_page.download_queue:
            if self._item_key(task.get("item", {})) == self._item_key(self.current_item):
                queued_types.update(task.get("resource_types", []))

        types = [key for key in self._selected_resource_types()
                 if key in pending_types and key not in queued_types]
        if not types:
            if queued_types:
                QMessageBox.information(self, "提示", "该资源已在下载队列中，不会重复添加")
            elif pending_types:
                QMessageBox.information(self, "提示", "没有勾选未下载的资源，不会重复添加")
            else:
                QMessageBox.information(self, "提示", "该资源已下载，无需重复添加")
            return

        self.download_page.add_task(self.current_item, types)
        self._update_queue_count()

    def _add_all_to_download(self):
        pending = self._pending_add_all()
        for item, types in pending:
            self.download_page.add_task(item, types)
        if not pending:
            QMessageBox.information(self, "提示", "没有需要下载的资源")

    def _show_downloads(self):
        self._clear_cover_info()
        self.queue_btn.setChecked(True)
        self.stack.setCurrentIndex(2)

    # ---------- 搜索 ----------

    def on_search(self):
        keyword = self.search_input.text().strip()
        if not keyword:
            self.search_results = []
            self._rebuild_all()
            return

        self.search_input.setEnabled(False)
        self.filter_btn.setEnabled(False)
        self.search_thread = SearchThread(keyword)
        self.search_thread.finished.connect(self._on_search_finished)
        self.search_thread.error.connect(self._on_search_error)
        self.search_thread.start()

    def _on_search_finished(self, results: list):
        self.search_input.setEnabled(True)
        self.filter_btn.setEnabled(True)
        self.search_results = results
        self._rebuild_all()
        self._show_grid()

    def _on_search_error(self, error_msg: str):
        self.search_input.setEnabled(True)
        self.filter_btn.setEnabled(True)
        QMessageBox.critical(self, "搜索错误", error_msg)

    # ---------- 封面缓存 ----------

    def request_cover(self, source: str, label: QLabel, mode: str = "tile"):
        label.setProperty("coverMode", mode)
        if isinstance(label, CoverTile):
            label.clear_cover()
        else:
            label.setPixmap(QPixmap())
            label.setText("")
        if not source:
            return

        if os.path.isfile(source):
            pixmap = self.cover_cache.get(source)
            if pixmap is None:
                pixmap = QPixmap(source)
                if pixmap.isNull():
                    return
                self.cover_cache[source] = pixmap
            self._apply_cover(label, pixmap)
            return

        if source in self.cover_cache:
            self._apply_cover(label, self.cover_cache[source])
            return
        self._cover_targets.setdefault(source, []).append(weakref.ref(label))
        if source not in self._cover_pending:
            self._cover_pending.add(source)
            QThreadPool.globalInstance().start(CoverTask(source, source, self._cover_signals))

    def _on_cover_loaded(self, key: str, data: bytes):
        self._cover_pending.discard(key)
        pixmap = QPixmap()
        if not data or not pixmap.loadFromData(data):
            self._clear_cover_targets(key)
            return
        self.cover_cache[key] = pixmap
        for ref in self._cover_targets.pop(key, []):
            self._apply_cover(ref(), pixmap)

    def _on_cover_failed(self, key: str):
        self._cover_pending.discard(key)
        self._clear_cover_targets(key)

    def _clear_cover_targets(self, key: str):
        for ref in self._cover_targets.pop(key, []):
            label = ref()
            if label is None:
                continue
            if isinstance(label, CoverTile):
                label.clear_cover()
            else:
                label.setPixmap(QPixmap())
                label.setText("")

    def _apply_cover(self, label: QLabel, pixmap: QPixmap):
        if label is None:
            return
        mode = label.property("coverMode") or "tile"
        if mode == "banner":
            box = QSize(max(320, label.width()), 420)
            scaled = pixmap.scaled(box, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            label.setFixedHeight(scaled.height())
            label.setPixmap(scaled)
            label.setText("")
            self._banner_pixmap = pixmap
        elif isinstance(label, CoverTile):
            label.set_cover(pixmap)
        else:
            size = label.size()
            if size.width() < 10 or size.height() < 10:
                size = QSize(154, 172)
            label.setPixmap(pixmap.scaled(size, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            label.setText("")

    @staticmethod
    def wait_covers():
        QThreadPool.globalInstance().waitForDone()
