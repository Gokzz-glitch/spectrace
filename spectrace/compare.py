"""Requirement checklist x supplier submittal -> per-row verdicts.

Verdicts: meets | deviates | missing | needs_review.

Fail-closed rules (the only path to "meets" is a single, unambiguous,
unit-compatible value found in a readable text layer):
  * conflicting values for the same parameter          -> needs_review
  * only a generic label found ("weight" vs "operating weight") -> needs_review
  * label found, value in an incompatible unit (dB vs dBA)       -> needs_review
  * nothing found but some pages have no text layer (scans)      -> needs_review
  * model differs from basis of design ("or approved equal")     -> needs_review
  * spec states no checkable value                                -> needs_review
"""
from __future__ import annotations

import re
from dataclasses import dataclass, asdict, field

from .extract import Requirement, NEAR
from .params import BY_KEY, Param, first_phrase, phrase_hit, any_param_phrase, normalize_id
from .pdftext import Document, Segment
from .units import find_quantities, from_si, fmt, Quantity

REL_TOL = 1e-6
NOMINAL_TOL = 0.01


@dataclass
class Evidence:
    page: int
    bbox: tuple
    verbatim: str
    value_raw: str = ""
    value: float | None = None
    unit: str | None = None
    si: float | None = None
    text_value: str | None = None
    strength: str = "strong"        # strong | weak | near | label
    multi: bool = False             # one of several values on the same table row
    column: int | None = None       # table column picked via the basis-of-design model

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Finding:
    req: Requirement
    verdict: str
    reason: str
    evidence: list[Evidence] = field(default_factory=list)
    converted: str = ""             # submittal value expressed in the spec unit

    def to_dict(self) -> dict:
        return {
            "id": self.req.id,
            "parameter": self.req.label,
            "key": self.req.key,
            "requirement": self.req.describe(),
            "verdict": self.verdict,
            "reason": self.reason,
            "converted": self.converted,
            "spec": {"page": self.req.page, "bbox": self.req.bbox, "verbatim": self.req.verbatim},
            "submittal": [e.to_dict() for e in self.evidence],
            "req": self.req.to_dict(),
        }


def _union(a: tuple, b: tuple) -> tuple:
    return (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))


def _value_in(text: str, p: Param, after: int = 0, phrase_start: int = 0):
    """Return (match, near_misses) for param p in text.

    Only values that start after the parameter label, or overlap it
    ("IEER 14.2", "3-phase"), count. A value that sits *before* the label
    belongs to some other parameter in prose ("9.5 tons ... heating output").
    """
    if p.kind == "text":
        m = re.search(p.pattern, text[after:])
        if m:
            return m.group(0), []
        m = re.search(p.pattern, text)
        return (m.group(0) if m else None), []
    qs = [q for q in find_quantities(text) if q.end > phrase_start]
    hit = next((q for q in qs if q.dimension == p.dimension and q.start >= after), None) or \
        next((q for q in qs if q.dimension == p.dimension and q.start < after), None)
    near = [q for q in qs if q.dimension in NEAR.get(p.dimension, ())]
    return hit, near


def _first_param_pos(text: str) -> int:
    from .params import PARAMS
    pos = len(text)
    for q in PARAMS:
        for ph in q.phrases + q.weak + q.exclude:
            m = phrase_hit(text, ph)
            if m and m.start() < pos:
                pos = m.start()
    return pos


RATIO_UNITS = {"ieer": "IEER", "eer": "EER", "seer": "SEER"}


def _bare_ratio(text: str, p: Param):
    """'14.6' alone in the value cell of an IEER row: the unit is the label."""
    unit = RATIO_UNITS.get(p.dimension or "")
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*", text)
    if not unit or not m:
        return None
    v = float(m.group(1))
    return Quantity(v, unit, p.dimension, v, m.group(1), 0, len(text))


def _is_heading(text: str) -> bool:
    return text.isupper() and not re.search(r"\d", text)


def model_column(doc: Document, model: str | None) -> int | None:
    """In a multi-model table, the cell offset of the basis-of-design model."""
    if not model:
        return None
    p = BY_KEY["model"]
    target = normalize_id(model)
    for _page, _row, segs in doc.rows():
        for i, s in enumerate(segs):
            if not first_phrase(s.text, p.phrases):
                continue
            ids = [(j, normalize_id(m.group(0))) for j, t in enumerate(segs[i + 1:], start=1)
                   for m in [re.search(p.pattern, t.text)] if m]
            if len(ids) > 1:
                for j, v in ids:
                    if v == target:
                        return j
    return None


