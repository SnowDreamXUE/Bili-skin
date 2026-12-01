"""柔和野兽派需要的硬偏移阴影工具。

Qt 样式表不支持 box-shadow，这里用 QGraphicsDropShadowEffect 做
无模糊、有明确偏移的硬阴影，和参考风格的 4px 4px 0 阴影一致。
"""

from PySide6.QtGui import QColor
from PySide6.QtWidgets import QGraphicsDropShadowEffect


def hard_shadow(widget, offset: int = 4, alpha: int = 51):
    """给控件加 2px 边框配套的硬阴影；blurRadius=0 保持边缘锐利。"""
    effect = QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(0)
    effect.setColor(QColor(0, 0, 0, alpha))
    effect.setOffset(offset, offset)
    widget.setGraphicsEffect(effect)
    return effect


def glow_shadow(widget, color: str = "#38bdf8", blur: int = 18,
                offset: int = 6, alpha: int = 130):
    """给悬浮封面加天蓝泛光；带一点偏移，保留柔和野兽派的物理感。"""
    shadow_color = QColor(color)
    shadow_color.setAlpha(alpha)
    effect = QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(blur)
    effect.setColor(shadow_color)
    effect.setOffset(offset, offset)
    widget.setGraphicsEffect(effect)
    return effect
