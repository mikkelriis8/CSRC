from __future__ import annotations

import unittest

from services.sensor_simulator.scenarios import build_scenario


class SensorSimulatorScenarioTests(unittest.TestCase):
    def test_normal_use_scenario(self) -> None:
        scenario = build_scenario("normal_use", step_delay_seconds=1.0)

        self.assertEqual(2, len(scenario))
        self.assertEqual("window", scenario[0].sensor)
        self.assertFalse(scenario[0].value)
        self.assertEqual("occupancy", scenario[1].sensor)
        self.assertTrue(scenario[1].value)


    def test_window_left_open_ends_open_and_unoccupied(self) -> None:
        scenario = build_scenario("window_left_open", step_delay_seconds=1.0)

        self.assertEqual("window", scenario[-2].sensor)
        self.assertTrue(scenario[-2].value)
        self.assertEqual("occupancy", scenario[-1].sensor)
        self.assertFalse(scenario[-1].value)


    def test_return_scenario_ends_occupied(self) -> None:
        scenario = build_scenario("window_left_open_then_return", step_delay_seconds=1.0, return_delay_seconds=10.0)

        self.assertEqual("occupancy", scenario[-1].sensor)
        self.assertTrue(scenario[-1].value)
        self.assertEqual(10.0, scenario[-1].delay_before_seconds)


    def test_motion_scenario(self):
        scenario = build_scenario("motion_grace_period")

        values = [x.value for x in scenario if x.sensor == "motion"]
        self.assertEqual([True, False], values)


    def test_hvac_demo_contains_environment_readings(self) -> None:
        scenario = build_scenario("hvac_demo")
        sensors = [step.sensor for step in scenario]

        self.assertIn("temperature", sensors)
        self.assertIn("co2", sensors)


    def test_unknown_scenario_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            build_scenario("does_not_exist")


    def test_negative_step_delay_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            build_scenario("normal_use", step_delay_seconds=-1.0)


    def test_negative_return_delay_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            build_scenario("window_left_open_then_return", return_delay_seconds=-1.0)


if __name__ == "__main__":
    unittest.main()
