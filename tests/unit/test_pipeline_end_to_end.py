"""End-to-end tests: fake perception -> event -> assessment -> report.

The stub scenarios are built to match the five hand-made sample events, so the full pipeline must
reproduce the same scores. If it does, the builder cleaned the noisy fake detections correctly.
"""

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from dmac.assessment import Level, assess
from dmac.events import load_event
from dmac.perception import SCENARIOS, make_stub_predictions
from dmac.pipeline import run_pipeline

EVENTS_DIR = Path(__file__).resolve().parents[1] / "scenarios" / "events"
SAMPLE_FILE = {
    "mild": "scenario_01_mild_flood_image.json",
    "moderate": "scenario_02_moderate_flood_image.json",
    "severe_video": "scenario_03_severe_flood_drone_video.json",
    "critical": "scenario_04_critical_flood_and_fire.json",
    "night": "scenario_05_low_quality_night.json",
}
EXPECTED = {   # severity, priority, flagged for careful review
    "mild": (Level.LOW, Level.LOW, False),
    "moderate": (Level.MODERATE, Level.HIGH, False),
    "severe_video": (Level.HIGH, Level.CRITICAL, False),
    "critical": (Level.CRITICAL, Level.CRITICAL, False),
    "night": (Level.LOW, Level.MODERATE, True),
}
FIXED_TIME = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)


def run(name):
    return run_pipeline(make_stub_predictions(name), generated_at=FIXED_TIME)


def test_all_scenarios_are_covered():
    assert set(SCENARIOS) == set(EXPECTED) == set(SAMPLE_FILE)


@pytest.mark.parametrize("name", SCENARIOS)
def test_expected_levels(name):
    result = run(name)
    severity, priority, review = EXPECTED[name]
    assert (result.assessment.severity, result.assessment.priority, result.assessment.needs_careful_review) == (
        severity, priority, review)


@pytest.mark.parametrize("name", SCENARIOS)
def test_pipeline_reproduces_the_hand_made_sample(name):
    built = run(name).event
    sample = load_event(EVENTS_DIR / SAMPLE_FILE[name])
    assert built.people.total == sample.people.total
    assert built.people.in_hazard_zone == sample.people.in_hazard_zone
    assert built.vehicles == sample.vehicles
    assert built.buildings == sample.buildings
    assert built.hazards == sample.hazards
    assert built.roads_bridges == sample.roads_bridges
    assert run(name).assessment.score == assess(sample).score


@pytest.mark.parametrize("name", SCENARIOS)
def test_report_passes_the_consistency_check(name):
    assert run(name).problems == []


def test_the_builder_really_cleans_noisy_raw_detections():
    asset = make_stub_predictions("severe_video")
    raw_person_detections = sum(1 for f in asset.frames for d in f.detections if d.label == "person")
    event = run_pipeline(asset).event
    assert raw_person_detections > 50          # many raw detections ...
    assert event.people.total == 12            # ... but only 12 real people


def test_trend_is_worked_out_from_the_frames():
    assert run("severe_video").event.trend.direction.value == "worsening"
    assert run("night").event.trend.direction.value == "stable"
    assert run("mild").event.trend is None


def test_stub_is_deterministic():
    assert make_stub_predictions("critical") == make_stub_predictions("critical")
    assert run("critical").markdown == run("critical").markdown
