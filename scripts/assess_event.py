"""Print the severity and priority assessment for one or more Incident Event JSON files.

Examples (run from the repository root):
    python scripts/assess_event.py tests/scenarios/events/scenario_03_severe_flood_drone_video.json
    python scripts/assess_event.py tests/scenarios/events/*.json
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from dmac.assessment import assess  # noqa: E402
from dmac.events import load_event  # noqa: E402

if len(sys.argv) < 2:
    sys.exit(__doc__)

for file in sys.argv[1:]:
    print(assess(load_event(file)).explain())
    print("-" * 70)
