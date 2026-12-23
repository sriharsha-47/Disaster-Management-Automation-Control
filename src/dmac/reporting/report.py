"""Build the situation report from an IncidentEvent and its Assessment.

Every NUMBER in the report is copied from the event or the assessment. Nothing is estimated or
invented here. When an LLM writes the narrative later, it will still receive these numbers
as fixed facts, and `verify_report` will check they were not changed.
"""

from datetime import datetime, timezone

from pydantic import BaseModel

from dmac.assessment import Assessment, Level
from dmac.events import IncidentEvent, TrendDirection

STATUS = "DRAFT: AI-generated, pending human verification"

# PLACEHOLDER guidance. The knowledge base (retrieval with cited sources) will replace this.
_PLACEHOLDER_RESPONSE = {
    Level.LOW: ["Continue monitoring the area."],
    Level.MODERATE: ["Alert local responders.", "Continue monitoring and re-assess with new imagery."],
    Level.HIGH: ["Dispatch assessment teams.", "Prepare evacuation of high-risk areas."],
    Level.CRITICAL: [
        "Deploy rescue teams.",
        "Prioritise evacuation in high-risk areas.",
        "Restrict access to severely affected roads.",
    ],
}


class Report(BaseModel):
    report_id: str
    status: str
    generated_at: datetime
    event_id: str
    disaster_type: str
    location: str
    captured_at: str | None
    severity: Level
    priority: Level
    score: float
    key_figures: dict[str, str]
    observations: list[str]
    score_breakdown: list[str]
    priority_reasons: list[str]
    overrides: list[str]
    recommended_response: list[str]
    recommendation_source: str
    limitations: list[str]
    evidence: list[str]


# --------------------------------------------------------------------------- #
def _key_figures(event: IncidentEvent) -> dict[str, str]:
    damaged = event.buildings.total - event.buildings.damage.none
    return {
        "People detected": str(event.people.total),
        "People in hazard zone": str(event.people.in_hazard_zone),
        "Vehicles detected": str(event.vehicles.total),
        "Vehicles submerged or damaged": str(event.vehicles.submerged_or_damaged),
        "Buildings detected": str(event.buildings.total),
        "Buildings damaged": str(damaged),
        "Flooded area": f"{event.hazards.flood_area_fraction:.0%}",
        "Road area blocked": f"{event.roads_bridges.blocked_fraction:.0%}",
    }


def _observations(event: IncidentEvent) -> list[str]:
    out = []
    h, p, v, b, r = event.hazards, event.people, event.vehicles, event.buildings, event.roads_bridges
    if h.flood_area_fraction > 0:
        out.append(f"Flooding covers about {h.flood_area_fraction:.0%} of the scene.")
    out.append(f"{p.in_hazard_zone} of {p.total} detected people are inside the hazard zone." if p.total else "No people were detected.")
    if v.submerged_or_damaged:
        out.append(f"{v.submerged_or_damaged} of {v.total} vehicles are submerged or damaged.")
    damaged = b.total - b.damage.none
    if damaged:
        out.append(
            f"{damaged} of {b.total} buildings show damage "
            f"({b.damage.destroyed} destroyed, {b.damage.major} major, {b.damage.minor} minor)."
        )
    if r.blocked_fraction >= 0.01:
        out.append(f"About {r.blocked_fraction:.0%} of the visible road area is blocked or flooded.")
    if r.bridges_affected:
        out.append(f"{r.bridges_affected} bridge(s) appear affected.")
    for flag, text in [(h.fire_present, "Fire is present."), (h.smoke_present, "Smoke is present."),
                       (h.debris_present, "Debris is present."), (h.structural_damage_present, "Structural damage is visible.")]:
        if flag:
            out.append(text)
    if event.trend and event.trend.direction == TrendDirection.WORSENING and event.trend.hazard_area_change_per_min:
        out.append(f"The situation is worsening: the hazard area is growing by about "
                   f"{event.trend.hazard_area_change_per_min:.1%} of the scene per minute.")
    elif event.trend and event.trend.direction == TrendDirection.IMPROVING:
        out.append("The situation appears to be improving.")
    return out


