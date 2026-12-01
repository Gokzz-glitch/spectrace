"""Run a check, persist it, and render it (JSON, CSV, standalone HTML, evidence crops)."""
from __future__ import annotations

import base64
import csv
import hashlib
import html
import io
import json
import os
import shutil
import time

import pdfplumber

from . import __version__
from .compare import compare, keyword_baseline
from .extract import extract
from .pdftext import load

VERDICT_ORDER = ("deviates", "missing", "needs_review", "meets")
VERDICT_LABEL = {"meets": "Meets", "deviates": "Deviates", "missing": "Missing", "needs_review": "Needs review"}


def run_id(spec_sha: str, sub_sha: str) -> str:
    return hashlib.sha256(f"{spec_sha}:{sub_sha}:{__version__}".encode()).hexdigest()[:16]


def check(spec_path: str, sub_path: str, runs_dir: str | None = None,
          names: tuple[str, str] | None = None) -> dict:
    """Check one submittal against one spec. If runs_dir is given, persist inputs + result."""
    t0 = time.perf_counter()
    spec = load(spec_path)
    sub = load(sub_path)
    reqs = extract(spec)
    findings = compare(reqs, sub)
    base = keyword_baseline(reqs, sub)
    elapsed = (time.perf_counter() - t0) * 1000
    rid = run_id(spec.sha256, sub.sha256)
    counts = {v: 0 for v in VERDICT_ORDER}
    for f in findings:
        counts[f.verdict] += 1
    result = {
        "run_id": rid,
        "engine_version": __version__,
        "model": "none (deterministic rules)",
        "cost_usd": 0.0,
        "elapsed_ms": round(elapsed, 1),
        "spec": {"name": (names or (None,))[0] or os.path.basename(spec_path), "sha256": spec.sha256, "pages": spec.pages,
                 "unreadable_pages": spec.unreadable_pages},
        "submittal": {"name": (names or (None, None))[1] or os.path.basename(sub_path), "sha256": sub.sha256, "pages": sub.pages,
                      "unreadable_pages": sub.unreadable_pages},
        "counts": counts,
        "findings": [dict(f.to_dict(), baseline=b) for f, b in zip(findings, base)],
        "disclaimer": "Decision support only. Not an approval, compliance certification or procurement decision.",
    }
    if runs_dir:
        d = os.path.join(runs_dir, rid)
        os.makedirs(d, exist_ok=True)
        if os.path.abspath(spec_path) != os.path.abspath(os.path.join(d, "spec.pdf")):
            shutil.copyfile(spec_path, os.path.join(d, "spec.pdf"))
        if os.path.abspath(sub_path) != os.path.abspath(os.path.join(d, "submittal.pdf")):
            shutil.copyfile(sub_path, os.path.join(d, "submittal.pdf"))
        with open(os.path.join(d, "report.json"), "w") as f:
            json.dump(result, f, indent=1, ensure_ascii=False)
    return result


# ------------------------------------------------------------- evidence
def evidence_png(pdf_path: str, page: int, bbox: tuple | None, resolution: int = 110) -> bytes:
    """PNG of a horizontal band of the page around bbox, with bbox highlighted."""
    with pdfplumber.open(pdf_path) as pdf:
        if page < 1 or page > len(pdf.pages):
            raise ValueError("page out of range")
        pg = pdf.pages[page - 1]
        w, h = float(pg.width), float(pg.height)
        if bbox:
            x0, top, x1, bot = (float(v) for v in bbox)
            band = (0, max(0.0, top - 70), w, min(h, bot + 70))
        else:
            band = (0, 0, w, h)
        img = pg.crop(band).to_image(resolution=resolution)
        if bbox:
            img.draw_rect((x0 - 3, top - 3, x1 + 3, bot + 3), stroke="#d9480f", fill=(255, 212, 59, 70),
                          stroke_width=3)
        buf = io.BytesIO()
        (img.annotated if bbox else img.original).save(buf, format="PNG")
        return buf.getvalue()


# --------------------------------------------------------------- exports
def to_csv(result: dict) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "parameter", "requirement", "verdict", "reason", "submittal_value_in_spec_unit",
                "spec_page", "spec_text", "submittal_page", "submittal_text", "keyword_baseline"])
    for f in result["findings"]:
        sub = f["submittal"][0] if f["submittal"] else {}
        w.writerow([f["id"], f["parameter"], f["requirement"], f["verdict"], f["reason"], f["converted"],
                    f["spec"]["page"], f["spec"]["verbatim"], sub.get("page", ""), sub.get("verbatim", ""),
                    f["baseline"]])
    return buf.getvalue()


