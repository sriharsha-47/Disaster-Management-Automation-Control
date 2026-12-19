"""Tests for the Incident Event schema.

Idea: a good schema accepts every VALID event and rejects every IMPOSSIBLE one.
"""

import copy
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from dmac.events import SCHEMA_VERSION, IncidentEvent, load_event

EVENTS_DIR = Path(__file__).resolve().parents[1] / "scenarios" / "events"
SAMPLE_FILES = sorted(EVENTS_DIR.glob("*.json"))


@pytest.fixture
def valid_image_event() -> dict:
    """A valid event (as a plain dict) that tests can modify to break one rule at a time."""
    return json.loads((EVENTS_DIR / "scenario_01_mild_flood_image.json").read_text(encoding="utf-8"))


# ----------------------------- valid data ----------------------------------- #
def test_sample_files_exist():
    assert len(SAMPLE_FILES) >= 5


@pytest.mark.parametrize("path", SAMPLE_FILES, ids=lambda p: p.stem)
def test_every_sample_event_is_valid(path):
    event = load_event(path)
    assert event.schema_version == SCHEMA_VERSION


def test_round_trip_json_keeps_the_same_event(valid_image_event):
    event = IncidentEvent.model_validate(valid_image_event)
    again = IncidentEvent.model_validate_json(event.model_dump_json())
    assert again == event


def test_defaults_fill_optional_sections(valid_image_event):
    del valid_image_event["roads_bridges"]
    del valid_image_event["hazards"]
    event = IncidentEvent.model_validate(valid_image_event)
    assert event.roads_bridges.blocked_fraction == 0.0
    assert event.hazards.fire_present is False


# --------------------------- impossible data -------------------------------- #
def _expect_error(data: dict, message_part: str):
    with pytest.raises(ValidationError) as info:
        IncidentEvent.model_validate(data)
    assert message_part in str(info.value)


def test_people_in_zone_cannot_exceed_total(valid_image_event):
    valid_image_event["people"] = {"total": 5, "in_hazard_zone": 9}
    _expect_error(valid_image_event, "in_hazard_zone")


def test_vehicle_subset_cannot_exceed_total(valid_image_event):
    valid_image_event["vehicles"] = {"total": 2, "submerged_or_damaged": 3}
    _expect_error(valid_image_event, "submerged_or_damaged")


def test_building_damage_counts_must_add_up(valid_image_event):
    valid_image_event["buildings"] = {"total": 10, "damage": {"none": 4, "minor": 2}}
    _expect_error(valid_image_event, "add up")


def test_fraction_must_be_between_0_and_1(valid_image_event):
    valid_image_event["hazards"]["flood_area_fraction"] = 1.2
    _expect_error(valid_image_event, "flood_area_fraction")


def test_confidence_must_be_between_0_and_1(valid_image_event):
    valid_image_event["disaster_type"]["confidence"] = -0.1
    _expect_error(valid_image_event, "confidence")


def test_negative_counts_are_rejected(valid_image_event):
    valid_image_event["people"]["total"] = -1
    _expect_error(valid_image_event, "total")


def test_typo_in_field_name_is_rejected(valid_image_event):
    valid_image_event["peple"] = valid_image_event.pop("people")
    _expect_error(valid_image_event, "peple")


def test_unknown_disaster_label_is_rejected(valid_image_event):
    valid_image_event["disaster_type"]["label"] = "zombie_apocalypse"
    _expect_error(valid_image_event, "label")


def test_trend_not_allowed_for_a_single_image(valid_image_event):
    valid_image_event["trend"] = {"direction": "worsening", "hazard_area_change_per_min": 0.1}
    _expect_error(valid_image_event, "trend")


def test_wrong_schema_version_is_rejected(valid_image_event):
    bad = copy.deepcopy(valid_image_event)
    bad["schema_version"] = "9.9"
    _expect_error(bad, "schema_version")


def test_gps_out_of_range_is_rejected(valid_image_event):
    valid_image_event["source"]["gps"] = {"latitude": 123.0, "longitude": 0.0}
    _expect_error(valid_image_event, "latitude")
