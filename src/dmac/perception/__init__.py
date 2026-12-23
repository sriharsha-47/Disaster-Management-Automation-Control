"""Perception (SEE): raw predictions from vision models. A stub stands in until real models exist."""

from .stub import SCENARIOS, make_stub_predictions
from .types import AssetPredictions, Box, Detection, FramePredictions

__all__ = ["AssetPredictions", "Box", "Detection", "FramePredictions", "SCENARIOS", "make_stub_predictions"]
