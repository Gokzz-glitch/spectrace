# SpecTrace | Test plan

**Planned, not run.** Assign a reviewer who did not tune the MVP. Record fixture/dataset version and rights, build revision, device/browser if applicable, baseline results, observed result, and reproduction notes.

## Test cases and controls

Hold out three document layouts and at least one scanned/bad table. Label 20 requirement rows, including out-of-range values, unit equivalents, missing values, and confusable model identifiers.

## Acceptance criteria

Against manual PDF search or keyword matching, report false-pass rate, finding accuracy, citation correctness, and review time. Never auto-mark missing or unreadable evidence as meets; report model and cost/latency per run if using Kaya.

## Release checks

- [ ] Negative case and unsupported inputs fail cleanly.
- [ ] Demo interaction works from a clean browser or local setup.
- [ ] Independent reviewer can reproduce at least one positive and one negative case.
- [ ] Baseline, limitations and failure examples are visible in the evidence.
