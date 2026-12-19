"""
Incident Event schema (version 0.1)
===================================

This file is the CONTRACT between the vision side (SEE) and the reasoning side
(UNDERSTAND / ASSESS / REPORT) of the pipeline.

    Vision models  --->  IncidentEvent  --->  Agent + Severity engine + Report

Why a strict schema?
- Vision models produce messy, raw predictions. Everything downstream needs
  clean, predictable data.
- If the data is impossible (e.g. 9 people "in the hazard zone" out of 5 people),
  we want to stop at the door, not discover it inside a report.
- Teams can build their parts independently as long as they agree on this file.

Rule: change this file only through a reviewed pull request, and bump
SCHEMA_VERSION when you do.
"""

from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

SCHEMA_VERSION = "0.1"

# Reusable "building blocks" for field types ---------------------------------
Fraction = Annotated[float, Field(ge=0.0, le=1.0)]   # a number between 0 and 1
Count = Annotated[int, Field(ge=0)]                  # a whole number, never negative


class _Strict(BaseModel):
    """Base class for every model below.

    extra="forbid" means an unknown field is an ERROR. This catches typos such as
    'peple' instead of 'people' instead of silently ignoring them.
    """

    model_config = ConfigDict(extra="forbid")


# --------------------------------------------------------------------------- #
# Enumerations: fixed lists of allowed values
# --------------------------------------------------------------------------- #
class SourceType(str, Enum):
    IMAGE = "image"
    DRONE_VIDEO = "drone_video"
    CCTV_VIDEO = "cctv_video"
    OTHER = "other"


class DisasterType(str, Enum):
    FLOOD = "flood"
    FIRE = "fire"
    OTHER = "other"


class QualityIssue(str, Enum):
    LOW_LIGHT = "low_light"
    BLUR = "blur"
    SMOKE = "smoke"
    RAIN = "rain"
    OCCLUSION = "occlusion"


class TrendDirection(str, Enum):
    IMPROVING = "improving"
    STABLE = "stable"
    WORSENING = "worsening"
    UNKNOWN = "unknown"


# --------------------------------------------------------------------------- #
# Building blocks of an event
# --------------------------------------------------------------------------- #
class GPS(_Strict):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class Source(_Strict):
    """Where the data came from."""

    source_type: SourceType
    file_ref: str = Field(min_length=1, description="Path or ID of the original image/video")
    captured_at: datetime | None = None
    gps: GPS | None = None
    altitude_m: float | None = Field(default=None, ge=0, description="Drone altitude, if known")

    @property
    def is_video(self) -> bool:
        return self.source_type in (SourceType.DRONE_VIDEO, SourceType.CCTV_VIDEO)


class InputQuality(_Strict):
    """How trustworthy is the input? A low score leads to extra human review."""

    score: Fraction                      # 0 = unusable, 1 = perfect
    issues: list[QualityIssue] = Field(default_factory=list)


class DisasterTypeInfo(_Strict):
    label: DisasterType
    confidence: Fraction


class People(_Strict):
    total: Count
    in_hazard_zone: Count = 0            # people overlapping a hazard region (e.g. flood water)
    avg_confidence: Fraction | None = None   # None when nobody was detected

    @model_validator(mode="after")
    def _zone_cannot_exceed_total(self):
        if self.in_hazard_zone > self.total:
            raise ValueError(
                f"people.in_hazard_zone ({self.in_hazard_zone}) cannot be larger than people.total ({self.total})"
            )
        return self


class Vehicles(_Strict):
    total: Count
    submerged_or_damaged: Count = 0
    emergency_vehicles: Count = 0

    @model_validator(mode="after")
    def _subsets_cannot_exceed_total(self):
        for name in ("submerged_or_damaged", "emergency_vehicles"):
            value = getattr(self, name)
            if value > self.total:
                raise ValueError(f"vehicles.{name} ({value}) cannot be larger than vehicles.total ({self.total})")
        return self


class BuildingDamageCounts(_Strict):
    """Number of buildings at each damage level (same four levels as the xBD dataset)."""

    none: Count = 0
    minor: Count = 0
    major: Count = 0
    destroyed: Count = 0

    @property
    def total(self) -> int:
        return self.none + self.minor + self.major + self.destroyed


class Buildings(_Strict):
    total: Count
    damage: BuildingDamageCounts = Field(default_factory=BuildingDamageCounts)

    @model_validator(mode="after")
    def _damage_counts_must_add_up(self):
        if self.damage.total != self.total:
            raise ValueError(
                f"buildings.damage counts add up to {self.damage.total} but buildings.total is {self.total}"
            )
        return self


class RoadsAndBridges(_Strict):
    blocked_fraction: Fraction = 0.0     # share of visible road area that is blocked or flooded
    bridges_affected: Count = 0


class Hazards(_Strict):
    flood_area_fraction: Fraction = 0.0  # share of the image covered by flood water
    fire_present: bool = False
    smoke_present: bool = False
    debris_present: bool = False
    structural_damage_present: bool = False


class Trend(_Strict):
    """Only for video: is the situation getting better or worse over time?"""

    direction: TrendDirection
    hazard_area_change_per_min: float | None = None   # e.g. +0.04 = flood grows 4 points per minute


class EvidenceItem(_Strict):
    """A picture (or video frame) a human reviewer can look at to check the detections."""

    image_path: str
    annotated_path: str | None = None    # same image with boxes/masks drawn on it
    frame_index: int | None = Field(default=None, ge=0)
    note: str | None = None


# --------------------------------------------------------------------------- #
# The event itself
# --------------------------------------------------------------------------- #
class IncidentEvent(_Strict):
    """One analysed asset (image or video clip) turned into structured facts."""

    schema_version: str = SCHEMA_VERSION
    event_id: str = Field(min_length=1)
    source: Source
    input_quality: InputQuality
    disaster_type: DisasterTypeInfo
    people: People
    vehicles: Vehicles
    buildings: Buildings
    roads_bridges: RoadsAndBridges = Field(default_factory=RoadsAndBridges)
    hazards: Hazards = Field(default_factory=Hazards)
    trend: Trend | None = None           # only allowed for video sources
    evidence: list[EvidenceItem] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_version_and_trend(self):
        if self.schema_version != SCHEMA_VERSION:
            raise ValueError(
                f"schema_version is '{self.schema_version}' but this code expects '{SCHEMA_VERSION}'"
            )
        if self.trend is not None and not self.source.is_video:
            raise ValueError("trend can only be given for video sources (a single image has no time dimension)")
        return self


# --------------------------------------------------------------------------- #
# Small helpers
# --------------------------------------------------------------------------- #
def load_event(path: str | Path) -> IncidentEvent:
    """Read a JSON file and validate it. Raises pydantic.ValidationError if it is invalid."""
    text = Path(path).read_text(encoding="utf-8")
    return IncidentEvent.model_validate_json(text)
