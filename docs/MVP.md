# SpecTrace | MVP brief

## Demoable scope

Two linked steps: extract a requirement checklist with source page and normalized unit, then compare supplier evidence per row. Use meets, deviates, missing, or needs review. Keep deterministic comparisons for numeric thresholds and ask a human when OCR, tables, or units are uncertain.

## Explicit exclusions

No automatic product approval, vendor award, tender submission or compliance certification. Do not ingest confidential documents in a public demo.

## Build sequence, once permitted

1. Freeze the supported input, data rights and a simple baseline. Reserve unseen cases for the final run.
2. Implement one end-to-end flow first; persist evidence for reproducible verdicts and display uncertainty clearly.
3. Finish error states, keyboard access and obvious limits before adding scope.
4. Run the [test plan](TEST-PLAN.md) and repeat the demo from a clean environment.

## Definition of done

Against manual PDF search or keyword matching, report false-pass rate, finding accuracy, citation correctness, and review time. Never auto-mark missing or unreadable evidence as meets; report model and cost/latency per run if using Kaya.

Planning only. A Kaya entry must be original for the event and meet the official deadline and requirements.
