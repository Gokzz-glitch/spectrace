"""Specification PDF -> requirement checklist.

Rule-based and deterministic. A requirement is a spec item (enumerated
paragraph, wrapped lines joined) that names a known parameter and states a
value. Items that name a parameter but state no checkable value are kept as
requirements with op="unstated" so they show up for human review instead of
silently disappearing.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, asdict, field

from .params import PARAMS, BY_KEY, ELECTRICAL_KEYS, first_phrase, phrase_hit
from .pdftext import Document
from .units import find_quantities, Quantity, UNITS, to_si

ENUM_RE = re.compile(r"^\s*(?:[A-Z]|\d{1,2}|[a-z])[.)]\s+")
HEADING_RE = re.compile(r"^\s*(?:PART\s+\d|\d+\.\d+\s+[A-Z][A-Z ]+$|SECTION\s)")

GE = ("not less than", "no less than", "at least", "minimum of", "minimum", "min.", ">=", "or greater", "or more")
LE = ("not to exceed", "not more than", "no more than", "not exceeding", "maximum of", "maximum", "max.", "<=", "or less")


@dataclass
class Requirement:
    id: str
    key: str
    label: str
    op: str                         # >= <= == range nominal text unstated
    value: float | None = None
    value_hi: float | None = None
    unit: str | None = None
    si: float | None = None
    si_hi: float | None = None
    text_value: str | None = None
    page: int = 0
    bbox: tuple = ()
    verbatim: str = ""
    allows_equal: bool = False

    def to_dict(self) -> dict:
        return asdict(self)

    def describe(self) -> str:
        from .units import fmt
        if self.op == "text":
            return self.text_value or ""
        if self.op == "unstated":
            return "value not stated"
        if self.op == "range":
            return f"{fmt(self.value)}–{fmt(self.value_hi)} {self.unit}"
        sym = {">=": "≥", "<=": "≤", "==": "=", "nominal": "≈"}[self.op]
        return f"{sym} {fmt(self.value)} {self.unit}"


@dataclass
class _Item:
    page: int
    text: str
    bbox: list = field(default_factory=list)


def _items(doc: Document) -> list[_Item]:
    items: list[_Item] = []
    prev_bottom = None
    prev_page = None
    for page, _row, segs in doc.rows():
        text = " ".join(s.text for s in segs)
        x0 = min(s.bbox[0] for s in segs); top = min(s.bbox[1] for s in segs)
        x1 = max(s.bbox[2] for s in segs); bot = max(s.bbox[3] for s in segs)
        new_item = (
            not items
            or page != prev_page
            or ENUM_RE.match(text)
            or HEADING_RE.match(text)
            or (prev_bottom is not None and top - prev_bottom > 6.0)
        )
        if new_item:
            items.append(_Item(page, text, [x0, top, x1, bot]))
        else:
            it = items[-1]
            it.text += " " + text
            it.bbox = [min(it.bbox[0], x0), min(it.bbox[1], top), max(it.bbox[2], x1), max(it.bbox[3], bot)]
        prev_bottom, prev_page = bot, page
    return items


def _mask_params(text: str) -> str:
    """Blank out parameter names so 'Minimum circuit ampacity' is not read as a comparator."""
    out = text
    for p in PARAMS:
        for ph in p.phrases + p.weak + p.exclude:
            out = re.sub(r"(?<![A-Za-z])" + re.escape(ph) + r"(?![A-Za-z])",
                         lambda m: "#" * len(m.group(0)), out, flags=re.IGNORECASE)
    return out


def _op(text: str) -> tuple[str | None, str]:
    """Return (op, text with comparator phrase removed)."""
    low = _mask_params(text).lower()
    if re.search(r"\bbetween\b", low):
        return "range", text
    for op, phrases in ((">=", GE), ("<=", LE)):
        for ph in phrases:
            m = re.search(r"(?<![a-z])" + re.escape(ph) + r"(?![a-z])", low)
            if m:
                return op, text[:m.start()] + " " + text[m.end():]
    return None, text


_RANGE_RE = re.compile(
    r"(-?\d[\d,]*(?:\.\d+)?)\s*(?:and|to|–|-)\s*(-?\d[\d,]*(?:\.\d+)?)\s*([^\s,;.]+(?:\s?[A-Za-z.]+)?)"
)


def _range(text: str, dimension: str) -> tuple[Quantity, Quantity] | None:
    qs = [q for q in find_quantities(text) if q.dimension == dimension]
    if len(qs) >= 2:
        return qs[0], qs[1]
    # "between 440 and 480 V": first number carries the second number's unit
    if len(qs) == 1:
        q = qs[0]
        m = re.search(r"(-?\d[\d,]*(?:\.\d+)?)\s*(?:and|to|–)\s*$", text[:q.start])
        if m:
            v = float(m.group(1).replace(",", ""))
            lo = Quantity(v, q.unit, q.dimension, to_si(v, q.unit), m.group(0), m.start(), m.end())
            return lo, q
    return None


def _strip_label(text: str) -> str:
    return ENUM_RE.sub("", text).strip()


def extract(doc: Document) -> list[Requirement]:
    reqs: list[Requirement] = []

    def add(**kw):
        reqs.append(Requirement(id=f"R{len(reqs) + 1:02d}", **kw))

    for it in _items(doc):
        text = it.text
        if HEADING_RE.match(text):
            continue
        body = _strip_label(text)
        op, stripped = _op(body)
        qs = find_quantities(stripped)
        common = dict(page=it.page, bbox=tuple(round(v, 1) for v in it.bbox), verbatim=body)
        used_dims: set[str] = set()

        for p in PARAMS:
            if p.key in ELECTRICAL_KEYS:
                continue
            ph = first_phrase(body, p.phrases)
            if not ph or any(phrase_hit(body, x) for x in p.exclude if x not in p.phrases):
                continue
            if p.kind == "text":
                m = re.search(p.pattern, body)
                if m:
                    add(key=p.key, label=p.label, op="text", text_value=m.group(0),
                        allows_equal=p.allows_equal or bool(re.search(r"approved equal", body, re.I)), **common)
                    used_dims.add("text:" + p.key)
                continue
            if p.dimension in used_dims:
                continue
            if op == "range":
                r = _range(stripped, p.dimension)
                if r:
                    lo, hi = r
                    add(key=p.key, label=p.label, op="range", value=lo.value, value_hi=from_unit(hi, lo.unit),
                        unit=lo.unit, si=lo.si, si_hi=hi.si, **common)
                    used_dims.add(p.dimension)
                    continue
            match = next((q for q in qs if q.dimension == p.dimension), None)
            if match is None:
                # names the parameter, no checkable value: keep for review
                label_part = body.split(":")[0] if ":" in body else ""
                if label_part and phrase_hit(label_part, ph) and not any(
                        q.dimension in _neighbors(p.dimension) for q in qs):
                    add(key=p.key, label=p.label, op="unstated", **common)
                continue
            add(key=p.key, label=p.label, op=op or "nominal", value=match.value, unit=match.unit,
                si=match.si, **common)
            used_dims.add(p.dimension)

        # electrical characteristics: one requirement per dimension present
        if first_phrase(body, BY_KEY["voltage"].phrases[:3]) or any(
                q.dimension in ("voltage", "phase", "frequency") for q in qs) and first_phrase(
                body, ("voltage", "phase", "frequency", "electrical")):
            for k in ELECTRICAL_KEYS:
                p = BY_KEY[k]
                match = next((q for q in qs if q.dimension == p.dimension), None)
                if match and p.dimension not in used_dims:
                    add(key=k, label=p.label, op=op or "==", value=match.value, unit=match.unit,
                        si=match.si, **common)
                    used_dims.add(p.dimension)
    return reqs


def from_unit(q: Quantity, unit: str) -> float:
    from .units import from_si
    return from_si(q.si, unit)


def _neighbors(dim: str) -> tuple[str, ...]:
    return NEAR.get(dim, ())


# dimensions that are easy to confuse with each other but not convertible
NEAR: dict[str, tuple[str, ...]] = {
    "sound_a": ("sound_unweighted",),
    "sound_unweighted": ("sound_a",),
    "ieer": ("eer", "seer"),
    "eer": ("ieer", "seer"),
    "seer": ("eer", "ieer"),
}
