# Held-out-2 (packets E, F): first run, labels written before this run, engine unchanged

Engine 0.1.0 · model: none (deterministic rules) · cost per run: $0.00 · Linux x86_64 / Python 3.13.18
Spec parse: 58.6 ms, 15 requirements. Per-packet check: E 26.0 ms, F 35.6 ms

| Split | System | Rows | False passes | False-pass rate | Accuracy | Accuracy when decided | Sent to review | Deviations caught | Citation correct |
|---|---|---|---|---|---|---|---|---|---|
| heldout-2 | spectrace | 30 | 2 | 29% | 63% | 73% | 13% | 5/7 | 100% (29) |
| heldout-2 | keyword_baseline | 30 | 7 | 100% | 73% | 73% | 0% | 0/7 | n/a |
| all held-out | spectrace | 30 | 2 | 29% | 63% | 73% | 13% | 5/7 | 100% (29) |
| all held-out | keyword_baseline | 30 | 7 | 100% | 73% | 73% | 0% | 0/7 | n/a |

SpecTrace rows that differ from the label:

| Packet | Parameter | Label | SpecTrace | Reason |
|---|---|---|---|---|
| E | phase | meets | needs_review | Label found on p.1 (“ELECTRICAL / PHYSICAL”) but no value in a recognised unit. |
| E | frequency | meets | needs_review | Label found on p.1 (“ELECTRICAL / PHYSICAL”) but no value in a recognised unit. |
| E | ambient_max | meets | missing | No max ambient operating temperature found in 1 submittal page(s). |
| F | model | meets | needs_review | p.1 “NWC-RT08-460” differs from basis of design NWC-RT10-460; 'or approved equal' needs engineer review. |
| F | cooling_capacity | meets | deviates | p.1: 8.0 tons = 28.13 kW < 35 kW. |
| F | heating_capacity | meets | deviates | p.1: 25 kW < 30 kW. |
| F | ieer | meets | needs_review | Label found on p.1 (“IEER”) but no value in a recognised unit. |
| F | airflow | meets | deviates | p.1: 3,200 cfm < 4,000 cfm. |
| F | esp | meets | deviates | p.1: 0.7 in. w.c. < 0.8 in. w.c. |
| F | sound | deviates | meets | p.1: 62 dBA ≤ 65 dBA. |
| F | mca | deviates | meets | p.1: 33 A ≤ 40 A. |
