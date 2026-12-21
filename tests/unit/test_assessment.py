"""Tests for the severity and priority engine.

Three kinds of test:
1. The five sample scenarios give the levels we expect.
2. Each rule (override, escalation, de-escalation, review flag) works on its own.
3. Bad configuration is rejected.
"""

import copy
import json
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from dmac.assessment import Level, assess, level_from_score, load_config
from dmac.assessment.config import DEFAULT_CONFIG_PATH, SeverityConfig
from dmac.events import IncidentEvent

EVENTS_DIR = Path(__file__).resolve().parents[1] / "scenarios" / "events"


def _load(name: str) -> dict:
    return json.loads((EVENTS_DIR / name).read_text(encoding="utf-8"))


def _event(name: str, **changes) -> IncidentEvent:
    """Load a sample event, replace top-level sections, and validate it."""
    data = _load(name)
    data.update(changes)
    return IncidentEvent.model_validate(data)


@pytest.fixture(scope="module")
def cfg():
    return load_config()


# ----------------------- 1. the five sample scenarios ------------------------ #
EXPECTED = [
    # file,                                         severity,          priority,         review
    ("scenario_01_mild_flood_image.json",           Level.LOW,         Level.LOW,        False),
    ("scenario_02_moderate_flood_image.json",       Level.MODERATE,    Level.HIGH,       False),
    ("scenario_03_severe_flood_drone_video.json",   Level.HIGH,        Level.CRITICAL,   False),
    ("scenario_04_critical_flood_and_fire.json",    Level.CRITICAL,    Level.CRITICAL,   False),
    ("scenario_05_low_quality_night.json",          Level.LOW,         Level.MODERATE,   True),
]


@pytest.mark.parametrize("file,severity,priority,review", EXPECTED, ids=[e[0][:11] for e in EXPECTED])
def test_sample_scenarios(cfg, file, severity, priority, review):
    result = assess(_event(file), cfg)
    assert result.severity == severity
    assert result.priority == priority
    assert result.needs_careful_review == review


def test_scores_increase_with_the_scenarios(cfg):
    scores = [assess(_event(e[0]), cfg).score for e in EXPECTED[:4]]
    assert scores == sorted(scores)


def test_component_values_stay_between_0_and_1(cfg):
    for file, *_ in EXPECTED:
        for c in assess(_event(file), cfg).components:
            assert 0.0 <= c.value <= 1.0


def test_same_event_always_gives_the_same_answer(cfg):
    event = _event("scenario_03_severe_flood_drone_video.json")
    assert assess(event, cfg) == assess(event, cfg)


def test_exact_score_for_the_severe_flood(cfg):
    # Hand-checked: 100 x (0.35*0.85 + 0.25*0.279 + 0.20*0.95 + 0.20*0.70) = 69.7
    assert assess(_event("scenario_03_severe_flood_drone_video.json"), cfg).score == 69.7


# ----------------------------- score to level -------------------------------- #
@pytest.mark.parametrize(
    "score,level",
    [(0, Level.LOW), (24.9, Level.LOW), (25, Level.MODERATE), (49.9, Level.MODERATE),
     (50, Level.HIGH), (74.9, Level.HIGH), (75, Level.CRITICAL), (100, Level.CRITICAL)],
)
def test_thresholds(cfg, score, level):
    assert level_from_score(score, cfg.severity_thresholds) == level


# ----------------------------- component details ----------------------------- #
def test_more_people_in_danger_never_lowers_the_score(cfg):
    base = _load("scenario_02_moderate_flood_image.json")
    scores = []
    for in_zone in (0, 1, 3, 5):
        data = copy.deepcopy(base)
        data["people"] = {"total": 5, "in_hazard_zone": in_zone, "avg_confidence": 0.8}
        scores.append(assess(IncidentEvent.model_validate(data), cfg).score)
    assert scores == sorted(scores)


def test_no_buildings_means_only_roads_count_for_infrastructure(cfg):
    data = _load("scenario_01_mild_flood_image.json")
    data["buildings"] = {"total": 0}
    data["roads_bridges"] = {"blocked_fraction": 0.5, "bridges_affected": 0}
    result = assess(IncidentEvent.model_validate(data), cfg)
    infra = next(c for c in result.components if c.symbol == "I")
    assert infra.value == pytest.approx(0.5)


