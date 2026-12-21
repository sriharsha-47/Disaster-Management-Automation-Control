"""The four parts of the severity score. Each function returns (value between 0 and 1, plain-language detail).

These are plain functions of the event and the config, with no hidden state, so they are
easy to read, test and explain.
"""

from dmac.events import IncidentEvent

from .config import SeverityConfig


def human_impact(event: IncidentEvent, cfg: SeverityConfig) -> tuple[float, str]:
    """H: people in danger count fully, other people count a little."""
    in_zone = event.people.in_hazard_zone
    others = event.people.total - in_zone
    ref = cfg.reference_values
    value = min(1.0, (in_zone + ref.other_people_weight * others) / ref.people_reference_count)
    detail = f"{in_zone} in hazard zone, {others} others (counted x{ref.other_people_weight}), reference {ref.people_reference_count:g}"
    return value, detail


def infrastructure_damage(event: IncidentEvent, cfg: SeverityConfig) -> tuple[float, str]:
    """I: damaged buildings plus blocked roads and affected bridges."""
    infra = cfg.infrastructure
    roads = event.roads_bridges
    road_part = min(1.0, roads.blocked_fraction + infra.bridge_bonus_each * roads.bridges_affected)

    total = event.buildings.total
    if total == 0:
        # No buildings visible, so only the road part can say anything.
        return road_part, f"no buildings detected; roads {road_part:.2f} ({roads.blocked_fraction:.0%} blocked, {roads.bridges_affected} bridges)"

    w = cfg.building_damage_weights
    d = event.buildings.damage
    building_index = (w.none * d.none + w.minor * d.minor + w.major * d.major + w.destroyed * d.destroyed) / total
    value = infra.building_weight * building_index + infra.road_weight * road_part
    detail = (
        f"building damage index {building_index:.2f} ({total} buildings), "
        f"roads {road_part:.2f} ({roads.blocked_fraction:.0%} blocked, {roads.bridges_affected} bridges)"
    )
    return value, detail


def affected_area(event: IncidentEvent, cfg: SeverityConfig) -> tuple[float, str]:
    """A: how much of the scene is covered by the hazard.

    Today only flood coverage is measured. Fire coverage would need a new schema field.
    """
    fraction = event.hazards.flood_area_fraction
    ref = cfg.reference_values.area_reference_fraction
    value = min(1.0, fraction / ref)
    return value, f"{fraction:.0%} of the scene flooded, reference {ref:.0%}"


def hazard_level(event: IncidentEvent, cfg: SeverityConfig) -> tuple[float, str]:
    """Z: how dangerous the hazards present are, from a points table in the config."""
    points = cfg.hazard_level
    h = event.hazards
    present = []
    value = 0.0
    if h.flood_area_fraction > 0:
        value += points.flood_presence
        present.append("flood")
    if h.fire_present:
        value += points.fire
        present.append("fire")
    if h.smoke_present:
        value += points.smoke
        present.append("smoke")
    if h.debris_present:
        value += points.debris
        present.append("debris")
    if h.structural_damage_present:
        value += points.structural_damage
        present.append("structural damage")
    value = min(1.0, value)
    detail = ", ".join(present) if present else "no hazards detected"
    return value, detail
