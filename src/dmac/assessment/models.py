"""The result of an assessment. Everything the report needs, plus the reasons behind it."""

from pydantic import BaseModel

from .levels import Level


class ComponentScore(BaseModel):
    """One of the four parts of the severity score."""

    name: str
    symbol: str          # H, I, A or Z
    value: float         # 0 to 1
    weight: float        # how much it counts
    points: float        # contribution to the 0-100 score = 100 x weight x value
    detail: str          # a plain-language reason for this value


class Assessment(BaseModel):
    event_id: str
    score: float                         # 0-100
    severity_from_score: Level           # level the numbers alone give
    severity: Level                      # after safety overrides
    overrides_applied: list[str]
    priority: Level
    priority_reasons: list[str]
    components: list[ComponentScore]
    needs_careful_review: bool
    review_reasons: list[str]

    def explain(self) -> str:
        """A readable breakdown. The report uses this so every number can be traced."""
        lines = [f"Event: {self.event_id}", f"Severity score: {self.score} / 100  ->  {self.severity_from_score.value}"]
        for c in self.components:
            lines.append(
                f"  {c.symbol} {c.name:<22} {c.value:.3f} x weight {c.weight:.2f} = {c.points:5.1f} pts   ({c.detail})"
            )
        if self.overrides_applied:
            lines.append("Safety overrides:")
            lines += [f"  - {text}" for text in self.overrides_applied]
        lines.append(f"Final severity: {self.severity.value}")
        lines.append(f"Priority: {self.priority.value}")
        lines += [f"  - {text}" for text in self.priority_reasons]
        if self.needs_careful_review:
            lines.append("Needs careful human review:")
            lines += [f"  - {text}" for text in self.review_reasons]
        else:
            lines.append("Careful review: not flagged")
        return "\n".join(lines)
