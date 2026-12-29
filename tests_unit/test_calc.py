"""Tests for the pure calculations. Run: python -m unittest discover tests_unit."""

import importlib.util
from pathlib import Path
import sys
import unittest

_PATH = Path(__file__).parents[1] / "custom_components" / "condensation_guard" / "calc.py"
_SPEC = importlib.util.spec_from_file_location("calc", _PATH)
calc = importlib.util.module_from_spec(_SPEC)
sys.modules["calc"] = calc
_SPEC.loader.exec_module(calc)


class CalcTest(unittest.TestCase):
    """Check formulas against known values and the order of the states."""

    def test_dew_point(self) -> None:
        self.assertAlmostEqual(calc.dew_point(20, 50), 9.26, places=1)
        self.assertAlmostEqual(calc.dew_point(15, 100), 15, places=6)

    def test_absolute_humidity(self) -> None:
        self.assertAlmostEqual(calc.absolute_humidity(20, 50), 8.62, places=1)

    def test_margin_matches_previous_helper(self) -> None:
        # Previous template: (ti - k * (ti - ta)) - td with k = factor
        expected = (21 - 0.4 * (21 - -5)) - calc.dew_point(21, 55)
        self.assertAlmostEqual(calc.condensation_margin(21, 55, -5, 0.4), expected)

    def test_margin_in_summer_is_limited_to_room_temperature(self) -> None:
        self.assertAlmostEqual(calc.condensation_margin(24, 60, 33, 0.5), 24 - calc.dew_point(24, 60))

    def test_condensation_implies_drier_outside_air(self) -> None:
        for inside in range(16, 26):
            for humidity in range(30, 100, 5):
                for outside in range(-15, inside):
                    if calc.condensation_margin(inside, humidity, outside, 0.5) <= 0:
                        self.assertTrue(calc.ventilation_helps(inside, humidity, outside, 100, 0))

    def test_factor_from_u_value(self) -> None:
        for u_value, factor in ((1.1, 0.243), (2.0, 0.403), (2.6, 0.495), (5, 0.781)):
            self.assertAlmostEqual(calc.factor_from_u_value(u_value), factor, places=3)

    def test_ventilation_helps(self) -> None:
        self.assertTrue(calc.ventilation_helps(21, 60, 0, 80, 1))
        self.assertFalse(calc.ventilation_helps(20, 50, 25, 70, 1))

    def test_assessment_order(self) -> None:
        def state(margin, helps=True, window_open=False):
            return calc.assess(
                margin=margin,
                helps=helps,
                window_open=window_open,
                thresholds=calc.Thresholds(),
            )

        self.assertEqual(state(-1, window_open=True), calc.Assessment.VENTILATING)
        self.assertEqual(state(0, helps=False), calc.Assessment.CONDENSATION)
        self.assertEqual(state(1.4), calc.Assessment.VENTILATE)
        self.assertEqual(state(1, helps=False), calc.Assessment.RISK_VENTILATION_USELESS)
        self.assertEqual(state(1.5, helps=False), calc.Assessment.OK)

    def test_raised_setpoint(self) -> None:
        for arguments, expected in (
            ((19.5, 1, 22, 0.5), 20.5),
            ((19.5, 2, 21, 0.5), 21),
            ((19.3, 1, 22, 0.5), 20),
            ((19, 1, 22, 0.1), 20),
            ((22, 1, 22, 0.5), None),
            ((23, 1, 22, 0.5), None),
        ):
            self.assertEqual(calc.raised_setpoint(*arguments), expected)


if __name__ == "__main__":
    unittest.main()
