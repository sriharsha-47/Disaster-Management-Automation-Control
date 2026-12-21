"""The four levels used for both severity and priority, and the score-to-level rule."""

from enum import Enum


class Level(str, Enum):
    LOW = "LOW"
    MODERATE = "MODERATE"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"

    @property
    def rank(self) -> int:
        """0 for LOW ... 3 for CRITICAL. Handy for comparing and for moving up or down."""
        return _ORDER.index(self)

    @classmethod
    def from_rank(cls, rank: int) -> "Level":
        """Turn a number back into a level, never going below LOW or above CRITICAL."""
        return _ORDER[max(0, min(rank, len(_ORDER) - 1))]


_ORDER = [Level.LOW, Level.MODERATE, Level.HIGH, Level.CRITICAL]


def level_from_score(score: float, thresholds) -> Level:
    """Map a 0-100 score to a level. A score BELOW a threshold belongs to that level."""
    if score < thresholds.LOW:
        return Level.LOW
    if score < thresholds.MODERATE:
        return Level.MODERATE
    if score < thresholds.HIGH:
        return Level.HIGH
    return Level.CRITICAL
