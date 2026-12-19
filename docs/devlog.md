# Devlog

A short entry after every build step: **what was built, why, and what went wrong**. Newest entries at the top.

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
