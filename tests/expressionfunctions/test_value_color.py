from qgis.PyQt.QtGui import QColor
from qgis.core import QgsExpression, QgsExpressionContext, QgsFeature

from qps.expressionfunctions import ValueColor, registerQgsExpressionFunctions
from qps.testing import start_app, TestCase

start_app()


class ValueColorTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if not QgsExpression.isFunctionName(ValueColor.NAME):
            registerQgsExpressionFunctions()

    def evaluate_color(self, args):
        expression = QgsExpression(f'value_color({args})')
        context = QgsExpressionContext()
        self.assertTrue(expression.prepare(context), expression.parserErrorString())
        result = expression.evaluate(context)
        self.assertFalse(expression.hasEvalError(), expression.evalErrorString())
        self.assertRegex(result, '^#[0-9a-f]{6}$')
        return result

    def test_repeatable(self):
        for arg in ['NULL', '1', "'1'", 'array(1, NULL)', 'make_point(1, 2)', "to_date('2026-03-01')"]:
            self.assertEqual(self.evaluate_color(arg), self.evaluate_color(arg + ', NULL'))
        self.assertNotEqual(self.evaluate_color('1'), self.evaluate_color("'1'"))
        self.assertEqual(self.evaluate_color("map('a', 1, 'b', 2)"),
                         self.evaluate_color("map('b', 2, 'a', 1)"))
        feature = QgsFeature(5)
        function = ValueColor()
        self.assertEqual(function.func([feature], None, None, None),
                         function.func([QgsFeature(feature)], None, None, None))

    def test_background(self):
        self.assertEqual(self.evaluate_color("'forest'"), '#a6586e')
        self.assertEqual(self.evaluate_color("'forest', background:='white'"), '#a6586e')
        self.assertEqual(self.evaluate_color("'forest', color_rgb(1, 2, 3)"), '#a95f74')

    def test_contrast(self):
        def luminance(name):
            channels = QColor(name).getRgbF()[:3]
            return sum(weight * (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
                       for weight, c in zip((0.2126, 0.7152, 0.0722), channels))

        for background in ['black', 'white', '#757575', '#767676', '#777777', '#1299de']:
            for value in range(20):
                foreground = self.evaluate_color(f"{value}, '{background}'")
                dark, light = sorted([luminance(background), luminance(foreground)])
                self.assertGreaterEqual((light + 0.05) / (dark + 0.05), 4.5)

    def test_invalid_background(self):
        expression = QgsExpression("value_color(42, 'not a color')")
        self.assertIsNone(expression.evaluate())
        self.assertIn('Invalid background color', expression.evalErrorString())
