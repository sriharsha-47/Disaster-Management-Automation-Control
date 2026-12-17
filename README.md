# Disaster Management Automation Control

> **An AI-powered, end-to-end disaster intelligence pipeline.**
> SEE → UNDERSTAND → ASSESS → REPORT → VERIFY → COMMUNICATE

![status](https://img.shields.io/badge/status-in%20development-orange)
![python](https://img.shields.io/badge/python-3.10%2B-blue)
![type](https://img.shields.io/badge/type-DS%20%26%20AI%20Club%20learning%20project-purple)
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

## A learning project, built in the open

DMAC is built by **one lead developer**, step by step, in public. The rest of the DS & AI Club is still learning the underlying modules, so the repository is also a **worked example of how a real AI project is built**: how it is planned, designed, tested and documented.

Club members follow the work and take part as **mini helpers** (see [Team and roles](#team-and-roles)). The project never depends on a helper finishing a task.

**How to follow along**

| Where | What you will find |
|---|---|
| [`docs/devlog.md`](docs/devlog.md) | A short entry after every build step: what was built, why, what went wrong |
| [`notebooks/`](notebooks/) | One demo notebook per module that runs top to bottom with explanations |
| Pull requests | Small, readable changes, so you can see how the project grows |
| Issues labelled `question` | The place to ask anything you did not understand |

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
| Phase 2 | Second hazard (fire and smoke), map view |
| Stretch | Video with tracking and trend estimation, earthquake, before/after change detection, multi-source fusion, multilingual reports |

## Design principles

- **Explainable.** Every severity and priority decision traces back to measured inputs.
- **Deterministic where it matters.** Counts and scores are computed by code. The LLM interprets and writes.
- **Confidence-aware.** Poor input quality triggers extra human review.
- **Human-in-the-loop.** The system recommends, officials decide.
- **Readable by design.** Small modules, clear names and comments that explain *why*, so learners can follow the code.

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
docs/            devlog, documentation, schema, evaluation results
knowledge_base/  curated disaster-response guidance used by the agent
models/          trained weights (not committed)
notebooks/       demo notebooks and experiments
scripts/         training, evaluation and utility scripts
src/dmac/        main package (ingestion, perception, events, assessment, agent, ...)
tests/           unit tests and end-to-end scenarios
```

See [overview.md](overview.md#10-project-structure) for the detailed tree.

## Roadmap

- [ ] **Week 1:** scope, docs, repo, devlog
- [ ] **Weeks 2–3:** Incident Event schema and the severity and priority engine, with tests
- [ ] **Week 4:** thin end-to-end version with fake detections (**Demo 1**: the whole pipeline visible)
- [ ] **Weeks 5–8:** data pipeline, detector, flood segmentation, damage model
- [ ] **Weeks 6–9:** agent, tools, knowledge base, report generator
- [ ] **Week 9:** **MVP gate**: real image pipeline end to end
- [ ] **Weeks 9–11:** review dashboard, notifications, evaluation and calibration
- [ ] **Week 12:** documentation, demo, final presentation
- [ ] *Stretch:* video and tracking, second hazard

## Evaluation

TODO: results tables for detection (mAP), segmentation (IoU), counting error, severity agreement with human labels, and report faithfulness.

## Team and roles

### Lead developer

| Name | Role |
|---|---|
| TODO | Designs and builds the whole system: architecture, code, models, experiments, documentation and demo. Writes the devlog. |

### Mini helpers

Mini helpers are club members who are still learning the modules. They follow the project and contribute in small, optional ways, and their names are listed here so everyone can see who took part and how.

| Helper role | What they do | Names |
|---|---|---|
| Follow and ask | Read the devlog and notebooks, ask questions through issues labelled `question` | TODO |
| Docs readers | Proofread the README, overview and devlog and flag anything unclear | TODO |
| Scenario idea providers | Suggest realistic disaster scenarios and tricky edge cases (the lead turns them into tests) | TODO |
| Demo testers | Run the demo notebooks and dashboard and report what was confusing or broke | TODO |

Want to join in? Open an issue, say which helper role you would like, and the lead will add you.

## Ethics and safety

- This is a **decision-support tool**, not an autonomous dispatch system.
- People are **counted, never identified**. No face recognition.
- Dataset licenses are respected and documented (TODO: dataset license table).
- Known limitations (darkness, smoke, heavy rain, occlusion) are stated in every report.
- Because severity labels for calibration are prepared by a small group, results are reported with that limitation stated.

## License

TODO: choose a license.

## Acknowledgements

TODO: datasets (FloodNet, RescueNet, xBD, AIDER, VisDrone, D-Fire), libraries, mentors, and the mini helpers of the DS & AI Club.
