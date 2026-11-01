from __future__ import annotations

import unittest

from CSRC.environment.hvac_controller import HVACController, HVACMode


class HVACControllerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.controller = HVACController(min_temperature_c=20.0, max_temperature_c=24.0, co2_threshold_ppm=1000.0)


    def test_unknown_control_state_returns_none(self) -> None:
        decision = self.controller.decide(window_open=None, room_in_use=True, temperature_c=22.0, co2_ppm=700.0)

        self.assertIsNone(decision)


    def test_open_window_turns_hvac_off(self) -> None:
        decision = self.controller.decide(window_open=True, room_in_use=True, temperature_c=18.0, co2_ppm=1500.0)

        self.assertEqual(HVACMode.OFF, decision.mode)
        self.assertEqual("window_open", decision.reason)


    def test_unused_room_turns_hvac_off(self) -> None:
        decision = self.controller.decide(window_open=False, room_in_use=False, temperature_c=18.0, co2_ppm=1500.0)

        self.assertEqual(HVACMode.OFF, decision.mode)
        self.assertEqual("room_unused", decision.reason)


    def test_high_co2_requests_ventilation(self) -> None:
        decision = self.controller.decide(window_open=False, room_in_use=True, temperature_c=22.0, co2_ppm=1200.0)

        self.assertEqual(HVACMode.VENTILATE, decision.mode)


    def test_low_temperature_requests_heat(self) -> None:
        decision = self.controller.decide(window_open=False, room_in_use=True, temperature_c=18.0, co2_ppm=700.0)

        self.assertEqual(HVACMode.HEAT, decision.mode)


    def test_high_temperature_requests_cool(self) -> None:
        decision = self.controller.decide(window_open=False, room_in_use=True, temperature_c=27.0, co2_ppm=700.0)

        self.assertEqual(HVACMode.COOL, decision.mode)


    def test_normal_conditions_use_auto(self) -> None:
        decision = self.controller.decide(window_open=False, room_in_use=True, temperature_c=22.0, co2_ppm=700.0)

        self.assertEqual(HVACMode.AUTO, decision.mode)


    def test_co2_priority_over_temperature(self) -> None:
        decision = self.controller.decide(window_open=False, room_in_use=True, temperature_c=27.0, co2_ppm=1200.0)

        self.assertEqual(HVACMode.VENTILATE, decision.mode)


if __name__ == "__main__":
    unittest.main()