def _b64(png: bytes) -> str:
    return "data:image/png;base64," + base64.b64encode(png).decode()


def to_html(result: dict, spec_path: str, sub_path: str) -> str:
    """Standalone report with embedded evidence crops (no server needed)."""
    e = html.escape
    rows = []
    for f in result["findings"]:
        spec_img = _b64(evidence_png(spec_path, f["spec"]["page"], f["spec"]["bbox"], 90))
        sub_imgs = "".join(
            f'<figure><img src="{_b64(evidence_png(sub_path, s["page"], s["bbox"], 90))}" alt="submittal p.{s["page"]}">'
            f'<figcaption>Submittal p.{s["page"]}: {e(s["verbatim"])}</figcaption></figure>'
            for s in f["submittal"][:2])
        if not sub_imgs:
            sub_imgs = '<p class="none">No submittal evidence. Searched every page with a text layer.</p>'
        rows.append(f"""
<details class="row v-{f['verdict']}">
<summary><span class="id">{e(f['id'])}</span><span class="param">{e(f['parameter'])}</span>
<span class="req">{e(f['requirement'])}</span><span class="badge {f['verdict']}">{VERDICT_LABEL[f['verdict']]}</span>
<span class="reason">{e(f['reason'])}</span></summary>
<div class="ev"><figure><img src="{spec_img}" alt="spec p.{f['spec']['page']}">
<figcaption>Spec p.{f['spec']['page']}: {e(f['spec']['verbatim'])}</figcaption></figure>{sub_imgs}</div>
</details>""")
    c = result["counts"]
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>SpecTrace report {e(result['run_id'])}</title>
<style>{REPORT_CSS}</style></head><body><main>
<h1>SpecTrace review</h1>
<p class="meta">{e(result['spec']['name'])} vs {e(result['submittal']['name'])} · run {e(result['run_id'])} ·
engine {e(result['engine_version'])} · model: {e(result['model'])} · cost ${result['cost_usd']:.2f} ·
{result['elapsed_ms']} ms</p>
<p class="counts"><span class="badge deviates">{c['deviates']} deviates</span>
<span class="badge missing">{c['missing']} missing</span>
<span class="badge needs_review">{c['needs_review']} needs review</span>
<span class="badge meets">{c['meets']} meets</span></p>
{''.join(rows)}
<p class="disclaimer">{e(result['disclaimer'])}</p>
</main></body></html>"""


REPORT_CSS = """
:root{--bg:#fff;--fg:#1d2433;--muted:#5b6475;--line:#e3e6ec;--card:#f7f8fa}
@media (prefers-color-scheme:dark){:root{--bg:#12151c;--fg:#e8ebf1;--muted:#9aa3b5;--line:#2a303c;--card:#1a1e27}}
body{background:var(--bg);color:var(--fg);font:15px/1.45 system-ui,-apple-system,Segoe UI,sans-serif;margin:0}
main{max-width:1100px;margin:0 auto;padding:24px 16px}
h1{margin:0 0 4px;font-size:22px}.meta{color:var(--muted);font-size:13px;margin:0 0 12px}
.counts{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 16px}
.badge{display:inline-block;border-radius:999px;padding:2px 10px;font-size:12px;font-weight:600;white-space:nowrap}
.meets{background:#d3f9d8;color:#1b5e20}.deviates{background:#ffe3e3;color:#a61e1e}
.missing{background:#fff0d6;color:#8a4b00}.needs_review{background:#e7e5ff;color:#3b2fa0}
details.row{border:1px solid var(--line);border-radius:10px;margin:6px 0;background:var(--card)}
details.row summary{display:grid;grid-template-columns:44px 1.2fr 1fr 110px 2.4fr;gap:10px;align-items:center;
padding:10px 12px;cursor:pointer;list-style:none}
details.row summary::-webkit-details-marker{display:none}
.id{color:var(--muted);font-variant-numeric:tabular-nums}.param{font-weight:600}.reason{font-size:13px;color:var(--muted)}
.ev{display:grid;grid-template-columns:1fr 1fr;gap:12px;padding:0 12px 12px}
figure{margin:0}figure img{width:100%;border:1px solid var(--line);border-radius:6px;background:#fff}
figcaption{font-size:12px;color:var(--muted);margin-top:4px}.none{color:var(--muted);font-size:13px}
.disclaimer{color:var(--muted);font-size:12px;margin-top:18px}
@media (max-width:720px){details.row summary{grid-template-columns:36px 1fr 100px}.req,.reason{grid-column:2/4}
.ev{grid-template-columns:1fr}}
"""
