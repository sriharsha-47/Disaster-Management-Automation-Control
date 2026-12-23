# Devlog

A short entry after every build step: **what was built, why, and what went wrong**. Newest entries at the top.

---

## Entry 3 · The thin end-to-end pipeline (fake vision, real everything else)

**What:** The whole pipeline now runs: raw predictions → `IncidentEvent` → severity and priority → situation report. New code:
- `perception/types.py`: the format of raw model predictions (the other half of the contract).
- `perception/stub.py`: **fake** vision models that produce realistic *messy* output (ghost detections, flickers, repeated detections of the same person).
- `events/builder.py`: the structured event layer. It cleans the raw predictions into one validated event.
- `reporting/report.py`: builds the report (Markdown and JSON) and a first consistency check, `verify_report`.
- `pipeline.py`: runs everything in one call. `scripts/run_demo.py` runs it from the command line.
- 46 new tests and a demo notebook (`notebooks/03_thin_end_to_end.ipynb`).

**Why:** Build the skeleton first, then replace the stub with real models one at a time. Everyone can see the full system working now, and the interface between vision and reasoning is tested before any model exists.

**The key idea:** raw detections are not facts. In the severe flood video the fake models produced **78 raw "person" detections, but there are only 12 people**. The builder fixes this with tracking, a confidence filter, a minimum number of frames, and a majority rule for the hazard zone (rules are written in `overview.md`).

**Proof it works:** the five stub scenarios are built to match the five hand-made sample events. The pipeline reproduces the same counts and the same scores (11.1, 29.2, 69.7, 91.4, 21.1), so the cleaning is correct.

**Placeholders to remember**
- Hazard regions are simple rectangles. A real segmentation mask will replace them.
- "Recommended response" is **placeholder** text, clearly labelled in the report. The knowledge base replaces it.
- The report is built from a template. The agent and LLM come later, and `verify_report` is the guardrail that will check they do not change any number.

**Small fix:** the priority explanation now reads "raised from HIGH to CRITICAL" instead of counting steps, which was confusing when the top level was reached.

**What I learned / what went wrong:** TODO

**Next:** the agent that calls these pieces as tools, then the human review step. After that, real data and the first real detector.

---

## Entry 2 · The severity and priority engine

**What:** Built `src/dmac/assessment/`: it reads an `IncidentEvent` and returns a score (0-100), a severity level, a priority level and a full explanation. Added 32 unit tests, a CLI (`scripts/assess_event.py`) and a demo notebook (`notebooks/02_severity_priority_engine.ipynb`). `configs/severity.yaml` was extended with the new settings.

**Why:** The agent must never decide severity by itself. The engine is plain code: the same event always gives the same answer, and every number can be explained. The agent will call it as a tool.

**How it works**
1. Four components, each 0 to 1: **H** human impact, **I** infrastructure damage, **A** affected area, **Z** hazard level.
2. Weighted score: `100 x (0.35 H + 0.25 I + 0.20 A + 0.20 Z)`, then mapped to LOW, MODERATE, HIGH or CRITICAL.
3. **Safety overrides:** fire with people in the hazard zone, or 15 or more people in the zone, is at least HIGH whatever the score says.
4. **Priority** starts at the severity level and moves up one step for each urgency trigger (people in the hazard zone, worsening trend, blocked access), at most two steps. It moves down one step only when nobody is detected and the situation is improving.
5. **Review flags:** low input quality or low confidence marks the report for careful human review. The score itself is not changed.

**Results on the five sample scenarios (matches what I predicted in Entry 1)**

| Scenario | Score | Severity | Priority | Review |
|---|---|---|---|---|
| 01 mild flood | 11.1 | LOW | LOW | no |
| 02 moderate flood | 29.2 | MODERATE | HIGH | no |
| 03 severe flood, drone video | 69.7 | HIGH | CRITICAL | no |
| 04 flood and fire | 91.4 | CRITICAL | CRITICAL | no |
| 05 night, rain, blur | 21.1 | LOW | MODERATE | **yes** |

**Design choices worth discussing**
- Severity and priority are separate on purpose: scenario 02 is only MODERATE severity but HIGH priority because a person is in the flood zone.
- Settings live in `configs/severity.yaml` and are validated on load, so tuning never needs a code change.
- Known limits: fire coverage is not measured yet (so area **A** only counts flooding), and "sensitive site affected" needs location data. Both are planned for later schema versions.
- All weights and thresholds are **starting values**. They will be calibrated against human-labelled scenes.

**What I learned / what went wrong:** TODO

**Next:** the agent tools and report generator, or the thin end-to-end version with stubbed perception.

---

## Entry 1 · The Incident Event schema

**What:** Wrote `src/dmac/events/schema.py`, the data contract between the vision models and everything after them. Added 5 hand-made sample events (`tests/scenarios/events/`), 19 unit tests, a demo notebook (`notebooks/01_incident_event_schema.ipynb`) and an exported JSON Schema (`docs/event_schema.json`).

**Why:** Every later part (severity engine, agent, report, dashboard) reads this format, so it comes first. If the data is impossible, such as more people in the hazard zone than people in total, we want to reject it at the door instead of discovering it inside a report.

**Key design choices**
- **Strict validation:** unknown fields are errors, so a typo like `peple` is caught immediately.
- **Consistency rules:** hazard-zone people cannot exceed total people, vehicle subsets cannot exceed the vehicle total, building damage counts must add up to the building total, and fractions and confidences must stay between 0 and 1.
- **Trend only for video:** a single image has no time dimension.
- **Quality travels with the data:** the input quality score and issue flags are part of the event, so low-quality input can trigger extra human review later.
- **Versioned:** `schema_version` is checked, so changes to the contract are deliberate.

**Sample scenarios and the severity I expect (to test the engine against in the next step)**

| Scenario | Description | Expected severity |
|---|---|---|
| 01 | Light waterlogging, nobody in danger | LOW |
| 02 | Residential flooding, minor damage | MODERATE |
| 03 | City flood from a drone, 7 people in the water, worsening | HIGH |
| 04 | Flood plus fire, 22 people in the hazard zone, worsening | CRITICAL |
| 05 | Night, rain and blur, low-confidence detections | LOW or MODERATE, flagged for careful review |

**What I learned / what went wrong:** TODO

**Next:** the severity and priority engine in `src/dmac/assessment/`, reading `configs/severity.yaml`, tested against these five scenarios.

---

## Entry 0 · Project kickoff

**What:** Created the repository with the project plan (`overview.md`), a draft README, starter configs and the empty package layout under `src/dmac/`.

**Why:** Agree on the design before writing code, so every later step has a clear place to live. The key decision: the **Incident Event schema** is the contract between perception and reasoning, and severity and priority are computed by code, not by the LLM.

**What I learned / what went wrong:** TODO

**Next:** Incident Event schema, sample events and tests, then the severity and priority engine.