def _limitations(event: IncidentEvent, assessment: Assessment) -> list[str]:
    out = ["This report was produced automatically and has not yet been verified by a human.",
           "Counts come from automated detection and may include missed or false detections."]
    if event.source.is_video:
        out.append("Video counts are unique tracked objects over the whole clip.")
    if event.hazards.fire_present:
        out.append("Fire coverage is not measured in this version, so the affected-area score counts flooding only.")
    if assessment.needs_careful_review:
        out.append("FLAGGED FOR CAREFUL REVIEW:")
        out += [f"  {reason}" for reason in assessment.review_reasons]
    return out


def build_report(event: IncidentEvent, assessment: Assessment, generated_at: datetime | None = None) -> Report:
    gps = event.source.gps
    return Report(
        report_id=f"RPT-{event.event_id}",
        status=STATUS,
        generated_at=generated_at or datetime.now(timezone.utc),
        event_id=event.event_id,
        disaster_type=event.disaster_type.label.value,
        location=f"{gps.latitude}, {gps.longitude} (GPS)" if gps else "Not available",
        captured_at=event.source.captured_at.isoformat() if event.source.captured_at else None,
        severity=assessment.severity,
        priority=assessment.priority,
        score=assessment.score,
        key_figures=_key_figures(event),
        observations=_observations(event),
        score_breakdown=[f"{c.symbol} {c.name}: {c.value:.2f} ({c.points} pts) - {c.detail}" for c in assessment.components],
        priority_reasons=assessment.priority_reasons,
        overrides=assessment.overrides_applied,
        recommended_response=_PLACEHOLDER_RESPONSE[assessment.priority],
        recommendation_source="PLACEHOLDER guidance. It will be replaced by knowledge-base retrieval with cited sources.",
        limitations=_limitations(event, assessment),
        evidence=[e.image_path for e in event.evidence],
    )


def to_markdown(report: Report) -> str:
    lines = [
        "# DISASTER SITUATION REPORT",
        "",
        f"> **Status:** {report.status}",
        "",
        f"- **Report ID:** {report.report_id}",
        f"- **Generated at:** {report.generated_at.isoformat(timespec='seconds')}",
        f"- **Disaster type:** {report.disaster_type}",
        f"- **Location:** {report.location}",
        f"- **Captured at:** {report.captured_at or 'Not available'}",
        f"- **Severity:** {report.severity.value} (score {report.score} / 100)",
        f"- **Priority:** {report.priority.value}",
        "",
        "## Key figures",
        "",
        "| Measure | Value |",
        "|---|---|",
        *[f"| {name} | {value} |" for name, value in report.key_figures.items()],
        "",
        "## Major observations",
        "",
        *[f"- {text}" for text in report.observations],
        "",
        "## Why this severity and priority",
        "",
        *[f"- {text}" for text in report.score_breakdown],
        *[f"- Safety override: {text}" for text in report.overrides],
        *[f"- Priority: {text}" for text in report.priority_reasons],
        "",
        "## Recommended response",
        "",
        f"*{report.recommendation_source}*",
        "",
        *[f"- {text}" for text in report.recommended_response],
        "",
        "## Confidence and limitations",
        "",
        *[f"- {text}" if not text.startswith("  ") else f"  - {text.strip()}" for text in report.limitations],
        "",
        "## Evidence",
        "",
        *[f"- {path}" for path in report.evidence],
        "",
    ]
    return "\n".join(lines)


def verify_report(markdown: str, event: IncidentEvent, assessment: Assessment) -> list[str]:
    """Check that the report still shows the true numbers. Returns a list of problems (empty = OK).

    This is the seed of the guardrail against a writer (human or LLM) altering facts.
    """
    expected_lines = [
        f"- **Severity:** {assessment.severity.value} (score {assessment.score} / 100)",
        f"- **Priority:** {assessment.priority.value}",
        f"| People detected | {event.people.total} |",
        f"| People in hazard zone | {event.people.in_hazard_zone} |",
        f"| Vehicles detected | {event.vehicles.total} |",
        f"| Vehicles submerged or damaged | {event.vehicles.submerged_or_damaged} |",
        f"| Buildings detected | {event.buildings.total} |",
    ]
    return [f"missing or changed: {line}" for line in expected_lines if line not in markdown]
