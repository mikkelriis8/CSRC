from __future__ import annotations

from dataclasses import dataclass


AVAILABLE_SCENARIOS = (
    "normal_use",
    "window_left_open",
    "window_left_open_then_return",
    "motion_grace_period",
    "hvac_demo",
    "power_and_lighting",
)

SensorValue = bool | int | float


@dataclass
class ScenarioStep:
    delay_before_seconds: float
    sensor: str
    value: SensorValue


def build_scenario(name: str, *, step_delay_seconds: float = 1.0, return_delay_seconds: float = 10.0) -> tuple[ScenarioStep, ...]:
    if step_delay_seconds < 0:
        raise ValueError("step_delay_seconds must be zero or greater")
    if return_delay_seconds < 0:
        raise ValueError("return_delay_seconds must be zero or greater")

    if name == "normal_use":
        return (
            ScenarioStep(0.0, "window", False),
            ScenarioStep(step_delay_seconds, "occupancy", True),
        )

    if name == "window_left_open":
        return (
            ScenarioStep(0.0, "window", False),
            ScenarioStep(step_delay_seconds, "occupancy", True),
            ScenarioStep(step_delay_seconds, "window", True),
            ScenarioStep(step_delay_seconds, "occupancy", False),
        )

    if name == "window_left_open_then_return":
        return (
            ScenarioStep(0.0, "window", False),
            ScenarioStep(step_delay_seconds, "occupancy", True),
            ScenarioStep(step_delay_seconds, "window", True),
            ScenarioStep(step_delay_seconds, "occupancy", False),
            ScenarioStep(return_delay_seconds, "occupancy", True)
        )

    if name == "motion_grace_period":
        return (
            ScenarioStep(0.0, "window", False),
            ScenarioStep(step_delay_seconds, "occupancy", True),
            ScenarioStep(step_delay_seconds, "window", True),
            ScenarioStep(step_delay_seconds, "motion", True),
            ScenarioStep(step_delay_seconds, "occupancy", False),
            ScenarioStep(step_delay_seconds, "motion", False)
        )

    if name == "hvac_demo":
        return (
            ScenarioStep(0.0, "window", False),
            ScenarioStep(step_delay_seconds, "occupancy", True),
            ScenarioStep(step_delay_seconds, "temperature", 22.0),
            ScenarioStep(step_delay_seconds, "co2", 700),
            ScenarioStep(step_delay_seconds, "co2", 1300),
            ScenarioStep(step_delay_seconds, "window", True),
            ScenarioStep(step_delay_seconds, "window", False),
            ScenarioStep(step_delay_seconds, "co2", 700),
            ScenarioStep(step_delay_seconds, "temperature", 27.0),
            ScenarioStep(step_delay_seconds, "temperature", 18.0),
        )

    if name == "power_and_lighting":
        return (
            ScenarioStep(0.0, "window", False),
            ScenarioStep(step_delay_seconds, "occupancy", True),
            ScenarioStep(step_delay_seconds, "power", 400.0),
            ScenarioStep(step_delay_seconds, "motion", True),
            ScenarioStep(step_delay_seconds, "motion", False),
            ScenarioStep(step_delay_seconds, "power", 1400.0),
            ScenarioStep(step_delay_seconds, "power", 800.0),
            ScenarioStep(return_delay_seconds, "power", 0.0),
        )

    raise ValueError(f"Unknown simulator scenario: {name}. Expected one of: {', '.join(AVAILABLE_SCENARIOS)}")
