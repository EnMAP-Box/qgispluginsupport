from hashlib import sha256

from qgis.PyQt.QtCore import NULL
from qgis.PyQt.QtGui import QColor
from qgis.core import (
    QgsExpressionContext, QgsExpressionFunction, QgsFeature, QgsGeometry, QgsMapLayer,
    QgsSymbolLayerUtils,
)

from .helpers import HelpStringMaker


def _value_key(value):
    """Keep map order and temporary QGIS wrapper addresses out of the color key."""
    if isinstance(value, dict):
        return ('map', sorted((repr(_value_key(k)), _value_key(v)) for k, v in value.items()))
    if isinstance(value, (set, frozenset)):
        return ('set', sorted(repr(_value_key(item)) for item in value))
    if isinstance(value, list):
        return [_value_key(item) for item in value]
    if isinstance(value, tuple):
        return tuple(_value_key(item) for item in value)
    if isinstance(value, QgsFeature):
        return ('feature', value.id(), _value_key(value.attributes()), _value_key(value.geometry()))
    if isinstance(value, QgsGeometry):
        return ('geometry', bytes(value.asWkb()))
    if isinstance(value, QgsMapLayer):
        return ('layer', value.id())
    return value


def _luminance(color: QColor) -> float:
    """WCAG relative luminance of the 8-bit sRGB color."""
    def linear(channel):
        c = channel / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * linear(color.red()) + 0.7152 * linear(color.green()) + 0.0722 * linear(color.blue())


def _contrast_color(color: QColor, background: QColor) -> QColor:
    # Search for the smallest blend toward black or white that reaches 4.5:1.
    bg = _luminance(background) + 0.05
    fg = _luminance(color) + 0.05
    if max(fg, bg) >= 4.5 * min(fg, bg):
        return color

    # The higher-contrast endpoint always gives at least 4.5:1.
    target = 0 if bg / 0.05 >= 1.05 / bg else 255
    channels = color.getRgb()[:3]
    low, high = 1, 255
    result = QColor(target, target, target)
    while low < high:
        amount = (low + high) // 2
        candidate = QColor(*(round(c + (target - c) * amount / 255) for c in channels))
        fg = _luminance(candidate) + 0.05
        if max(fg, bg) >= 4.5 * min(fg, bg):
            result = candidate
            high = amount
        else:
            low = amount + 1
    return result


class ValueColor(QgsExpressionFunction):
    NAME = 'value_color'
    GROUP = 'Color'

    def __init__(self):
        args = [
            QgsExpressionFunction.Parameter('value'),
            QgsExpressionFunction.Parameter('background', optional=True),
        ]
        helptext = HelpStringMaker().helpText(self.NAME, args)
        super().__init__(self.NAME, args, self.GROUP, helptext, handlesNull=True)

    def func(self, values, context: QgsExpressionContext, parent, node):
        key = repr(_value_key(values[0])).encode('utf-8')
        color = QColor(*sha256(key).digest()[:3])
        if len(values) > 1 and values[1] not in (None, NULL):
            background = values[1]
            if not isinstance(background, QColor):
                background = QgsSymbolLayerUtils.parseColor(str(background))
            if not background.isValid():
                parent.setEvalErrorString('Invalid background color')
                return None
            color = _contrast_color(color, background)
        return color.name()

    def usesGeometry(self, node) -> bool:
        return False

    def referencedColumns(self, node) -> list:
        return []
