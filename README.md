# SpecTrace

**A supplier submittal can look compliant and still miss a required value or state it in a different unit. SpecTrace checks one equipment submittal against the written specification, row by row, and shows the source line on both documents for every finding.**

![SpecTrace demo: check a packet, open a deviation, see the highlighted spec line and submittal line side by side](docs/media/demo.gif)

Runs fully offline. No API keys, no LLM, no paid service. Model: none (deterministic rules) · cost per run: **$0.00**.

## Run the demo (3 commands)

```bash
git clone https://github.com/Gokzz-glitch/spectrace
cd spectrace
docker compose up --build        # then open http://localhost:8000
```

Without Docker (Python 3.10+): replace the last line with `make demo`. It creates `.venv`, installs two packages and serves the same UI.

Command line:

```bash
python -m spectrace check fixtures/spec_rtu.pdf fixtures/submittal_A.pdf --html report.html --csv report.csv
```

## What it does

1. **Extracts a requirement checklist** from the spec PDF: parameter, comparator (≥, ≤, =, range), value, unit, page, and the exact line, with its position on the page.
2. **Finds the supplier's value** for each row in the submittal PDF, including table cells, two-column layouts and prose that wraps onto the next line.
3. **Normalises units deterministically** (tons/MBH/Btu/h → kW, °C → °F, Pa → in. w.c., L/s and m³/s → cfm, lb ↔ kg, mm ↔ in) and compares the numbers.
4. **Gives one verdict per row**, `meets`, `deviates`, `missing` or `needs review`, with both citations rendered as highlighted page crops and links to the full page.

Packaged rooftop units (CSI 23 74 13) are the one package type supported, on purpose.

### Fail-closed rules

`meets` is only possible when exactly one unit-compatible value is found in a readable text layer. Everything else goes to a person:

| Situation in the submittal | Verdict |
|---|---|
| Value in a non-convertible unit (66 **dB** when the spec says dBA) | needs review |
| Only a generic label ("Unit weight" when the spec asks operating weight); shipping weight is never used | needs review / missing |
| Two different values for the same parameter | needs review |
| Multi-model selection table | uses the column whose model matches the basis of design, otherwise needs review |
| Different model where the spec says "or approved equal" | needs review |
| Parameter not in the text layer, but some pages are scans with no text | needs review (no OCR guessing) |
| Spec names a parameter but states no value | needs review |

## Results on the labelled synthetic pack

The pack has one spec and six submittals in six layouts, 90 hand-labelled rows: 15 requirements per submittal, covering out-of-range values, unit equivalents, missing values, a scanned page and confusable model numbers. The baseline is the reviewer shortcut of keyword matching: if the parameter name appears, call the row met.

| Held-out rows (75) | SpecTrace | Keyword baseline |
|---|---|---|
| False passes (marked meets when not met) | **0 of 16** | 14 of 16 |
| Deviations caught | **11 of 11** | 0 of 11 |
| Accuracy, all rows | 84% | 68% |
| Accuracy on rows it decided | 100% | 68% |
| Sent to human review | 20% (mostly the scanned page) | 0% |
| Submittal citation on the labelled page | 100% (63 rows) | n/a |

Full table, per split and every row that differs from its label: [docs/eval/latest.md](docs/eval/latest.md). Reproduce it with `python -m spectrace eval`.

**Read these numbers with their caveats.** Before the first runs the labels were the only thing held back. The first run on held-out-1 had a false pass: prose put a capacity before the label "heating output", and the engine read it as the heating value. The first run on held-out-2 had 2 false passes on the multi-model table. Both runs are kept verbatim in [docs/eval/first-run-before-fixes.txt](docs/eval/first-run-before-fixes.txt) and [docs/eval/heldout-2-first-run.md](docs/eval/heldout-2-first-run.md). The engine was fixed after each, so none of the six packets is unseen any more. The author wrote all the documents and labels. An independent reviewer and real, rights-cleared submittals are the next validation step.

## Measured performance

| Machine | Warm check (spec + 3-page submittal) | Cold CLI run | Peak RSS |
|---|---|---|---|
| Cloud dev container (Intel Xeon 2.1 GHz, Linux, Python 3.13) | 65 ms median | 296 ms median | 64 MB |
| Acer Aspire 7 (WSL2) | **not yet measured** | | |

Measure on your own machine with `bash scripts/bench.sh`. It runs the tests, the evaluation and the latency benchmark, and writes the results under `docs/eval/`. Docker image: about 280 MB (python:3.12-slim).

## Limitations

- One package type (rooftop units) and a fixed parameter vocabulary ([spectrace/params.py](spectrace/params.py)). Non-numeric requirements such as "BACnet compatible" are not extracted.
- No OCR. Scanned pages are detected and flagged, never read.
- Rating conditions ("at 95 °F ambient") are shown in the citation but not compared.
- Only a value at or after its label counts. A sentence like "1,350 lb operating weight" goes to review.
- Decision support only: no approval, compliance certification or procurement decision.

## Repository

| Path | Contents |
|---|---|
| `spectrace/` | engine (`pdftext`, `units`, `params`, `extract`, `compare`), `report`, `server` (stdlib HTTP), `evaluate`, CLI |
| `fixtures/` | synthetic PDFs and `labels.json`; regenerate with `python -m spectrace fixtures` |
| `tests/` | pytest: units, extraction, every fail-closed rule, server, no false passes on the fixtures |
| `docs/` | [roadmap](docs/ROADMAP.md), [MVP](docs/MVP.md), [test plan and results](docs/TEST-PLAN.md), [jury review](docs/JURY-REVIEW.md), [market research](docs/MARKET-RESEARCH.md), [demo script](docs/DEMO.md), [deliverables](docs/DELIVERABLES.md) |

Event: [Kaya rules](https://kaya-ai-grand-challenge.devpost.com/rules), Dec 6, 11:45 p.m. IST. Working repo and demo required, and each entry must name its model and cost per run (here: none, $0.00). Submitting is a separate decision for the project owner.

MIT licensed. See [LICENSE](LICENSE). All documents in `fixtures/` are invented. "Northwind Climate" and its model numbers are not real products.
