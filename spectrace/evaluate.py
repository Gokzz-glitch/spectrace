"""Score SpecTrace and the keyword baseline against hand labels."""
from __future__ import annotations

import json
import os
import platform
import time

from . import __version__
from .compare import compare, keyword_baseline
from .extract import extract
from .pdftext import load

VERDICTS = ("meets", "deviates", "missing", "needs_review")


def _metrics(rows: list[dict], key: str) -> dict:
    n = len(rows)
    not_meets = [r for r in rows if r["truth"] != "meets"]
    fp = [r for r in not_meets if r[key] == "meets"]
    correct = [r for r in rows if r[key] == r["truth"]]
    decided = [r for r in rows if r[key] != "needs_review"]
    decided_ok = [r for r in decided if r[key] == r["truth"]]
    dev = [r for r in rows if r["truth"] == "deviates"]
    dev_caught = [r for r in dev if r[key] == "deviates"]
    out = {
        "rows": n,
        "false_pass": len(fp),
        "false_pass_rate": len(fp) / len(not_meets) if not_meets else 0.0,
        "accuracy": len(correct) / n if n else 0.0,
        "decided": len(decided),
        "accuracy_when_decided": len(decided_ok) / len(decided) if decided else 0.0,
        "review_rate": 1 - len(decided) / n if n else 0.0,
        "deviations": len(dev),
        "deviations_caught": len(dev_caught),
        "false_pass_rows": [f'{r["packet"]}/{r["key"]}' for r in fp],
    }
    if key == "pred":
        cited = [r for r in rows if r["truth_page"] and r["pred_pages"]]
        ok = [r for r in cited if r["truth_page"] in r["pred_pages"]]
        out["citations_checked"] = len(cited)
        out["citation_correct"] = len(ok) / len(cited) if cited else 0.0
    return out


def run(fixtures: str, splits: tuple[str, ...] | None = None) -> dict:
    labels = json.load(open(os.path.join(fixtures, "labels.json")))
    t0 = time.perf_counter()
    spec = load(os.path.join(fixtures, labels["spec"]))
    reqs = extract(spec)
    t_spec = time.perf_counter() - t0
    by_key = {r.key: r for r in reqs}
    rows: list[dict] = []
    timings = {}
    for name, pk in labels["packets"].items():
        if splits and pk["split"] not in splits:
            continue
        t1 = time.perf_counter()
        doc = load(os.path.join(fixtures, pk["file"]))
        findings = compare(reqs, doc)
        timings[name] = (time.perf_counter() - t1) * 1000
        base = keyword_baseline(reqs, doc)
        fmap = {f.req.key: (f, b) for f, b in zip(findings, base)}
        for key, lab in pk["rows"].items():
            if key not in by_key:
                rows.append(dict(packet=name, split=pk["split"], key=key, truth=lab["truth"],
                                 truth_page=lab["page"], pred="missing_requirement", base="missing",
                                 pred_pages=[], reason="requirement not extracted from spec"))
                continue
            f, b = fmap[key]
            rows.append(dict(packet=name, split=pk["split"], key=key, truth=lab["truth"],
                             truth_page=lab["page"], pred=f.verdict, base=b,
                             pred_pages=sorted({e.page for e in f.evidence}), reason=f.reason))
    groups: dict[str, list[dict]] = {}
    for r in rows:
        groups.setdefault(r["split"], []).append(r)
    held = [r for r in rows if r["split"] != "dev"]
    result = {
        "engine_version": __version__,
        "model": "none (deterministic rules)",
        "cost_per_run_usd": 0.0,
        "machine": f"{platform.system()} {platform.machine()} / Python {platform.python_version()}",
        "requirements_extracted": len(reqs),
        "spec_ms": round(t_spec * 1000, 1),
        "packet_ms": {k: round(v, 1) for k, v in timings.items()},
        "by_split": {k: {"spectrace": _metrics(v, "pred"), "keyword_baseline": _metrics(v, "base")}
                     for k, v in groups.items()},
        "all_heldout": {"spectrace": _metrics(held, "pred"), "keyword_baseline": _metrics(held, "base")}
        if held else {},
        "errors": [r for r in rows if r["pred"] != r["truth"]],
    }
    return result


def to_markdown(res: dict) -> str:
    def pct(x):
        return f"{100 * x:.0f}%"

    lines = [
        f"Engine {res['engine_version']} · model: {res['model']} · cost per run: ${res['cost_per_run_usd']:.2f} · "
        f"{res['machine']}",
        f"Spec parse: {res['spec_ms']} ms, {res['requirements_extracted']} requirements. "
        f"Per-packet check: " + ", ".join(f"{k} {v} ms" for k, v in res["packet_ms"].items()),
        "",
        "| Split | System | Rows | False passes | False-pass rate | Accuracy | Accuracy when decided | Sent to review | Deviations caught | Citation correct |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    order = list(res["by_split"].items())
    if res.get("all_heldout"):
        order.append(("all held-out", res["all_heldout"]))
    for split, sysd in order:
        for sysname, m in sysd.items():
            cit = pct(m["citation_correct"]) + f" ({m['citations_checked']})" if "citation_correct" in m else "n/a"
            lines.append(
                f"| {split} | {sysname} | {m['rows']} | {m['false_pass']} | {pct(m['false_pass_rate'])} | "
                f"{pct(m['accuracy'])} | {pct(m['accuracy_when_decided'])} | {pct(m['review_rate'])} | "
                f"{m['deviations_caught']}/{m['deviations']} | {cit} |")
    if res["errors"]:
        lines += ["", "SpecTrace rows that differ from the label:", "",
                  "| Packet | Parameter | Label | SpecTrace | Reason |", "|---|---|---|---|---|"]
        for r in res["errors"]:
            lines.append(f"| {r['packet']} | {r['key']} | {r['truth']} | {r['pred']} | {r['reason']} |")
    return "\n".join(lines)
