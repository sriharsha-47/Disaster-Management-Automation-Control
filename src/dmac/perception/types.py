"""What the vision models hand over: RAW predictions.

This is the OTHER side of the contract. Perception produces these raw, noisy predictions,
and `dmac.events.builder` turns them into one clean, validated IncidentEvent.

    Vision models --> AssetPredictions --> build_event() --> IncidentEvent

Real models (YOLO, a segmentation network, a tracker) will fill these same classes later,
so the rest of the pipeline never has to change.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from dmac.events.schema import DisasterTypeInfo, InputQuality, Source

Fraction = Annotated[float, Field(ge=0.0, le=1.0)]

Label = Literal["person", "vehicle", "emergency_vehicle", "building", "bridge"]
DamageLevel = Literal["none", "minor", "major", "destroyed"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Box(_Strict):
    """A rectangle in NORMALISED coordinates: (0, 0) is top-left and (1, 1) is bottom-right."""

    x1: Fraction
    y1: Fraction
    x2: Fraction
    y2: Fraction

    @property
    def center(self) -> tuple[float, float]:
        return (self.x1 + self.x2) / 2, (self.y1 + self.y2) / 2

    def contains(self, x: float, y: float) -> bool:
        return self.x1 <= x <= self.x2 and self.y1 <= y <= self.y2


class Detection(_Strict):
    """One detected object in one frame."""

    label: Label
    confidence: Fraction
    box: Box
    track_id: int | None = None          # the same object keeps the same id across video frames
    damage: DamageLevel | None = None    # buildings only
    damaged: bool = False                # vehicles (submerged or damaged) and bridges (affected)


class FramePredictions(_Strict):
    """Everything the models found in one image or one video frame."""

    frame_index: int = Field(ge=0)
    time_s: float = Field(default=0.0, ge=0)             # seconds from the start of the video
    image_path: str
    detections: list[Detection] = Field(default_factory=list)
    hazard_regions: list[Box] = Field(default_factory=list)   # simple stand-in for a segmentation mask
    flood_fraction: Fraction = 0.0                       # share of the frame covered by flood water
    road_blocked_fraction: Fraction = 0.0
    fire_present: bool = False
    smoke_present: bool = False
    debris_present: bool = False
    structural_damage_present: bool = False


class AssetPredictions(_Strict):
    """All predictions for one image or one video clip."""

    event_id: str
    source: Source
    input_quality: InputQuality
    disaster_type: DisasterTypeInfo
    frames: list[FramePredictions] = Field(min_length=1)
