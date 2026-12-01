# SpecTrace roadmap

**Current state (2026-12-01): M1 built, M2 run on synthetic data only, M3 demo assets produced; independent review and real documents pending.** Role names below are suggestions, not assignments. Deliverable status is tracked in [DELIVERABLES.md](DELIVERABLES.md).

## Goal and scope
A close-looking supplier PDF may omit a required value or use a different unit. A reviewer needs evidence at each requirement, not a blanket verdict.

**MVP:** Two linked steps: extract a requirement checklist with source page and normalized unit, then compare supplier evidence per row. Use meets, deviates, missing, or needs review. Keep deterministic comparisons for numeric thresholds and ask a human when OCR, tables, or units are uncertain.

## Milestones and exit gates

### M0 · Confirm event and document rights [done for synthetic data]
**Proposed owner:** project lead. Select one equipment package and confirm feasibility against the Kaya deadline; use only permitted or synthetic documents.

**Exit:** written scope decision, constraints confirmed, and a named owner for implementation and QA.

### M1 · First end-to-end slice [done]
**Proposed owner:** builder. Extract requirements from one specification and compare one supplier PDF with two source-page links per finding.

**Exit:** a teammate can reproduce the first slice, including one failure case, from documented steps.

### M2 · Baseline and held-out evaluation [run on synthetic pack; see docs/eval/latest.md]
**Proposed owner:** QA/data reviewer. Use held-out layouts and misleading unit examples, track missed deviations and false passes, and fail closed on missing evidence. Report model and cost per run if entering Kaya.

**Exit gate:** Against manual PDF search or keyword matching, report false-pass rate, finding accuracy, citation correctness, and review time. Never auto-mark missing or unreadable evidence as meets; report model and cost/latency per run if using Kaya.

### M3 · Demo package and release review [GIF and video recorded; release review pending]
**Proposed owner:** release/demo lead. Show a reviewer an unfamiliar document pack and let them verify a rejection directly from its source pages.

**Exit:** exact revision, observed QA, limitations, and deliverables agree. An organizer receipt is a separate item, not implied by release readiness.

## Decisions to record
- **In scope:** one end-to-end use case in the [MVP](MVP.md).
- **Hard boundary:** No automated procurement decisions or compliance certifications.
- **Open:** who owns each milestone, data access, and the smallest stack that can meet M1.
- **Pause if:** M0 cannot clear, the baseline is not reproducible, or the dominant risk in [JURY-REVIEW.md](JURY-REVIEW.md) cannot be tested.

## Event reference
[Kaya rules](https://kaya-ai-grand-challenge.devpost.com/rules): Dec 6, 11:45 p.m. IST; working repo and demo required; name model and cost per run. Only proceed if the time and scope fit.
