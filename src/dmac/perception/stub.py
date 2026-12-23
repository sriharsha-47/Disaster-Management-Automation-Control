"""FAKE vision models, used to run the whole pipeline before any real model exists.

The stub produces raw predictions shaped exactly like real ones, including realistic mess:
weak "ghost" detections and objects that flicker in for only a couple of frames. The
builder has to clean these up, just as it will with real model output.

Five scenarios match the five sample events in tests/scenarios/events/.
When real models arrive, they replace this file. Nothing else changes.
"""

import random
from datetime import datetime

from dmac.events.schema import DisasterTypeInfo, GPS, InputQuality, Source
from dmac.perception.types import AssetPredictions, Box, Detection, FramePredictions

HAZARD_REGION = Box(x1=0.0, y1=0.5, x2=1.0, y2=1.0)     # the bottom half of the frame is flooded
VIDEO_FRAMES = 6                                         # one frame per minute for 5 minutes
FRAME_GAP_S = 60

# Each scenario describes WHAT the fake models should "see".
SPECS = {
    "mild": dict(
        event_id="scn01-mild-flood", source_type="image", file_ref="samples/scn01_street_light_waterlogging.jpg",
        captured_at="2026-11-03T10:15:00+05:30", gps=(20.59, 78.96), altitude=None,
        quality=(0.91, []), disaster=("flood", 0.94),
        people=(2, 0, 0.88), vehicles=(1, 0, 0), buildings=dict(none=12), bridges=0,
        flood=[0.05], blocked=0.05, flags={}, seed=1,
    ),
    "moderate": dict(
        event_id="scn02-moderate-flood", source_type="image", file_ref="samples/scn02_residential_flooding.jpg",
        captured_at="2026-11-04T08:40:00+05:30", gps=(20.6, 78.97), altitude=60.0,
        quality=(0.84, []), disaster=("flood", 0.92),
        people=(5, 1, 0.8), vehicles=(4, 1, 0), buildings=dict(none=14, minor=4, major=2), bridges=0,
        flood=[0.22], blocked=0.25, flags={}, seed=2,
    ),
    "severe_video": dict(
        event_id="scn03-severe-flood-video", source_type="drone_video", file_ref="samples/scn03_city_flood_drone.mp4",
        captured_at="2026-11-05T14:05:00+05:30", gps=(20.61, 78.99), altitude=80.0,
        quality=(0.78, []), disaster=("flood", 0.96),
        people=(12, 7, 0.74), vehicles=(7, 3, 0), buildings=dict(none=20, minor=6, major=3, destroyed=1), bridges=0,
        flood=[0.28, 0.32, 0.36, 0.40, 0.44, 0.48],              # growing 0.04 per minute
        blocked=0.45, flags=dict(debris_present=True, structural_damage_present=True), seed=3,
    ),
    "critical": dict(
        event_id="scn04-critical-flood-fire", source_type="drone_video", file_ref="samples/scn04_flood_with_fire.mp4",
        captured_at="2026-11-06T19:30:00+05:30", gps=(20.58, 78.95), altitude=100.0,
        quality=(0.7, ["smoke"]), disaster=("flood", 0.89),
        people=(30, 22, 0.69), vehicles=(15, 9, 2), buildings=dict(none=15, minor=10, major=12, destroyed=8), bridges=2,
        flood=[0.445, 0.515, 0.585, 0.655, 0.725, 0.795],        # growing 0.07 per minute
        blocked=0.8,
        flags=dict(fire_present=True, smoke_present=True, debris_present=True, structural_damage_present=True), seed=4,
    ),
    "night": dict(
        event_id="scn05-night-rain-low-quality", source_type="cctv_video", file_ref="samples/scn05_cctv_night_rain.mp4",
        captured_at="2026-11-07T02:10:00+05:30", gps=None, altitude=None,
        quality=(0.25, ["low_light", "rain", "blur"]), disaster=("flood", 0.55),
        people=(3, 1, 0.38), vehicles=(2, 0, 0), buildings=dict(none=8), bridges=0,
        flood=[0.15] * 6, blocked=0.2, flags={}, seed=5,
    ),
}
SCENARIOS = tuple(SPECS)


