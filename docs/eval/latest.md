Engine 0.1.0 · model: none (deterministic rules) · cost per run: $0.00 · Linux x86_64 / Python 3.13.18
Spec parse: 82.8 ms, 15 requirements. Per-packet check: A 38.9 ms, B 26.4 ms, C 40.6 ms, D 9.8 ms, E 13.7 ms, F 30.5 ms

| Split | System | Rows | False passes | False-pass rate | Accuracy | Accuracy when decided | Sent to review | Deviations caught | Citation correct |
|---|---|---|---|---|---|---|---|---|---|
| dev | spectrace | 15 | 0 | 0% | 100% | 100% | 0% | 4/4 | 100% (14) |
| dev | keyword_baseline | 15 | 4 | 80% | 73% | 73% | 0% | 0/4 | n/a |
| heldout-1 | spectrace | 45 | 0 | 0% | 78% | 100% | 29% | 4/4 | 100% (33) |
| heldout-1 | keyword_baseline | 45 | 7 | 78% | 62% | 62% | 0% | 0/4 | n/a |
| heldout-2 | spectrace | 30 | 0 | 0% | 93% | 100% | 7% | 7/7 | 100% (30) |
| heldout-2 | keyword_baseline | 30 | 7 | 100% | 77% | 77% | 0% | 0/7 | n/a |
| all held-out | spectrace | 75 | 0 | 0% | 84% | 100% | 20% | 11/11 | 100% (63) |
| all held-out | keyword_baseline | 75 | 14 | 88% | 68% | 68% | 0% | 0/11 | n/a |

SpecTrace rows that differ from the label:

| Packet | Parameter | Label | SpecTrace | Reason |
|---|---|---|---|---|
| D | cooling_capacity | meets | needs_review | Not found in the text layer; page(s) 2 have no text (scanned). Check manually. |
| D | heating_capacity | meets | needs_review | Not found in the text layer; page(s) 2 have no text (scanned). Check manually. |
| D | ieer | meets | needs_review | Not found in the text layer; page(s) 2 have no text (scanned). Check manually. |
| D | airflow | meets | needs_review | Not found in the text layer; page(s) 2 have no text (scanned). Check manually. |
| D | esp | meets | needs_review | Not found in the text layer; page(s) 2 have no text (scanned). Check manually. |
| D | sound | meets | needs_review | Not found in the text layer; page(s) 2 have no text (scanned). Check manually. |
| D | mca | meets | needs_review | Not found in the text layer; page(s) 2 have no text (scanned). Check manually. |
| D | weight | meets | needs_review | Not found in the text layer; page(s) 2 have no text (scanned). Check manually. |
| D | height | meets | needs_review | Not found in the text layer; page(s) 2 have no text (scanned). Check manually. |
| D | ambient_max | meets | needs_review | Not found in the text layer; page(s) 2 have no text (scanned). Check manually. |
| E | phase | meets | needs_review | Label found on p.1 (“Power Supply: 208-230 V / 3 / 60”) but no value in a recognised unit. |
| E | frequency | meets | needs_review | Label found on p.1 (“Power Supply: 208-230 V / 3 / 60”) but no value in a recognised unit. |
