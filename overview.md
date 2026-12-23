# Project Overview

**Disaster Management Automation Control (DMAC)** is an AI-powered decision-support pipeline:

> **SEE → UNDERSTAND → ASSESS → REPORT → VERIFY → COMMUNICATE**

This is a **solo-built learning project**: one lead developer builds the system step by step, in the open, while the rest of the club follows along, asks questions and helps in small ways (see [Team and roles](#9-team-and-roles)).

This document is the technical map of the project. It holds the pipeline diagrams, stage contracts, assessment logic, repository structure and timeline. Keep it updated as the design evolves.

**Contents**
1. [End-to-end pipeline](#1-end-to-end-pipeline)
2. [Stage contracts](#2-stage-contracts)
3. [Agent workflow](#3-agent-workflow)
4. [Agent tools](#4-agent-tools)
5. [Example run (sequence)](#5-example-run-sequence)
6. [Severity and priority logic](#6-severity-and-priority-logic)
7. [Report verification lifecycle](#7-report-verification-lifecycle)
8. [Division of responsibilities](#8-division-of-responsibilities)
9. [Team and roles](#9-team-and-roles)
10. [Project structure](#10-project-structure)
11. [Timeline](#11-timeline)
12. [Conventions](#12-conventions)
13. [Open decisions](#13-open-decisions)

---

## 1. End-to-end pipeline

```mermaid
flowchart TD
    A["Disaster data input<br/>image · video · drone · CCTV"] --> B["Preprocessing and quality check<br/>clean · resize · extract frames · quality score"]
    B --> C["SEE: Perception<br/>detection · segmentation · damage · tracking"]
    C --> D["Structured event layer<br/>aggregate · de-duplicate · spatial logic"]
    D --> E{"Schema valid?"}
    E -- No --> X["Reject and log error"]
    E -- Yes --> F["UNDERSTAND: Agent<br/>situation analysis"]
    F --> G["ASSESS: Severity and priority engine<br/>deterministic code"]
    G --> H["REPORT: Report generation<br/>JSON and PDF/HTML"]
    H --> I{"Validator:<br/>numbers match data?"}
    I -- No --> F
    I -- Yes --> J["Human verification"]
    J -- Approve --> K["Communication<br/>dashboard · email · API"]
    J -- Edit and approve --> K
    J -- Reject --> L["Archive with reason"]
    K --> M["Disaster management HQ"]
    J -.-> N[("Feedback dataset<br/>official corrections")]
```

---

## 2. Stage contracts

Each stage has a fixed input and output so teams can build and test in parallel. **The event schema (stage 4) is the key interface and is frozen in week 1.**

| # | Stage | Input | Output | Package |
|---|---|---|---|---|
| 1 | Ingestion | Image or video, GPS, timestamp | Raw asset record | `dmac.ingestion` |
| 2 | Preprocessing | Raw asset | Clean frames and quality score (0–1) | `dmac.preprocessing` |
| 3 | Perception | Frames | Predictions with confidence | `dmac.perception` |
| 4 | Structured events | Predictions | **Incident Event** (validated JSON) | `dmac.events` |
| 5 | Agent | Incident Event | Situation analysis | `dmac.agent` |
| 6 | Assessment | Incident Event | Severity, priority, score breakdown | `dmac.assessment` |
| 7 | Reporting | Analysis and scores | Report (JSON, PDF/HTML) | `dmac.reporting` |
| 8 | Verification | Report | Verified report and audit record | `dmac.dashboard`, `dmac.api` |
| 9 | Communication | Verified report | Delivered message | `dmac.api` |

**Incident Event field groups:** source and metadata · input quality · disaster type · people · vehicles · buildings (by damage level) · roads and bridges · hazards · trend (video) · evidence references.

**Counting policy** (implemented in `src/dmac/events/builder.py`)

- A **track** is one object followed across video frames. In a single image, each detection is its own track.
- A track counts only if its average confidence is high enough **and** it appears in enough frames (settings in `configs/pipeline.yaml`). This removes weak detections and one-frame flickers.
- A track is **in the hazard zone** if it was inside a hazard region in more than half of its frames.
- Buildings use the **worst damage level** seen on that building.
- Flood coverage is the **median** over frames, so one odd frame cannot swing the result.
- The **trend** is the least-squares slope of flood coverage over time, per minute (worsening above +0.01, improving below −0.01).

---

## 3. Agent workflow

The agent is a controlled workflow (state machine). It calls tools and reasons over their results, but **never calculates scores itself**.

```mermaid
flowchart TD
    S(["Incident Event received"]) --> Q["Check input quality"]
    Q -->|"low quality"| FLAG["Set 'needs careful review' flag"]
    Q -->|"ok"| T["Identify disaster type"]
    FLAG --> T
    T --> LOC["Location Tool<br/>resolve place"]
    LOC --> KB["Knowledge Tool<br/>retrieve response guidance"]
    KB --> SEV["Severity and Priority Tool<br/>deterministic scores"]
    SEV --> AN["Situation analysis<br/>combine detections, spatial relations, trend"]
    AN --> DR["Draft report"]
    DR --> VAL{"Consistency check<br/>numbers and levels match?"}
    VAL -- No --> DR
    VAL -- Yes --> REV["Send to human review queue"]
    REV --> APP{"Approved?"}
    APP -- Yes --> NOT["Notification Tool"]
    APP -- No --> END(["Archive"])
    NOT --> END
```

**Guardrails**
- Counts, scores and levels are **injected from tool outputs**, not generated by the LLM.
- Recommended actions come only from retrieved knowledge-base documents, with citations.
- If a tool fails (for example, no GPS), the report says so instead of guessing.
- The Notification Tool is only callable after approval.

---

## 4. Agent tools

```mermaid
flowchart LR
    AG(("Agent"))
    AG --> T1["CV Analysis Tool<br/>fetch validated Incident Event"]
    AG --> T2["Location Tool<br/>GPS to place name"]
    AG --> T3["Disaster Knowledge Tool<br/>retrieval over response guidance"]
    AG --> T4["Severity and Priority Tool<br/>deterministic engine"]
    AG --> T5["Report Generation Tool<br/>template, render, validate"]
    AG -.->|"after approval only"| T6["Notification Tool<br/>email · webhook · API"]
```

---

## 5. Example run (sequence)

```mermaid
sequenceDiagram
    participant U as Source (drone / camera)
    participant P as Pipeline
    participant V as Vision models
    participant A as Agent
    participant E as Assessment engine
    participant O as Official (reviewer)
    participant H as Disaster HQ

    U->>P: Flood video
    P->>P: Extract frames, score quality
    P->>V: Clean frames
    V-->>P: Detections, masks, tracks
    P->>P: Build and validate Incident Event
    P->>A: Incident Event
    A->>E: Request severity and priority
    E-->>A: Scores, levels, breakdown
    A->>A: Draft report and run validator
    A->>O: Report with annotated evidence
    O->>O: Review, correct if needed
    O-->>A: Approve
    A->>H: Send verified report
```

---

## 6. Severity and priority logic

Severity answers *how bad is the situation*. Priority answers *how urgently should we respond*. Both use the levels **LOW · MODERATE · HIGH · CRITICAL**.

```mermaid
flowchart LR
    subgraph IN["Normalised inputs (0 to 1)"]
        H["H: Human impact"]
        I["I: Infrastructure damage"]
        AR["A: Affected area"]
        Z["Z: Hazard level"]
    end
    H --> SC["Weighted score (0 to 100)"]
    I --> SC
    AR --> SC
    Z --> SC
    SC --> TH["Thresholds"]
    TH --> SEV["Severity level"]
    OV["Override rules<br/>e.g. person in deep water or fire"] --> SEV
    SEV --> PR["Priority level"]
    MOD["Urgency modifiers<br/>people in hazard zone · worsening · blocked access · sensitive site"] --> PR
```

**Formula**

```text
SeverityScore = 100 × (0.35·H + 0.25·I + 0.20·A + 0.20·Z)
```

| Score | Severity |
|---|---|
| 0 – 24 | LOW |
| 25 – 49 | MODERATE |
| 50 – 74 | HIGH |
| 75 – 100 | CRITICAL |

**Component definitions** (each value is between 0 and 1)

| Symbol | Component | How it is computed |
|---|---|---|
| **H** | Human impact | `(people in hazard zone + 0.3 × other people) / 10`, capped at 1 |
| **I** | Infrastructure damage | `0.6 × building damage index + 0.4 × road part`. Building index weights the damage levels (none 0, minor 0.33, major 0.66, destroyed 1). Road part is the blocked fraction plus 0.1 per affected bridge, capped at 1. With no buildings detected, only the road part is used |
| **A** | Affected area | `flooded fraction / 0.40`, capped at 1 |
| **Z** | Hazard level | Points for what is present (flood 0.30, fire 0.50, smoke 0.15, debris 0.15, structural damage 0.25), capped at 1 |

**Safety overrides** make some cases at least HIGH regardless of the score: fire present with people in the hazard zone, or 15 or more people in the hazard zone.

**Review flags** (the score is *not* changed): input quality below 0.40, people-detection confidence below 0.50, or disaster-type confidence below 0.60.

**Priority:** start from the severity level, move **up one level** for each urgency modifier (maximum two steps, capped at CRITICAL), and move **down one level** only when no people are detected and the trend is improving.

Weights, reference values and thresholds live in [`configs/severity.yaml`](configs/severity.yaml). They are **starting values** to be calibrated against human-annotated scenes.

---

## 7. Report verification lifecycle

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> UnderReview: official opens report
    UnderReview --> Approved: values confirmed
    UnderReview --> EditedApproved: official corrects values
    UnderReview --> Rejected: invalid, reason recorded
    Approved --> Sent
    EditedApproved --> Sent
    Sent --> [*]
    Rejected --> [*]
```

Every state change is written to an **audit log** (who, when, what changed). Corrections become a feedback dataset for improving models and thresholds. **Nothing is sent before approval** (`auto_send: false` in [`configs/pipeline.yaml`](configs/pipeline.yaml)).

---

## 8. Division of responsibilities

| Component | Main responsibility |
|---|---|
| Computer Vision and Deep Learning | See: detect, segment, classify damage |
| Object tracking | Follow objects across video frames, avoid double counting |
| Structured event layer | Convert predictions into validated, usable events |
| Agentic AI | Orchestrate tools, reason over the situation, draft the report |
| Severity and priority engine | Measurable, explainable assessment (code, not LLM) |
| Report generator | Structured, grounded report with confidence and limitations |
| Notification system | Forward approved reports |
| Human authority | Verify and make the final decision |

---

## 9. Team and roles

DMAC is built by **one lead developer**. The other club members are still learning the underlying modules, so they are **mini helpers**: they learn by following the work and take part through small, optional roles. **The project never depends on a helper finishing something.**

### Lead developer

Owns the design, all code, models, experiments, documentation and the final demo. Works in the open (issue → branch → pull request → merge) and writes a short devlog entry after every step.

### Mini helpers

| Helper role | What a helper does | Learning focus |
|---|---|---|
| Follow and ask | Reads the devlog and demo notebooks, asks questions through issues labelled `question` | Understanding how a real ML project is built end to end |
| Docs readers | Proofreads the README, overview and devlog, and points out anything unclear | Technical communication |
| Scenario idea providers | Suggests realistic disaster scenarios and tricky edge cases in plain text (the lead turns them into tests) | Thinking about real-world conditions and failure cases |
| Demo testers | Runs the demo notebooks and, later, the dashboard, and reports what was confusing or broke | Hands-on use, testing mindset |

Helper names are listed in the [README](README.md#team-and-roles) next to their role so everyone can see who took part and how.

### How the lead shares the work

- Every step ends with a devlog entry (`docs/devlog.md`) and, where useful, a demo notebook in `notebooks/`.
- A short walkthrough is held regularly to show what was added.
- Helpers never push to `main`. They use issues and comments, and the lead merges.

---

## 10. Project structure

```text
disaster-management-automation-control/
├── README.md                    # project front page (draft)
├── overview.md                  # this document
├── CONTRIBUTING.md              # branching, review and schema rules
├── requirements.txt             # starter dependencies
├── .gitignore
│
├── configs/
│   ├── severity.yaml            # weights, reference values, thresholds
│   ├── classes.yaml             # unified class mapping
│   └── pipeline.yaml            # runtime settings
│
├── data/                        # NOT committed (only .gitkeep files)
│   ├── raw/                     # original downloads
│   ├── interim/                 # cleaned or extracted frames
│   ├── processed/               # model-ready data
│   └── splits/                  # train / val / test lists (split by scene)
│
├── models/                      # trained weights (NOT committed)
├── knowledge_base/              # curated disaster-response guidance for retrieval
├── notebooks/                   # experiments and exploration
├── scripts/                     # training, evaluation and utility scripts
│
├── src/
│   └── dmac/
│       ├── ingestion/           # load images, video, metadata
│       ├── preprocessing/       # cleaning, frame sampling, quality scoring
│       ├── perception/          # detection, segmentation, damage, tracking
│       ├── events/              # Incident Event schema, aggregation, spatial logic
│       ├── assessment/          # severity and priority engine
│       ├── agent/               # workflow, tools, validators
│       ├── reporting/           # templates and rendering (JSON, PDF/HTML)
│       ├── api/                 # FastAPI backend and notifications
│       └── dashboard/           # human review UI
│
├── tests/
│   ├── unit/                    # per-module tests
│   └── scenarios/               # hand-built end-to-end scenarios
│
└── docs/                        # devlog, schema docs, dataset notes, evaluation results
    └── devlog.md                # one short entry per build step
```

**Build order by area** (the lead developer owns all of it)

| Area | Main folders | Built in |
|---|---|---|
| Foundation and docs | `README.md`, `overview.md`, `docs/`, `configs/` | Week 1 |
| Schema and assessment engine | `events/`, `assessment/`, `configs/severity.yaml` | Weeks 2–3 |
| Thin end-to-end version (stubbed perception) | `scripts/`, `notebooks/`, `reporting/` | Week 4 |
| Data and perception models | `data/`, `ingestion/`, `preprocessing/`, `perception/`, `models/` | Weeks 5–8 |
| Agent, knowledge base and reports | `agent/`, `knowledge_base/`, `reporting/` | Weeks 6–9 |
| Dashboard, notifications and delivery | `api/`, `dashboard/`, `tests/` | Weeks 9–10 |

---

## 11. Timeline

Dates are placeholders starting 14 December 2026. Shift them to match your calendar. The plan builds a **thin end-to-end version early** (with fake detections) so the club can see the whole workflow, then replaces each stub with a real model.

```mermaid
gantt
    title DMAC 12-week solo plan
    dateFormat YYYY-MM-DD
    axisFormat %d %b
    section Foundation
    Scope, docs, repo, devlog                  :f1, 2026-12-14, 7d
    section Assessment
    Event schema and severity engine           :s1, 2026-12-21, 14d
    section Thin slice
    End-to-end with stubbed perception         :t1, 2027-01-04, 7d
    Demo 1 - whole pipeline visible            :milestone, m0, 2027-01-11, 0d
    section Models
    Data pipeline and baseline detector        :d1, 2027-01-11, 14d
    Flood segmentation and damage              :d2, 2027-01-18, 14d
    section Agent
    Agent, tools, knowledge base, reports      :a1, 2027-01-18, 21d
    MVP gate - real image pipeline             :milestone, m1, 2027-02-08, 0d
    section Delivery
    Review dashboard and notifications         :h1, 2027-02-08, 10d
    Evaluation and calibration                 :e1, 2027-02-15, 14d
    Video and tracking (stretch goal)          :v1, 2027-02-15, 14d
    Documentation, demo, final delivery        :z1, 2027-03-01, 7d
```

If the schedule slips, drop stretch goals first (video, second hazard). **Never drop evaluation or the human verification step.** Because there is a single developer, keep the MVP to **flood analysis from images**.

---

## 12. Conventions

- **Schema first.** `src/dmac/events/schema.py` is the shared contract. Change it only through a reviewed pull request.
- **Config over constants.** Weights, thresholds and paths live in `configs/`, not in code.
- **Numbers from code.** The LLM never computes counts, scores or levels.
- **Reproducibility.** Fixed random seeds, tracked experiments (MLflow or W&B), and scripts in `scripts/` that regenerate every reported number.
- **Splits by scene.** Never split train and test randomly by image, to avoid leakage.
- **Testing.** Unit tests per module and a growing scenario suite in `tests/scenarios/`.
- **Learn in the open.** Small pull requests, readable code with short comments that explain *why*, a devlog entry per step, and a demo notebook per module.

---

## 13. Open decisions

- [ ] MVP disaster type (flood recommended) and second hazard
- [ ] Compute available (local GPU, Kaggle, Colab)
- [ ] LLM choice (hosted API or local open model)
- [ ] MVP notification channel (email or webhook)
- [ ] Knowledge-base sources
- [ ] Who checks a sample of the severity labels (mentor or senior)
- [ ] Mini helper names and roles for the README
- [ ] Where helpers ask questions (GitHub issues or Discussions)
- [ ] License
