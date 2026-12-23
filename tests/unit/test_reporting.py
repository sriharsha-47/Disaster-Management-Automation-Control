"""Tests for the situation report and its consistency check."""

from datetime import datetime, timezone

from dmac.perception import make_stub_predictions
from dmac.pipeline import run_pipeline
from dmac.reporting import Report, verify_report

FIXED_TIME = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)


def run(name):
    return run_pipeline(make_stub_predictions(name), generated_at=FIXED_TIME)


def test_report_has_all_sections_and_a_draft_status():
    md = run("severe_video").markdown
    for heading in ("# DISASTER SITUATION REPORT", "## Key figures", "## Major observations",
                    "## Why this severity and priority", "## Recommended response",
                    "## Confidence and limitations", "## Evidence"):
        assert heading in md
    assert "pending human verification" in md


def test_recommendations_are_clearly_labelled_as_placeholder():
    assert "PLACEHOLDER" in run("critical").markdown


def test_every_key_figure_comes_from_the_event():
    result = run("severe_video")
    figures = result.report.key_figures
    assert figures["People detected"] == str(result.event.people.total)
    assert figures["Vehicles detected"] == str(result.event.vehicles.total)
    assert figures["Flooded area"] == "38%"


def test_missing_gps_is_stated_not_invented():
    assert run("night").report.location == "Not available"


def test_low_quality_report_is_flagged_for_careful_review():
    md = run("night").markdown
    assert "FLAGGED FOR CAREFUL REVIEW" in md
    assert "input quality" in md


def test_fire_report_states_the_fire_coverage_limitation():
    assert "Fire coverage is not measured" in run("critical").markdown


def test_priority_reasons_are_shown():
    assert "raised from HIGH to CRITICAL" in run("severe_video").markdown


def test_verify_report_catches_a_changed_number():
    result = run("severe_video")
    tampered = result.markdown.replace("| People detected | 12 |", "| People detected | 99 |")
    problems = verify_report(tampered, result.event, result.assessment)
    assert problems and "People detected" in problems[0]


def test_verify_report_catches_a_changed_severity():
    result = run("severe_video")
    tampered = result.markdown.replace("**Severity:** HIGH", "**Severity:** LOW")
    assert verify_report(tampered, result.event, result.assessment)


def test_report_json_round_trip():
    report = run("moderate").report
    assert Report.model_validate_json(report.model_dump_json()) == report