# ----------------------------- safety overrides ------------------------------ #
def test_fire_with_people_exposed_forces_at_least_high(cfg):
    data = _load("scenario_01_mild_flood_image.json")      # normally LOW
    data["people"] = {"total": 2, "in_hazard_zone": 1, "avg_confidence": 0.9}
    data["hazards"]["fire_present"] = True
    result = assess(IncidentEvent.model_validate(data), cfg)
    assert result.severity_from_score != Level.HIGH
    assert result.severity == Level.HIGH
    assert result.overrides_applied


def test_mass_exposure_forces_at_least_high(cfg):
    data = _load("scenario_01_mild_flood_image.json")
    data["people"] = {"total": 20, "in_hazard_zone": 15, "avg_confidence": 0.9}
    result = assess(IncidentEvent.model_validate(data), cfg)
    assert result.severity.rank >= Level.HIGH.rank


def test_override_never_lowers_a_critical_event(cfg):
    result = assess(_event("scenario_04_critical_flood_and_fire.json"), cfg)
    assert result.severity == Level.CRITICAL
    assert result.overrides_applied == []


# ----------------------------- priority rules -------------------------------- #
def test_priority_is_raised_at_most_two_steps(cfg):
    data = _load("scenario_01_mild_flood_image.json")       # LOW severity
    data["source"]["source_type"] = "drone_video"
    data["people"] = {"total": 2, "in_hazard_zone": 1, "avg_confidence": 0.9}
    data["roads_bridges"]["blocked_fraction"] = 0.5
    data["trend"] = {"direction": "worsening", "hazard_area_change_per_min": 0.05}
    result = assess(IncidentEvent.model_validate(data), cfg)   # three triggers fire
    assert result.priority.rank - result.severity.rank == 2


def test_priority_is_lowered_when_nobody_is_there_and_it_is_improving(cfg):
    data = _load("scenario_03_severe_flood_drone_video.json")
    data["people"] = {"total": 0, "in_hazard_zone": 0}
    data["roads_bridges"]["blocked_fraction"] = 0.2            # no "blocked access" trigger
    data["trend"] = {"direction": "improving", "hazard_area_change_per_min": -0.02}
    result = assess(IncidentEvent.model_validate(data), cfg)
    assert result.severity.rank >= Level.MODERATE.rank
    assert result.priority.rank == result.severity.rank - 1


def test_priority_never_goes_below_low(cfg):
    data = _load("scenario_01_mild_flood_image.json")
    data["source"]["source_type"] = "drone_video"
    data["people"] = {"total": 0, "in_hazard_zone": 0}
    data["trend"] = {"direction": "improving", "hazard_area_change_per_min": -0.02}
    assert assess(IncidentEvent.model_validate(data), cfg).priority == Level.LOW


# ----------------------------- review flags ---------------------------------- #
def test_review_flag_does_not_change_the_score(cfg):
    clean = _load("scenario_05_low_quality_night.json")
    clean["input_quality"] = {"score": 0.95, "issues": []}
    clean["people"]["avg_confidence"] = 0.9
    clean["disaster_type"]["confidence"] = 0.95
    flagged = assess(_event("scenario_05_low_quality_night.json"), cfg)
    unflagged = assess(IncidentEvent.model_validate(clean), cfg)
    assert flagged.needs_careful_review and not unflagged.needs_careful_review
    assert flagged.score == unflagged.score


def test_explain_mentions_every_component(cfg):
    text = assess(_event("scenario_03_severe_flood_drone_video.json"), cfg).explain()
    for word in ("Human impact", "Infrastructure damage", "Affected area", "Hazard level", "Priority"):
        assert word in text


# ----------------------------- config validation ----------------------------- #
def _config_dict() -> dict:
    return yaml.safe_load(DEFAULT_CONFIG_PATH.read_text(encoding="utf-8"))


def test_default_config_loads():
    assert isinstance(load_config(), SeverityConfig)


def test_weights_must_add_up_to_one():
    bad = _config_dict()
    bad["weights"]["human_impact"] = 0.9
    with pytest.raises(ValidationError, match="add up to 1.0"):
        SeverityConfig.model_validate(bad)


def test_thresholds_must_increase():
    bad = _config_dict()
    bad["severity_thresholds"]["MODERATE"] = 10
    with pytest.raises(ValidationError, match="increase"):
        SeverityConfig.model_validate(bad)


def test_unknown_priority_trigger_is_rejected():
    bad = _config_dict()
    bad["priority"]["escalate_if"].append("full_moon")
    with pytest.raises(ValidationError, match="full_moon"):
        SeverityConfig.model_validate(bad)


def test_typo_in_config_is_rejected():
    bad = _config_dict()
    bad["wieghts"] = bad.pop("weights")
    with pytest.raises(ValidationError):
        SeverityConfig.model_validate(bad)
