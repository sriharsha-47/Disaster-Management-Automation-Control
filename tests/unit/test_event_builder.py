"""Tests for the structured event layer: raw predictions in, a clean IncidentEvent out."""

import pytest

from dmac.events import TrendDirection
from dmac.events.builder import build_event
from dmac.events.schema import DisasterTypeInfo, InputQuality, Source
from dmac.perception.types import AssetPredictions, Box, Detection, FramePredictions

FLOODED_BOTTOM = Box(x1=0, y1=0.5, x2=1, y2=1)
IN_ZONE = Box(x1=0.4, y1=0.7, x2=0.5, y2=0.8)        # centre is in the bottom half
OUT_OF_ZONE = Box(x1=0.4, y1=0.1, x2=0.5, y2=0.2)    # centre is in the top half


def det(label="person", conf=0.9, box=IN_ZONE, track=None, **extra):
    return Detection(label=label, confidence=conf, box=box, track_id=track, **extra)


def frame(i, detections=(), flood=0.3, t=None, **extra):
    return FramePredictions(
        frame_index=i, time_s=i * 60.0 if t is None else t, image_path=f"f{i}.jpg",
        detections=list(detections), hazard_regions=[FLOODED_BOTTOM], flood_fraction=flood, **extra,
    )


def asset(frames, source_type="drone_video"):
    return AssetPredictions(
        event_id="test", source=Source(source_type=source_type, file_ref="x"),
        input_quality=InputQuality(score=0.9), disaster_type=DisasterTypeInfo(label="flood", confidence=0.9),
        frames=list(frames),
    )


# ------------------------------ images --------------------------------------- #
def test_weak_detections_are_dropped():
    event = build_event(asset([frame(0, [det(conf=0.9), det(conf=0.2)])], "image"))
    assert event.people.total == 1


def test_person_inside_hazard_region_counts_as_in_zone():
    event = build_event(asset([frame(0, [det(box=IN_ZONE), det(box=OUT_OF_ZONE)])], "image"))
    assert (event.people.total, event.people.in_hazard_zone) == (2, 1)


def test_image_has_no_trend():
    assert build_event(asset([frame(0)], "image")).trend is None


def test_empty_scene_is_a_valid_event():
    event = build_event(asset([frame(0, flood=0.0)], "image"))
    assert event.people.total == 0 and event.people.avg_confidence is None


# ------------------------------ video counting ------------------------------- #
def test_one_tracked_person_is_counted_once_not_once_per_frame():
    frames = [frame(i, [det(track=7)]) for i in range(6)]
    assert build_event(asset(frames)).people.total == 1


def test_short_flicker_is_dropped_unless_the_minimum_is_lowered():
    frames = [frame(i, [det(track=1), det(track=2)] if i < 2 else [det(track=1)]) for i in range(6)]
    assert build_event(asset(frames), min_track_frames=5).people.total == 1
    assert build_event(asset(frames), min_track_frames=2).people.total == 2


def test_track_is_in_zone_only_if_inside_for_most_of_its_frames():
    def make(inside_frames):
        return [frame(i, [det(box=IN_ZONE if i < inside_frames else OUT_OF_ZONE, track=1)]) for i in range(5)]
    assert build_event(asset(make(2))).people.in_hazard_zone == 0     # 2 of 5 frames
    assert build_event(asset(make(3))).people.in_hazard_zone == 1     # 3 of 5 frames


def test_building_uses_the_worst_damage_seen():
    levels = ["none", "minor", "major", "minor", "none"]
    frames = [frame(i, [det("building", track=1, damage=level)]) for i, level in enumerate(levels)]
    damage = build_event(asset(frames)).buildings.damage
    assert (damage.major, damage.none, damage.minor) == (1, 0, 0)


def test_vehicle_and_bridge_counts():
    frames = [frame(i, [det("vehicle", track=1, damaged=True), det("emergency_vehicle", track=2),
                        det("bridge", track=3, damaged=True)]) for i in range(5)]
    event = build_event(asset(frames))
    assert (event.vehicles.total, event.vehicles.submerged_or_damaged, event.vehicles.emergency_vehicles) == (2, 1, 1)
    assert event.roads_bridges.bridges_affected == 1


# ------------------------------ hazards and trend ---------------------------- #
def test_flood_fraction_is_the_median_so_one_odd_frame_cannot_swing_it():
    frames = [frame(i, flood=value) for i, value in enumerate([0.30, 0.31, 0.95, 0.29, 0.30])]
    assert build_event(asset(frames)).hazards.flood_area_fraction == pytest.approx(0.30)


def test_hazard_flags_are_true_if_seen_in_any_frame():
    frames = [frame(0), frame(1, fire_present=True), frame(2)]
    assert build_event(asset(frames)).hazards.fire_present is True


@pytest.mark.parametrize(
    "series,direction",
    [([0.2, 0.3, 0.4, 0.5], TrendDirection.WORSENING),
     ([0.5, 0.4, 0.3, 0.2], TrendDirection.IMPROVING),
     ([0.3, 0.3, 0.3, 0.3], TrendDirection.STABLE)],
)
def test_trend_direction(series, direction):
    event = build_event(asset([frame(i, flood=v) for i, v in enumerate(series)]))
    assert event.trend.direction == direction


def test_trend_slope_is_per_minute():
    # +0.04 per minute (one frame per 60 s)
    event = build_event(asset([frame(i, flood=0.28 + 0.04 * i) for i in range(6)]))
    assert event.trend.hazard_area_change_per_min == pytest.approx(0.04, abs=1e-3)


def test_single_frame_video_has_unknown_trend():
    assert build_event(asset([frame(0)])).trend.direction == TrendDirection.UNKNOWN


def test_evidence_is_first_and_last_frame():
    event = build_event(asset([frame(i) for i in range(4)]))
    assert [e.image_path for e in event.evidence] == ["f0.jpg", "f3.jpg"]
