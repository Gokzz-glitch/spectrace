"""PDF -> positioned text segments.

A *row* is a set of words sharing a baseline. A row is split into *segments*
wherever the horizontal gap between words is large (column or table-cell
boundary). Each segment keeps its page number and bounding box so every
finding can point at the exact place it came from.

Pages with an image but (almost) no text layer are reported as unreadable:
SpecTrace does not OCR in the default path, it refuses to guess.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field, asdict

import pdfplumber

ROW_TOL = 3.0          # pt; words whose tops differ less than this share a row
GAP_FACTOR = 2.2       # gap > GAP_FACTOR * median char width => new segment
MIN_TEXT_CHARS = 25    # fewer chars on a page with images => unreadable


@dataclass
class Segment:
    page: int                      # 1-based
    row: int                       # row index within page
    col: int                       # segment index within row
    text: str
    bbox: tuple[float, float, float, float]   # x0, top, x1, bottom (pt)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Document:
    path: str
    sha256: str
    pages: int
    page_sizes: list[tuple[float, float]]
    segments: list[Segment]
    unreadable_pages: list[int] = field(default_factory=list)

    def rows(self):
        """Yield (page, row, [segments]) in reading order."""
        cur: list[Segment] = []
        for s in self.segments:
            if cur and (s.page, s.row) != (cur[0].page, cur[0].row):
                yield cur[0].page, cur[0].row, cur
                cur = []
            cur.append(s)
        if cur:
            yield cur[0].page, cur[0].row, cur


def file_sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def _rows_from_words(words: list[dict]) -> list[list[dict]]:
    words = sorted(words, key=lambda w: (round(w["top"], 1), w["x0"]))
    rows: list[list[dict]] = []
    for w in words:
        if rows and abs(rows[-1][0]["top"] - w["top"]) <= ROW_TOL:
            rows[-1].append(w)
        else:
            rows.append([w])
    for r in rows:
        r.sort(key=lambda w: w["x0"])
    return rows


def _split_row(row: list[dict]) -> list[list[dict]]:
    widths = [(w["x1"] - w["x0"]) / max(len(w["text"]), 1) for w in row]
    widths.sort()
    cw = widths[len(widths) // 2] if widths else 5.0
    segs: list[list[dict]] = [[row[0]]]
    for prev, w in zip(row, row[1:]):
        if w["x0"] - prev["x1"] > GAP_FACTOR * cw * 2:
            segs.append([w])
        else:
            segs[-1].append(w)
    return segs


def load(path: str) -> Document:
    segments: list[Segment] = []
    unreadable: list[int] = []
    sizes: list[tuple[float, float]] = []
    with pdfplumber.open(path) as pdf:
        for pno, page in enumerate(pdf.pages, start=1):
            sizes.append((float(page.width), float(page.height)))
            words = page.extract_words(keep_blank_chars=False, use_text_flow=False, x_tolerance=1.5)
            nchars = sum(len(w["text"]) for w in words)
            if nchars < MIN_TEXT_CHARS:
                if page.images or nchars == 0:
                    unreadable.append(pno)
                if nchars == 0:
                    continue
            for ri, row in enumerate(_rows_from_words(words)):
                for ci, seg in enumerate(_split_row(row)):
                    text = " ".join(w["text"] for w in seg)
                    bbox = (min(w["x0"] for w in seg), min(w["top"] for w in seg),
                            max(w["x1"] for w in seg), max(w["bottom"] for w in seg))
                    segments.append(Segment(pno, ri, ci, text, tuple(round(v, 1) for v in bbox)))
        npages = len(pdf.pages)
    return Document(path, file_sha256(path), npages, sizes, segments, unreadable)
