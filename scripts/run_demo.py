"""Run the whole pipeline on a fake (stub) scenario and print the situation report.

Examples (run from the repository root):
    python scripts/run_demo.py --list
    python scripts/run_demo.py severe_video
    python scripts/run_demo.py all --save          # also writes reports to outputs/
"""

import argparse
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from dmac.perception import SCENARIOS, make_stub_predictions  # noqa: E402
from dmac.pipeline import run_pipeline  # noqa: E402

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument("scenario", nargs="?", help="scenario name, or 'all'")
parser.add_argument("--list", action="store_true", help="list scenario names")
parser.add_argument("--save", action="store_true", help="write the report (.md and .json) to outputs/")
args = parser.parse_args()

if args.list or not args.scenario:
    sys.exit("Scenarios: " + ", ".join(SCENARIOS) + ", all")

settings = yaml.safe_load((ROOT / "configs" / "pipeline.yaml").read_text(encoding="utf-8"))["perception"]
names = SCENARIOS if args.scenario == "all" else (args.scenario,)

for name in names:
    result = run_pipeline(
        make_stub_predictions(name),
        min_confidence=settings["detection_confidence"],
        min_track_frames=settings["min_track_length_frames"],
    )
    print(result.markdown)
    print("Consistency check:", "PASSED" if not result.problems else result.problems)
    print("=" * 70)
    if args.save:
        out = ROOT / "outputs"
        out.mkdir(exist_ok=True)
        (out / f"{name}_report.md").write_text(result.markdown, encoding="utf-8")
        (out / f"{name}_report.json").write_text(result.report.model_dump_json(indent=2), encoding="utf-8")
