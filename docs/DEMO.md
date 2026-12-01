# SpecTrace | Three-minute storyboard

**Recorded assets:** docs/media/demo.gif and demo.mp4, captured from the real UI (`docker compose up`). The script below uses observed results.

0:00 one requirement missed in a supplier packet. 0:25 extract the checklist. 1:10 open both citations and show a unit discrepancy. 2:10 test one unseen packet and hand uncertain rows to review.

Show the actual user-facing build, not slides alone. Use a visible demo-only dataset label and keep the most important negative result in the main take. End with the exact revision and trial instructions if supported. Verify playback and any shared link from a clean session before submission.

## Observed walkthrough (synthetic pack)

1. Packet A: 4 deviates, 1 missing, 10 meets, in about 90 ms. Open R03: "100 MBH" = 29.31 kW, below 30 kW, with spec and submittal lines highlighted. Keyword matching would call this row met.
2. R15: "46 °C" = 114.8 °F, below 115 °F. The trap is that rounding would display it as 115.
3. Packet D: page 2 is a scan, so 10 rows go to "needs review" and none is passed.
4. Packet F: a multi-model table. Values come from the column that matches the basis-of-design model, which exposes 67 dBA and 41 A as deviations.
