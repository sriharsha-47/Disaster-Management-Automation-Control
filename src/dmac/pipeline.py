"""The whole pipeline in one place.

    raw predictions --> IncidentEvent --> Assessment --> Report (+ safety check)

Perception comes from outside (a stub today, real models later). Everything after it is real code.
"""

from dataclasses import dataclass
from datetime import datetime

from dmac.assessment import Assessment, assess
from dmac.events import IncidentEvent
from dmac.events.builder import build_event
from dmac.perception.types import AssetPredictions
from dmac.reporting import Report, build_report, to_markdown, verify_report


@dataclass
class PipelineResult:
    event: IncidentEvent
    assessment: Assessment
    report: Report
    markdown: str
    problems: list[str]          # empty when the report passes the consistency check


def run_pipeline(
    asset: AssetPredictions,
    *,
    min_confidence: float = 0.35,
    min_track_frames: int = 5,
    generated_at: datetime | None = None,
) -> PipelineResult:
    event = build_event(asset, min_confidence=min_confidence, min_track_frames=min_track_frames)
    assessment = assess(event)
    report = build_report(event, assessment, generated_at)
    markdown = to_markdown(report)
    return PipelineResult(event, assessment, report, markdown, verify_report(markdown, event, assessment))
