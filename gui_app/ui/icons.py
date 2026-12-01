"""统一风格的几何 SVG 图标工厂。

所有图标共用 24×24 网格、2.2px 方头描边、零圆角，配合柔和野兽派的
2px 硬边框和粉彩强调，避免混入圆润的 Fluent 线性图标。
"""

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

_SVG = {
    "brand": (
        '<path d="M12 3 4 8v8l8 5 8-5V8l-8-5Z"/>'
        '<path d="m4 8 8 5 8-5M12 13v8"/>'
    ),
    "search": (
        '<circle cx="11" cy="11" r="7"/>'
        '<path d="m20 20-3.5-3.5"/>'
    ),
    "filter": (
        '<path d="M4 5h16l-6.2 7.2V19l-3.6 2v-8.8L4 5Z"/>'
    ),
    "download": (
        '<path d="M12 3v12"/>'
        '<path d="m7 10 5 5 5-5"/>'
        '<path d="M4 20h16"/>'
    ),
    "back": '<path d="m15 5-7 7 7 7"/>',
    "folder": (
        '<path d="M3 7h6l2 2h10v11H3V7Z"/>'
    ),
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "trash": (
        '<path d="M4 7h16"/>'
        '<path d="M9 7V5h6v2"/>'
        '<path d="m6 7 1 13h10l1-13"/>'
    ),
    "pause": '<path d="M9 5v14M15 5v14"/>',
    "play": '<path d="m8 5 11 7-11 7V5Z"/>',
    "shirt": (
        '<path d="M8 3 4 6l2 4 2-1v10h8V9l2 1 2-4-4-3-4 2-4-2Z"/>'
    ),
    "collection": (
        '<rect x="4" y="4" width="7" height="7"/>'
        '<rect x="13" y="4" width="7" height="7"/>'
        '<rect x="4" y="13" width="7" height="7"/>'
        '<rect x="13" y="13" width="7" height="7"/>'
    ),
    "grid": (
        '<rect x="4" y="4" width="7" height="7"/>'
        '<rect x="13" y="4" width="7" height="7"/>'
        '<rect x="4" y="13" width="7" height="7"/>'
        '<rect x="13" y="13" width="7" height="7"/>'
    ),
    "info": (
        '<circle cx="12" cy="12" r="9"/>'
        '<path d="M12 11v5"/>'
        '<path d="M12 8h.01"/>'
    ),
    "minimize": '<path d="M4 12h16"/>',
    "maximize": '<rect x="4" y="4" width="16" height="16"/>',
    "restore": (
        '<rect x="7" y="4" width="13" height="13"/>'
        '<path d="M4 7v13h13"/>'
    ),
    "close": '<path d="M5 5l14 14M19 5 5 19"/>',
}

_ICON_CACHE = {}


def icon(name: str, color: str = "#1a1a1a", size: int = 20) -> QIcon:
    """按名称返回一个统一描边风格的 QIcon。"""
    key = (name, color, size)
    cached = _ICON_CACHE.get(key)
    if cached is not None:
        return cached

    if name not in _SVG:
        raise KeyError(f"Unknown icon: {name}")
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
        'fill="none" stroke="currentColor" stroke-width="2.2" '
        f'stroke-linecap="square" stroke-linejoin="miter">{_SVG[name]}</svg>'
    ).replace("currentColor", color)

    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    pixmap = QPixmap(size * 2, size * 2)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()

    result = QIcon(pixmap)
    _ICON_CACHE[key] = result
    return result
