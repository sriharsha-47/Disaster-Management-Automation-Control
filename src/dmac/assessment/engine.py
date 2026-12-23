"""The severity and priority engine.

    IncidentEvent  --->  4 component values  --->  score 0-100  --->  severity level
                                                                          |
                         urgency triggers  ---------------------------> priority level

Everything here is ordinary code with no LLM. The same event always gives the same answer,
and every number can be explained. That is the whole point of this module.
"""

from dmac.events import IncidentEvent, TrendDirection

from .components import affected_area, hazard_level, human_impact, infrastructure_damage
from .config import SeverityConfig, load_config
from .levels import Level, level_from_score
from .models import Assessment, ComponentScore


# --------------------------------------------------------------------------- #
# Step 1: the 0-100 score
# --------------------------------------------------------------------------- #
def _score_components(event: IncidentEvent, cfg: SeverityConfig) -> list[ComponentScore]:
    w = cfg.weights
    specs = [
        ("Human impact", "H", human_impact, w.human_impact),
        ("Infrastructure damage", "I", infrastructure_damage, w.infrastructure_damage),
        ("Affected area", "A", affected_area, w.affected_area),
        ("Hazard level", "Z", hazard_level, w.hazard_level),
    ]
    parts = []
    for name, symbol, function, weight in specs:
        value, detail = function(event, cfg)
        parts.append(
            ComponentScore(name=name, symbol=symbol, value=round(value, 3), weight=weight, points=100 * weight * value, detail=detail)
        )
    return parts


# --------------------------------------------------------------------------- #
# Step 2: safety overrides (severity floors)
# --------------------------------------------------------------------------- #
def _apply_overrides(event: IncidentEvent, level: Level, cfg: SeverityConfig) -> tuple[Level, list[str]]:
    notes = []
    in_zone = event.people.in_hazard_zone

    rules = [
        (
            event.hazards.fire_present and in_zone > 0,
            f"fire present and people in the hazard zone ({in_zone}) -> at least HIGH",
        ),
        (
            in_zone >= cfg.overrides.mass_exposure_people,
            f"{in_zone} people in the hazard zone (limit {cfg.overrides.mass_exposure_people}) -> at least HIGH",
        ),
    ]
    for applies, message in rules:
        if applies and level.rank < Level.HIGH.rank:
            level = Level.HIGH
            notes.append(message)
    return level, notes


# --------------------------------------------------------------------------- #
# Step 3: priority = severity moved up or down by urgency triggers
# --------------------------------------------------------------------------- #
def _escalation_triggers(event: IncidentEvent, cfg: SeverityConfig) -> dict[str, bool]:
    return {
        "people_in_hazard_zone": event.people.in_hazard_zone > 0,
        "worsening_trend": event.trend is not None and event.trend.direction == TrendDirection.WORSENING,
        "access_routes_blocked": event.roads_bridges.blocked_fraction >= cfg.priority.access_blocked_threshold,
    }


def _deescalation_conditions(event: IncidentEvent) -> dict[str, bool]:
    return {
        "no_people_detected": event.people.total == 0,
        "improving_trend": event.trend is not None and event.trend.direction == TrendDirection.IMPROVING,
    }


_TRIGGER_TEXT = {
    "people_in_hazard_zone": "people are in the hazard zone",
    "worsening_trend": "the situation is worsening",
    "access_routes_blocked": "access routes are blocked",
}


def _decide_priority(event: IncidentEvent, severity: Level, cfg: SeverityConfig) -> tuple[Level, list[str]]:
    pcfg = cfg.priority
    triggers = _escalation_triggers(event, cfg)
    fired = [name for name in pcfg.escalate_if if triggers[name]]

    if fired:
        steps = min(len(fired), pcfg.max_escalation_steps)
        priority = Level.from_rank(severity.rank + steps)
        why = "; ".join(_TRIGGER_TEXT[n] for n in fired)
        if priority == severity:
            reasons = [f"already {severity.value}, the highest level. Urgency triggers: {why}"]
        else:
            reasons = [f"raised from {severity.value} to {priority.value}: {why}"]
        # Only mention the limit when it is really what held the priority back.
        if priority.rank - severity.rank == pcfg.max_escalation_steps and len(fired) > pcfg.max_escalation_steps:
            reasons.append(f"(a priority is raised at most {pcfg.max_escalation_steps} steps)")
        return priority, reasons

    # Lower the priority only when nothing urgent applies AND every calm condition is true.
    calm = _deescalation_conditions(event)
    if pcfg.deescalate_if_all and all(calm[name] for name in pcfg.deescalate_if_all):
        return Level.from_rank(severity.rank - 1), ["lowered 1 step: no people detected and the situation is improving"]

    return severity, ["same as severity: no urgency triggers apply"]


# --------------------------------------------------------------------------- #
# Step 4: should a human look extra carefully? (does NOT change the score)
# --------------------------------------------------------------------------- #
def _review_flags(event: IncidentEvent, cfg: SeverityConfig) -> list[str]:
    rcfg = cfg.review
    reasons = []
    quality = event.input_quality
    if quality.score < rcfg.min_input_quality:
        issues = ", ".join(i.value for i in quality.issues) or "none listed"
        reasons.append(f"input quality {quality.score:.2f} is below {rcfg.min_input_quality:.2f} (issues: {issues})")
    conf = event.people.avg_confidence
    if conf is not None and conf < rcfg.min_people_confidence:
        reasons.append(f"people detection confidence {conf:.2f} is below {rcfg.min_people_confidence:.2f}")
    if event.disaster_type.confidence < rcfg.min_disaster_confidence:
        reasons.append(
            f"disaster type confidence {event.disaster_type.confidence:.2f} is below {rcfg.min_disaster_confidence:.2f}"
        )
    return reasons


# --------------------------------------------------------------------------- #
# The public function
# --------------------------------------------------------------------------- #
def assess(event: IncidentEvent, config: SeverityConfig | None = None) -> Assessment:
    """Turn an IncidentEvent into severity, priority and a full explanation."""
    cfg = config or load_config()

    components = _score_components(event, cfg)
    score = round(sum(c.points for c in components), 1)
    severity_from_score = level_from_score(score, cfg.severity_thresholds)
    severity, overrides = _apply_overrides(event, severity_from_score, cfg)
    priority, priority_reasons = _decide_priority(event, severity, cfg)
    review_reasons = _review_flags(event, cfg)

    # Show points rounded for readability (the score above used the exact values).
    for c in components:
        c.points = round(c.points, 1)

    return Assessment(
        event_id=event.event_id,
        score=score,
        severity_from_score=severity_from_score,
        severity=severity,
        overrides_applied=overrides,
        priority=priority,
        priority_reasons=priority_reasons,
        components=components,
        needs_careful_review=bool(review_reasons),
        review_reasons=review_reasons,
    )