def find_evidence(doc: Document, p: Param, spec_phrase: str | None = None,
                  column: int | None = None) -> list[Evidence]:
    out: list[Evidence] = []
    phrases = p.phrases
    if spec_phrase and spec_phrase in phrases:
        # prefer the spec's own wording first, keep the rest as fallbacks
        phrases = (spec_phrase,) + tuple(x for x in phrases if x != spec_phrase)
    rows = list(doc.rows())
    for ri, (page, _row, segs) in enumerate(rows):
        for i, s in enumerate(segs):
            if any(phrase_hit(s.text, x) for x in p.exclude):
                continue
            strength = None
            ph = first_phrase(s.text, phrases)
            if ph:
                strength = "strong"
            elif p.weak and first_phrase(s.text, p.weak):
                ph = first_phrase(s.text, p.weak)
                strength = "weak"
            if not strength:
                continue
            picked = None
            m = phrase_hit(s.text, ph)
            val, near = _value_in(s.text, p, m.end(), m.start())
            bbox, verb = s.bbox, s.text
            if val is None and not near:
                # table row: label cell, value(s) in later cells on the same row
                cells = []
                for j, t in enumerate(segs[i + 1:], start=1):
                    if any_param_phrase(t.text):
                        break
                    v, n = _value_in(t.text, p)
                    if v is None and not n:
                        v = _bare_ratio(t.text, p)
                    if v is not None or n:
                        cells.append((j, t, v, n))
                picked = None
                if column is not None and len(cells) > 1:
                    sel = [c for c in cells if c[0] == column]
                    if sel:
                        cells, picked = sel, column
                if len(cells) == 1:
                    _, t, val, near = cells[0]
                    bbox, verb = _union(s.bbox, t.bbox), s.text + "  |  " + t.text
                elif len(cells) > 1:
                    # several values on one row (multi-model selection table): every
                    # cell becomes evidence; distinct values => needs_review downstream
                    for _, t, v, n in cells:
                        q = v if v is not None else n[0]
                        b, vb = _union(s.bbox, t.bbox), s.text + "  |  " + t.text
                        if isinstance(q, Quantity):
                            st = strength if v is not None else "near"
                            out.append(Evidence(page, b, vb, q.raw, q.value, q.unit, q.si, strength=st, multi=True))
                        else:
                            out.append(Evidence(page, b, vb, q, text_value=q, strength=strength, multi=True))
                    continue
            if val is None and not near and i == len(segs) - 1 and ri + 1 < len(rows) \
                    and rows[ri + 1][0] == page and len(rows[ri + 1][2]) >= 1:
                # prose wrapped onto the next line: "... heating output / of 120,000 Btu/h"
                nxt = rows[ri + 1][2][0]
                cut = _first_param_pos(nxt.text)
                v2, n2 = _value_in(nxt.text[:cut], p)
                if v2 is not None or n2:
                    val, near = v2, n2
                    bbox, verb = _union(s.bbox, nxt.bbox), s.text + " " + nxt.text
            if val is None and not near:
                if not _is_heading(s.text):
                    out.append(Evidence(page, s.bbox, s.text, strength="label"))
                continue
            if val is None:
                q = near[0]
                out.append(Evidence(page, bbox, verb, q.raw, q.value, q.unit, q.si, strength="near"))
            elif isinstance(val, Quantity):
                out.append(Evidence(page, bbox, verb, val.raw, val.value, val.unit, val.si, strength=strength,
                                    column=picked))
            else:
                out.append(Evidence(page, bbox, verb, val, text_value=val, strength=strength, column=picked))
    return out


def _same(a: float, b: float) -> bool:
    return abs(a - b) <= REL_TOL * max(abs(a), abs(b), 1e-12)


def _distinct(evs: list[Evidence], numeric: bool) -> list[Evidence]:
    uniq: list[Evidence] = []
    for e in evs:
        if numeric:
            if not any(_same(e.si, u.si) for u in uniq):
                uniq.append(e)
        else:
            if not any(normalize_id(e.text_value) == normalize_id(u.text_value) for u in uniq):
                uniq.append(e)
    return uniq


def _cite(e: Evidence) -> str:
    return f"p.{e.page} “{e.value_raw}”"


