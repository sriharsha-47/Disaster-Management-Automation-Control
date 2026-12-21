"""Load and validate configs/severity.yaml.

Validating the config means a typo or a bad number (for example weights that do not add up
to 1) is caught immediately with a clear message, not hidden inside a strange score.
"""

import math
from pathlib import Path
from typing import Annotated

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

# src/dmac/assessment/config.py  ->  parents[3] is the repository root
DEFAULT_CONFIG_PATH = Path(__file__).resolve().parents[3] / "configs" / "severity.yaml"

ALLOWED_ESCALATIONS = {"people_in_hazard_zone", "worsening_trend", "access_routes_blocked"}
ALLOWED_DEESCALATIONS = {"no_people_detected", "improving_trend"}

Weight = Annotated[float, Field(ge=0.0, le=1.0)]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Weights(_Strict):
    human_impact: Weight
    infrastructure_damage: Weight
    affected_area: Weight
    hazard_level: Weight

    @model_validator(mode="after")
    def _must_add_up_to_one(self):
        total = self.human_impact + self.infrastructure_damage + self.affected_area + self.hazard_level
        if not math.isclose(total, 1.0, abs_tol=1e-6):
            raise ValueError(f"weights must add up to 1.0 but add up to {total}")
        return self


class ReferenceValues(_Strict):
    people_reference_count: float = Field(gt=0)
    other_people_weight: Weight
    area_reference_fraction: float = Field(gt=0, le=1)


class Infrastructure(_Strict):
    building_weight: Weight
    road_weight: Weight
    bridge_bonus_each: Weight

    @model_validator(mode="after")
    def _must_add_up_to_one(self):
        if not math.isclose(self.building_weight + self.road_weight, 1.0, abs_tol=1e-6):
            raise ValueError("infrastructure.building_weight and road_weight must add up to 1.0")
        return self


class BuildingDamageWeights(_Strict):
    none: Weight
    minor: Weight
    major: Weight
    destroyed: Weight


class HazardLevelPoints(_Strict):
    flood_presence: Weight
    fire: Weight
    smoke: Weight
    debris: Weight
    structural_damage: Weight


class SeverityThresholds(_Strict):
    LOW: float
    MODERATE: float
    HIGH: float
    CRITICAL: float

    @model_validator(mode="after")
    def _must_increase(self):
        if not (0 < self.LOW < self.MODERATE < self.HIGH < self.CRITICAL):
            raise ValueError("severity_thresholds must increase: LOW < MODERATE < HIGH < CRITICAL")
        if self.CRITICAL != 100:
            raise ValueError("severity_thresholds.CRITICAL must be 100")
        return self


class Overrides(_Strict):
    mass_exposure_people: int = Field(ge=1)


class PriorityConfig(_Strict):
    max_escalation_steps: int = Field(ge=0, le=3)
    access_blocked_threshold: Weight
    escalate_if: list[str]
    deescalate_if_all: list[str]

    @model_validator(mode="after")
    def _only_known_triggers(self):
        unknown = set(self.escalate_if) - ALLOWED_ESCALATIONS
        if unknown:
            raise ValueError(f"unknown escalate_if trigger(s): {sorted(unknown)}; allowed: {sorted(ALLOWED_ESCALATIONS)}")
        unknown = set(self.deescalate_if_all) - ALLOWED_DEESCALATIONS
        if unknown:
            raise ValueError(
                f"unknown deescalate_if_all condition(s): {sorted(unknown)}; allowed: {sorted(ALLOWED_DEESCALATIONS)}"
            )
        return self


class ReviewConfig(_Strict):
    min_input_quality: Weight
    min_people_confidence: Weight
    min_disaster_confidence: Weight


class SeverityConfig(_Strict):
    weights: Weights
    reference_values: ReferenceValues
    infrastructure: Infrastructure
    building_damage_weights: BuildingDamageWeights
    hazard_level: HazardLevelPoints
    severity_thresholds: SeverityThresholds
    overrides: Overrides
    priority: PriorityConfig
    review: ReviewConfig


def load_config(path: str | Path | None = None) -> SeverityConfig:
    """Read severity.yaml (or another file) and validate it."""
    config_path = Path(path) if path else DEFAULT_CONFIG_PATH
    data = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    return SeverityConfig.model_validate(data)
