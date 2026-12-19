"""Write the Incident Event JSON Schema to docs/event_schema.json.

Run from the repository root:   python scripts/export_schema.py
The JSON Schema file is useful for documentation and for non-Python tools.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from dmac.events import IncidentEvent  # noqa: E402

out = ROOT / "docs" / "event_schema.json"
out.write_text(json.dumps(IncidentEvent.model_json_schema(), indent=2), encoding="utf-8")
print(f"Wrote {out.relative_to(ROOT)}")