def judge(req: Requirement, doc: Document, column: int | None = None) -> Finding:
    p = BY_KEY[req.key]
    if req.op == "unstated":
        return Finding(req, "needs_review", "Spec names this parameter but states no checkable value.")

    spec_phrase = first_phrase(req.verbatim, p.phrases)
    evs = find_evidence(doc, p, spec_phrase, column)
    strong = [e for e in evs if e.strength == "strong"]
    weak = [e for e in evs if e.strength == "weak"]
    near = [e for e in evs if e.strength == "near"]
    label = [e for e in evs if e.strength == "label"]
    numeric = p.kind == "numeric"
    if spec_phrase:
        exact = [e for e in strong if phrase_hit(e.verbatim, spec_phrase)]
        if exact:
            strong = exact

    if not strong:
        if weak:
            return Finding(req, "needs_review",
                           f"Only a generic label found ({_cite(weak[0])}); spec asks for {req.label.lower()}.", weak)
        if near:
            e = near[0]
            return Finding(req, "needs_review",
                           f"Found {_cite(e)} but the unit ({e.unit}) is not convertible to {req.unit}.", near)
        if label:
            e = label[0]
            return Finding(req, "needs_review",
                           f"Label found on p.{e.page} (\u201c{e.verbatim[:60]}\u201d) but no value in a recognised unit.",
                           label[:1])
        if doc.unreadable_pages:
            pages = ", ".join(str(x) for x in doc.unreadable_pages)
            return Finding(req, "needs_review",
                           f"Not found in the text layer; page(s) {pages} have no text (scanned). Check manually.")
        return Finding(req, "missing", f"No {req.label.lower()} found in {doc.pages} submittal page(s).")

    uniq = _distinct(strong, numeric)
    if len(uniq) > 1:
        vals = "; ".join(_cite(e) for e in uniq)
        if all(e.multi for e in uniq):
            return Finding(req, "needs_review",
                           f"Row lists several values ({vals}); cannot tell which column was submitted.", uniq)
        return Finding(req, "needs_review", f"Conflicting values in submittal: {vals}.", uniq)

    e = uniq[0]
    support = [x for x in strong if (numeric and _same(x.si, e.si)) or
               (not numeric and normalize_id(x.text_value) == normalize_id(e.text_value))]
    if not numeric:
        if normalize_id(e.text_value) == normalize_id(req.text_value):
            return Finding(req, "meets", f"{_cite(e)} matches {req.text_value}.", support)
        if req.allows_equal:
            return Finding(req, "needs_review",
                           f"{_cite(e)} differs from basis of design {req.text_value}; "
                           "'or approved equal' needs engineer review.", support)
        return Finding(req, "deviates", f"{_cite(e)} does not match required {req.text_value}.", support)

    conv = from_si(e.si, req.unit)
    conv_s = f"{fmt(conv)} {req.unit}"
    same_unit = e.unit == req.unit
    shown = e.value_raw if same_unit else f"{e.value_raw} = {conv_s}"
    si, lo, hi = e.si, req.si, req.si_hi
    if req.op == ">=":
        ok = si >= lo or _same(si, lo)
        sym = "≥" if ok else "<"
    elif req.op == "<=":
        ok = si <= lo or _same(si, lo)
        sym = "≤" if ok else ">"
    elif req.op == "==":
        ok = _same(si, lo)
        sym = "=" if ok else "≠"
    elif req.op == "range":
        ok = (si >= lo or _same(si, lo)) and (si <= hi or _same(si, hi))
        sym = "within" if ok else "outside"
    elif req.op == "nominal":
        if abs(si - lo) <= NOMINAL_TOL * abs(lo):
            return Finding(req, "meets", f"p.{e.page}: {shown} ≈ {req.describe()[2:]} (spec states nominal value).",
                           support, conv_s)
        return Finding(req, "needs_review",
                       f"p.{e.page}: {shown} vs nominal {req.describe()[2:]}; spec gives no limit direction.",
                       support, conv_s)
    else:
        return Finding(req, "needs_review", f"Unsupported comparison '{req.op}'.", support, conv_s)

    target = req.describe()
    target = target[2:] if req.op in (">=", "<=", "==") else target
    reason = f"p.{e.page}: {shown} {sym} {target}".rstrip(".") + "."
    return Finding(req, "meets" if ok else "deviates", reason, support, conv_s)


def compare(reqs: list[Requirement], doc: Document) -> list[Finding]:
    bod = next((r.text_value for r in reqs if r.key == "model"), None)
    col = model_column(doc, bod)
    out = []
    for r in reqs:
        f = judge(r, doc, col)
        if any(e.column is not None for e in f.evidence):
            f.reason = f.reason.rstrip(".") + f" (value read from the {bod} column of a multi-model table)."
        out.append(f)
    return out


def keyword_baseline(reqs: list[Requirement], doc: Document) -> list[str]:
    """Naive reviewer shortcut: if the parameter name appears, call it met."""
    full = "\n".join(s.text for s in doc.segments)
    out = []
    for r in reqs:
        p = BY_KEY[r.key]
        out.append("meets" if first_phrase(full, p.phrases + p.weak) else "missing")
    return out
