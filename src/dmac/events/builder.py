"""Turn raw perception output into one clean IncidentEvent (the "structured event layer").

Raw models say things like "person, person, person, vehicle...", frame after frame. This module:

1. Drops weak detections (low confidence) and flickers (objects seen in too few frames)
2. Counts each real object ONCE, using track ids, so video does not count the same person 50 times
3. Applies spatial logic: is a person standing inside the hazard region?
4. Summarises the whole clip into the fields of the IncidentEvent, including the trend over time

Counting policy (also written in overview.md):
- A "track" is one object followed over several frames. An image detection is its own track.
- A track counts if its average confidence is high enough AND it appears in enough frames.
- A track is "in the hazard zone" if it was inside a hazard region in MOST of its frames.
- Flood coverage is the MEDIAN over frames, so one odd frame cannot swing the result.
"""

from collections import defaultdict
from dataclasses import dataclass
from statistics import mean, median

from dmac.events.schema import (
    Buildings,
    BuildingDamageCounts,
    EvidenceItem,
    Hazards,
    IncidentEvent,
    People,
    RoadsAndBridges,
    Trend,
    TrendDirection,
    Vehicles,
)
from dmac.perception.types import AssetPredictions, Detection, FramePredictions

TREND_THRESHOLD_PER_MIN = 0.01     # a flood growing faster than this per minute counts as "worsening"
_DAMAGE_ORDER = ["none", "minor", "major", "destroyed"]


@dataclass
class Track:
    """One real-world object, summarised over all the frames it appeared in."""

    label: str
    mean_confidence: float
    frames_seen: int
    in_hazard_zone: bool
    damaged: bool
    worst_damage: str


# --------------------------------------------------------------------------- #
# Step 1: group detections into tracks
# --------------------------------------------------------------------------- #
def _in_hazard_zone(detection: Detection, frame: FramePredictions) -> bool:
    cx, cy = detection.box.center
    return any(region.contains(cx, cy) for region in frame.hazard_regions)


def _build_tracks(frames: list[FramePredictions]) -> list[Track]:
    groups: dict[object, list[tuple[Detection, bool]]] = defaultdict(list)
    for frame in frames:
        for i, det in enumerate(frame.detections):
            # Untracked detections (single images) each become their own track.
            key = det.track_id if det.track_id is not None else ("single", frame.frame_index, i)
            groups[key].append((det, _in_hazard_zone(det, frame)))

    tracks = []
    for observations in groups.values():
        dets = [d for d, _ in observations]
        in_zone_count = sum(1 for _, z in observations if z)
        worst = max((d.damage or "none" for d in dets), key=_DAMAGE_ORDER.index)
        tracks.append(
            Track(
                label=dets[0].label,
                mean_confidence=mean(d.confidence for d in dets),
                frames_seen=len(observations),
                in_hazard_zone=in_zone_count * 2 > len(observations),   # strictly more than half
                damaged=any(d.damaged for d in dets),
                worst_damage=worst,
            )
        )
    return tracks


# --------------------------------------------------------------------------- #
# Step 2: the flood trend over time (video only)
# --------------------------------------------------------------------------- #
def _flood_trend(frames: list[FramePredictions]) -> Trend:
    times = [f.time_s for f in frames]
    values = [f.flood_fraction for f in frames]
    if len(frames) < 2 or max(times) == min(times):
        return Trend(direction=TrendDirection.UNKNOWN)

    # Least-squares slope: how much the flooded fraction changes per second.
    t_mean, v_mean = mean(times), mean(values)
    slope = sum((t - t_mean) * (v - v_mean) for t, v in zip(times, values)) / sum((t - t_mean) ** 2 for t in times)
    per_min = slope * 60

    if per_min > TREND_THRESHOLD_PER_MIN:
        direction = TrendDirection.WORSENING
    elif per_min < -TREND_THRESHOLD_PER_MIN:
        direction = TrendDirection.IMPROVING
    else:
        direction = TrendDirection.STABLE
    return Trend(direction=direction, hazard_area_change_per_min=round(per_min, 4))


# --------------------------------------------------------------------------- #
# The public function
# --------------------------------------------------------------------------- #
def build_event(asset: AssetPredictions, *, min_confidence: float = 0.35, min_track_frames: int = 5) -> IncidentEvent:
    """Convert raw predictions into a validated IncidentEvent."""
    frames = sorted(asset.frames, key=lambda f: (f.time_s, f.frame_index))
    needed_frames = min(min_track_frames, len(frames))      # a single image can only ever show 1 frame

    kept = [t for t in _build_tracks(frames) if t.mean_confidence >= min_confidence and t.frames_seen >= needed_frames]
    of = lambda *labels: [t for t in kept if t.label in labels]   # noqa: E731  (tiny helper: tracks by label)

    people = of("person")
    vehicles = of("vehicle", "emergency_vehicle")
    buildings = of("building")
    bridges = of("bridge")

    damage_counts = {level: sum(1 for b in buildings if b.worst_damage == level) for level in _DAMAGE_ORDER}

    return IncidentEvent(
        event_id=asset.event_id,
        source=asset.source,
        input_quality=asset.input_quality,
        disaster_type=asset.disaster_type,
        people=People(
            total=len(people),
            in_hazard_zone=sum(p.in_hazard_zone for p in people),
            avg_confidence=round(mean(p.mean_confidence for p in people), 3) if people else None,
        ),
        vehicles=Vehicles(
            total=len(vehicles),
            submerged_or_damaged=sum(v.damaged for v in vehicles),
            emergency_vehicles=sum(1 for v in of("emergency_vehicle")),
        ),
        buildings=Buildings(total=len(buildings), damage=BuildingDamageCounts(**damage_counts)),
        roads_bridges=RoadsAndBridges(
            blocked_fraction=round(mean(f.road_blocked_fraction for f in frames), 3),
            bridges_affected=sum(b.damaged for b in bridges),
        ),
        hazards=Hazards(
            flood_area_fraction=round(median(f.flood_fraction for f in frames), 3),
            fire_present=any(f.fire_present for f in frames),
            smoke_present=any(f.smoke_present for f in frames),
            debris_present=any(f.debris_present for f in frames),
            structural_damage_present=any(f.structural_damage_present for f in frames),
        ),
        trend=_flood_trend(frames) if asset.source.is_video else None,
        evidence=[EvidenceItem(image_path=path, frame_index=idx) for path, idx in _evidence_frames(frames)],
    )


def _evidence_frames(frames: list[FramePredictions]) -> list[tuple[str, int]]:
    """The first and last frame are shown to the human reviewer as evidence."""
    picks = [frames[0]] if len(frames) == 1 else [frames[0], frames[-1]]
    return [(f.image_path, f.frame_index) for f in picks]