def _clamp(v: float) -> float:
    return max(0.0, min(1.0, v))


def _box(cx: float, cy: float, w: float, h: float) -> Box:
    return Box(x1=_clamp(cx - w / 2), y1=_clamp(cy - h / 2), x2=_clamp(cx + w / 2), y2=_clamp(cy + h / 2))


def make_stub_predictions(name: str) -> AssetPredictions:
    """Return fake raw predictions for one scenario. The same name always gives the same result."""
    spec = SPECS[name]
    rng = random.Random(spec["seed"])
    is_video = spec["source_type"] != "image"
    n_frames = VIDEO_FRAMES if is_video else 1
    all_frames = set(range(n_frames))

    items = []                 # every object the fake models will "see"
    next_id = [1]

    def add(label, conf, in_zone, size, frames=None, **extra):
        cy = rng.uniform(0.6, 0.92) if in_zone else rng.uniform(0.08, 0.42)
        items.append(dict(label=label, conf=conf, cx=rng.uniform(0.08, 0.92), cy=cy, size=size,
                          track_id=next_id[0] if is_video else None,
                          frames=all_frames if frames is None else frames, **extra))
        next_id[0] += 1

    total, in_zone, p_conf = spec["people"]
    for i in range(total):
        add("person", p_conf, i < in_zone, (0.03, 0.08))

    total, damaged, emergency = spec["vehicles"]
    for i in range(total):
        label = "emergency_vehicle" if damaged <= i < damaged + emergency else "vehicle"
        add(label, 0.85, i < damaged, (0.08, 0.05), damaged=i < damaged)

    for level, count in spec["buildings"].items():
        for _ in range(count):
            add("building", 0.85, False, (0.10, 0.10), damage=level)
    for _ in range(spec["bridges"]):
        add("bridge", 0.85, True, (0.20, 0.04), damaged=True)

    # Realistic mess that the event builder must clean up
    if is_video:
        add("person", 0.25, True, (0.03, 0.08), frames={1, 2})      # ghost: weak AND short-lived
        add("person", 0.25, False, (0.03, 0.08), frames={3, 4})     # ghost
        add("person", 0.60, True, (0.03, 0.08), frames={2, 3})      # flicker: confident but only 2 frames
    else:
        add("person", 0.20, False, (0.03, 0.08))                    # ghost: very low confidence

    frames = []
    for f in range(n_frames):
        detections = []
        for it in items:
            if f not in it["frames"]:
                continue
            cx = _clamp(it["cx"] + rng.uniform(-0.02, 0.02))
            cy = _clamp(it["cy"] + rng.uniform(-0.02, 0.02))
            detections.append(Detection(
                label=it["label"], confidence=it["conf"], box=_box(cx, cy, *it["size"]),
                track_id=it["track_id"], damage=it.get("damage"), damaged=it.get("damaged", False)))
        flood = spec["flood"][f]
        frames.append(FramePredictions(
            frame_index=f * 30, time_s=f * FRAME_GAP_S, image_path=f"frames/{spec['event_id']}_f{f:04d}.jpg",
            detections=detections, hazard_regions=[HAZARD_REGION] if flood > 0 else [],
            flood_fraction=flood, road_blocked_fraction=spec["blocked"], **spec["flags"]))

    lat_lon = spec["gps"]
    return AssetPredictions(
        event_id=spec["event_id"],
        source=Source(source_type=spec["source_type"], file_ref=spec["file_ref"],
                      captured_at=datetime.fromisoformat(spec["captured_at"]),
                      gps=GPS(latitude=lat_lon[0], longitude=lat_lon[1]) if lat_lon else None,
                      altitude_m=spec["altitude"]),
        input_quality=InputQuality(score=spec["quality"][0], issues=spec["quality"][1]),
        disaster_type=DisasterTypeInfo(label=spec["disaster"][0], confidence=spec["disaster"][1]),
        frames=frames,
    )
