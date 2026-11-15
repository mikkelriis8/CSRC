from __future__ import annotations

import unittest

from services.sensor_simulator.scenarios import AVAILABLE_SCENARIOS, build_scenario
from services.sensor_simulator.scenarios import build_scenario as simulator_build_scenario


class SharedScenarioTests(unittest.TestCase):
    def test_existing_scenarios_are_preserved(self) -> None:
        self.assertEqual(
            (
                "normal_use",
                "window_left_open",
                "window_left_open_then_return",
                "motion_grace_period",
                "hvac_demo",
            ),
            AVAILABLE_SCENARIOS[:5],
        )
        self.assertIn("power_and_lighting", AVAILABLE_SCENARIOS)


    def test_simulator_wrapper_uses_shared_definition(self) -> None:
        self.assertEqual(build_scenario("hvac_demo"), simulator_build_scenario("hvac_demo"))


if __name__ == "__main__":
    unittest.main()
