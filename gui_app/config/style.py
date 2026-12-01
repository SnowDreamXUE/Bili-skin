"""柔和野兽派（Soft Brutalism）主题。

浅灰画布 + 白色卡片 + 2px 深灰硬边框 + 4px 硬偏移阴影 + 粉彩强调。
圆角一律为 0；阴影靠 QGraphicsDropShadowEffect 在代码中叠加。
"""

YARKDOWN_STYLE = """
QMainWindow {
    background: #f5f5f5;
}

/* 自绘标题栏：方角、2px 硬边、粉彩悬停 */
QWidget#appRoot {
    background: #f5f5f5;
    border: 2px solid #262626;
}
QFrame#titleBar {
    background: #ffffff;
    border-bottom: 2px solid #262626;
}
QLabel#titleIcon { background: transparent; }
QLabel#titleText {
    color: #1a1a1a;
    font-size: 14px;
    font-weight: 800;
}
QToolButton#windowControl, QToolButton#closeControl {
    background: #ffffff;
    border: none;
    border-radius: 0px;
    width: 32px;
    height: 28px;
    padding: 0px;
    margin-left: 4px;
}
QToolButton#windowControl:hover { background: #f472b6; }
QToolButton#closeControl:hover { background: #fca5a5; }
QToolButton#windowControl:pressed, QToolButton#closeControl:pressed { background: #d1d5db; }
QSizeGrip { background: transparent; }

QWidget {
    font-family: "Inter", "Segoe UI Variable Text", "Segoe UI", "Microsoft YaHei UI", sans-serif;
    font-size: 15px;
    font-weight: 500;
    color: #1a1a1a;
}

/* 画布与侧栏 */
QWidget#libraryPage {
    background: #f5f5f5;
}
QWidget#leftPanel {
    background: #ffffff;
    border-right: 2px solid #262626;
}

/* 侧栏品牌区 */
QLabel#brandIcon { background: transparent; }
QLabel#brandTitle {
    color: #1a1a1a;
    font-size: 24px;
    font-weight: 800;
    letter-spacing: -0.02em;
}
QLabel#brandSub {
    color: #6b7280;
    font-size: 13px;
    font-weight: 700;
    letter-spacing: 0.04em;
}

/* 输入：零圆角、2px 边框，聚焦改天蓝 */
QLineEdit {
    border: 2px solid #262626;
    border-radius: 0px;
    padding: 10px 14px;
    background: #ffffff;
    color: #1a1a1a;
    font-size: 15px;
    selection-background-color: #38bdf8;
    selection-color: #1a1a1a;
}
QLineEdit:hover { border-color: #1a1a1a; }
QLineEdit:focus { border: 2px solid #38bdf8; }
QLineEdit#searchInput {
    font-size: 15px;
    padding: 10px 14px 10px 4px;
}

/* 列表 */
QListWidget#skinList {
    border: none;
    border-radius: 0px;
    background: transparent;
    outline: none;
    padding: 8px 0px;
}
QListWidget#skinList::item {
    border-left: 4px solid transparent;
    border-radius: 0px;
    margin: 2px 0px;
    padding: 0px;
}
QListWidget#skinList::item:hover { background: rgba(163, 230, 53, 0.18); }
QListWidget#skinList::item:selected {
    background: rgba(244, 114, 182, 0.18);
    border-left: 4px solid #f472b6;
}

QWidget#skinRow { background: transparent; }
QLabel#skinTypeIcon {
    background: rgba(56, 189, 248, 0.15);
    border: 2px solid #262626;
    border-radius: 0px;
}
QLabel#skinName { color: #1a1a1a; font-size: 15px; font-weight: 500; }

/* 粉彩标签 */
QLabel#skinBadge {
    color: #1a1a1a;
    font-size: 13px;
    font-weight: 700;
    background: rgba(163, 230, 53, 0.15);
    border: 2px solid #262626;
    border-radius: 0px;
    padding: 2px 8px;
}
QLabel#skinBadge[downloaded="true"] {
    background: rgba(244, 114, 182, 0.15);
}

QWidget#groupHeader {
    background: #ffffff;
    border: 2px solid #262626;
    border-radius: 0px;
}
QLabel#groupHeaderIcon { background: transparent; }
QLabel#groupHeaderLabel {
    color: #1a1a1a;
    font-size: 13px;
    font-weight: 700;
    letter-spacing: 0.04em;
}

/* 按钮：白底深色描边，hover 柔粉，按下位移 */
QPushButton {
    background: #ffffff;
    border: 2px solid #262626;
    border-radius: 0px;
    padding: 12px 24px;
    color: #1a1a1a;
    font-size: 15px;
    font-weight: 700;
    min-height: 18px;
}
QPushButton:hover {
    background: #f472b6;
    color: #ffffff;
    border-color: #262626;
}
QPushButton:pressed {
    background: #f472b6;
    color: #ffffff;
    margin: 4px 4px 0px 0px;
}
QPushButton:disabled {
    background: #f5f5f5;
    color: #9ca3af;
    border-color: #9ca3af;
}

QPushButton#primaryButton {
    background: #ffffff;
    border: 2px solid #262626;
    color: #1a1a1a;
    font-weight: 800;
}
QPushButton#primaryButton:hover { background: #f472b6; color: #ffffff; }
QPushButton#primaryButton:pressed { background: #f472b6; color: #ffffff; }

QPushButton#dangerButton {
    background: #ffffff;
    border: 2px solid #262626;
    color: #1a1a1a;
}
QPushButton#dangerButton:hover { background: #fbbf24; color: #1a1a1a; }

QPushButton#ghostButton {
    background: #ffffff;
    border: 2px solid #262626;
    color: #1a1a1a;
    padding: 10px 16px;
}
QPushButton#ghostButton:hover { background: #f472b6; color: #ffffff; }

QPushButton#filterButton {
    background: #ffffff;
    border: 2px solid #262626;
    border-radius: 0px;
    padding: 0px;
}
QPushButton#filterButton:hover { background: #f472b6; }
QPushButton#filterButton:checked { background: #f472b6; }

QPushButton#queueButton, QPushButton#addAllButton, QPushButton#pathButton {
    background: #ffffff;
    border: 2px solid #262626;
    border-radius: 0px;
    color: #1a1a1a;
    padding: 12px 16px;
    text-align: left;
}
QPushButton#queueButton:hover, QPushButton#addAllButton:hover, QPushButton#pathButton:hover { background: #f472b6; color: #ffffff; }
QPushButton#pathButton { font-size: 13px; padding: 8px 12px; }
QPushButton#queueButton:checked {
    background: rgba(56, 189, 248, 0.15);
    color: #1a1a1a;
    border-color: #262626;
}

/* 右侧内容区 */
QStackedWidget#contentStack { background: #f5f5f5; border: none; }
QWidget#contentView, QWidget#contentHost, QWidget#contentViewport {
    background: #f5f5f5;
}
QScrollArea#contentScroll { background: #f5f5f5; border: none; }

/* 封面仍是纯图片：无框、无圆角、无文字 */
QLabel#coverTile {
    background: transparent;
    border: 0px solid transparent;
    border-radius: 0px;
}

/* 悬停信息条：固定在页面底部，不覆盖内容 */
QFrame#hoverInfoBar {
    background: #ffffff;
    border: 2px solid #262626;
    border-radius: 0px;
}
QLabel#hoverInfoIcon { background: transparent; }
QLabel#hoverInfoText {
    color: #1a1a1a;
    font-size: 13px;
    font-weight: 500;
}
QLabel#hoverInfoText[hasInfo="true"] { font-weight: 700; }

QLabel#detailBanner { background: transparent; border: none; color: transparent; }
QLabel#detailName {
    color: #1a1a1a;
    font-size: 24px;
    font-weight: 800;
    letter-spacing: -0.02em;
}
QLabel#detailType {
    color: #1a1a1a;
    font-size: 13px;
    font-weight: 700;
    background: rgba(244, 114, 182, 0.15);
    border: 2px solid #262626;
    border-radius: 0px;
    padding: 2px 8px;
}
QLabel#detailRow { color: #4b5563; font-size: 13px; font-weight: 500; }

/* 内容卡 */
QFrame#resourcePanel {
    background: #ffffff;
    border: 2px solid #262626;
    border-radius: 0px;
}
QWidget#resourceHeader {
    background: #ffffff;
    border-bottom: 2px solid #262626;
    border-radius: 0px;
}
QLabel#panelTitle {
    color: #1a1a1a;
    font-size: 18px;
    font-weight: 800;
}
QLabel#panelHint { color: #6b7280; font-size: 13px; font-weight: 500; }

QWidget#resourceCard {
    background: #ffffff;
    border: 2px solid #262626;
    border-radius: 0px;
}
QWidget#resourceCard:hover { border-color: #f472b6; }
QWidget#resourceCard[downloaded="true"] { background: #f9fafb; }
QLabel#resourceName {
    color: #1a1a1a;
    font-size: 15px;
    font-weight: 700;
}
QLabel#resourceName[downloaded="true"] { color: #4b5563; }
QCheckBox#resourceCheck {
    background: transparent;
    color: #1a1a1a;
    font-size: 15px;
    font-weight: 700;
}
QLabel#resourceStatus {
    color: #1a1a1a;
    font-size: 13px;
    font-weight: 700;
    background: rgba(163, 230, 53, 0.15);
    border: 2px solid #262626;
    border-radius: 0px;
    padding: 2px 8px;
}
QLabel#resourceStatus[downloaded="true"] {
    background: rgba(156, 163, 175, 0.15);
    color: #4b5563;
}

QWidget#actionRow {
    background: #ffffff;
    border-top: 2px solid #262626;
    border-radius: 0px;
}

/* 下载队列：整行铺满，只靠一个外框收住 */
QWidget#downloadRow {
    background: #ffffff;
    border: none;
    border-bottom: 1px solid #e5e5e5;
    border-radius: 0px;
}
QWidget#downloadRow:hover { background: #fafafa; }

QTextEdit {
    border: none;
    border-radius: 0px;
    background: #ffffff;
    color: #1a1a1a;
    padding: 12px 14px;
    font-size: 13px;
    selection-background-color: #38bdf8;
    selection-color: #1a1a1a;
}

QProgressBar {
    height: 8px;
    border: 2px solid #262626;
    border-radius: 0px;
    background: #f5f5f5;
    text-align: center;
    font-size: 10px;
    color: #1a1a1a;
}
QProgressBar::chunk { background-color: #a3e635; border-radius: 0px; }

QLabel.title { font-size: 24px; font-weight: 800; color: #1a1a1a; }
QLabel.info { color: #6b7280; font-size: 13px; }
QLabel.success { color: #1a1a1a; }
QLabel.warning { color: #92400e; }
QLabel.error { color: #1a1a1a; }

QScrollArea { border: none; background: #f5f5f5; }
QSplitter::handle { background: #262626; }

QScrollBar:vertical {
    width: 12px;
    background: #f5f5f5;
    margin: 0px;
}
QScrollBar::handle:vertical {
    background: #262626;
    border-radius: 0px;
    min-height: 32px;
}
QScrollBar::handle:vertical:hover { background: #f472b6; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: #f5f5f5; }

QScrollBar:horizontal {
    height: 12px;
    background: #f5f5f5;
    margin: 0px;
}
QScrollBar::handle:horizontal {
    background: #262626;
    border-radius: 0px;
    min-width: 32px;
}
QScrollBar::handle:horizontal:hover { background: #f472b6; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0px; }
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal { background: #f5f5f5; }

QToolTip {
    background-color: #ffffff;
    border: 2px solid #262626;
    border-radius: 0px;
    color: #1a1a1a;
    padding: 8px;
}
"""

# 兼容旧引用
ELEMENTUI_STYLE = YARKDOWN_STYLE
