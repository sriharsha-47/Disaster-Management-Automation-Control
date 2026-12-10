# Disaster Management Automation Control

> **An AI-powered, end-to-end disaster intelligence pipeline.**
> SEE → UNDERSTAND → ASSESS → REPORT → VERIFY → COMMUNICATE

![status](https://img.shields.io/badge/status-planning-orange)
![python](https://img.shields.io/badge/python-3.10%2B-blue)
<!-- TODO: add license, CI and demo badges -->

> ⚠️ **DRAFT README.** Sections marked `TODO` are placeholders and will be updated as the project develops.

## What is this?

After a disaster, responders receive more images and video (drones, CCTV, field photos) than people can review quickly. This project builds a **decision-support system** that automatically analyses disaster imagery and produces a structured, explainable situation report for disaster-management authorities. **A human official verifies every report before it is acted on.**

It is not just an object detector. The system combines:

1. **Visual perception**: detection, segmentation, damage assessment and tracking.
2. **Structured events**: raw predictions converted into a validated, de-duplicated schema.
3. **Measurable severity and priority**: transparent formulas, not LLM guesswork.
4. **An agent** that orchestrates tools and writes a grounded, confidence-aware report.
5. **Human verification and automated communication.**

## Pipeline at a glance

```mermaid
flowchart LR
    A["Image / Video"] --> B["Preprocess"] --> C["SEE<br/>Vision models"] --> D["Structured<br/>events"] --> E["UNDERSTAND<br/>Agent"] --> F["ASSESS<br/>Severity + Priority"] --> G["REPORT"] --> H["Human<br/>verification"] --> I["Disaster<br/>HQ"]
```

Full diagrams, stage contracts and the project structure are in **[overview.md](overview.md)**.

## Scope

| Phase | What |
|---|---|
| **MVP** | Flood analysis from images → structured report → human review → notification |
| Phase 2 | Video with tracking and trend estimation, second hazard (fire and smoke), map view |
| Stretch | Earthquake, before/after change detection, multi-source fusion, multilingual reports |

## Design principles

- **Explainable.** Every severity and priority decision traces back to measured inputs.
- **Deterministic where it matters.** Counts and scores are computed by code. The LLM interprets and writes.
- **Confidence-aware.** Poor input quality triggers extra human review.
- **Human-in-the-loop.** The system recommends, officials decide.

## Quick start

```bash
git clone <repo-url>
cd disaster-management-automation-control
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

TODO: data download instructions · model weights · running the pipeline · launching the dashboard

## Repository structure

```text
configs/         settings: severity weights, class mapping, pipeline options
data/            datasets (not committed)
docs/            documentation, schema, evaluation results
knowledge_base/  curated disaster-response guidance used by the agent
models/          trained weights (not committed)
notebooks/       experiments and exploration
scripts/         training, evaluation and utility scripts
src/dmac/        main package (ingestion, perception, events, assessment, agent, ...)
tests/           unit tests and end-to-end scenarios
```

See [overview.md](overview.md#9-project-structure) for the detailed tree.

## Roadmap

- [ ] Week 1: scope, event schema freeze, class mapping, repo and CI
- [ ] Weeks 2–5: data pipeline, detection, flood segmentation, damage model
- [ ] Weeks 4–7: severity and priority engine, agent, report generator
- [ ] Week 8: **MVP gate**, end-to-end image pipeline
- [ ] Weeks 8–11: review dashboard, notifications, video, evaluation and calibration
- [ ] Week 12: documentation, demo, final presentation

## Evaluation

TODO: results tables for detection (mAP), segmentation (IoU), counting error, severity agreement with annotators, and report faithfulness.

## Team

| Name | Workstream | Contact |
|---|---|---|
| TODO | Data and preprocessing | |
| TODO | Perception models | |
| TODO | Structured layer and assessment engine | |
| TODO | Agent and reporting | |
| TODO | Platform and delivery | |

## Ethics and safety

- This is a **decision-support tool**, not an autonomous dispatch system.
- People are **counted, never identified**. No face recognition.
- Dataset licenses are respected and documented (TODO: dataset license table).
- Known limitations (darkness, smoke, heavy rain, occlusion) are stated in every report.

## License

TODO: choose a license.

## Acknowledgements

TODO: datasets (FloodNet, RescueNet, xBD, AIDER, VisDrone, D-Fire), libraries and mentors.
