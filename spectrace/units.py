"""Deterministic unit table and quantity parsing.

Every unit maps to (dimension, factor, offset) so that
    si_value = value * factor + offset
Comparisons are only ever made between quantities of the same dimension.
Units that look similar but are not convertible (dBA vs dB, IEER vs EER)
get different dimensions on purpose, so a mismatch surfaces as "needs review"
instead of a silent pass.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, asdict

# canonical unit -> (dimension, factor to SI-ish base, offset)
UNITS: dict[str, tuple[str, float, float]] = {
    # power (base W)
    "W": ("power", 1.0, 0.0),
    "kW": ("power", 1000.0, 0.0),
    "MW": ("power", 1e6, 0.0),
    "hp": ("power", 745.69987, 0.0),
    "Btu/h": ("power", 0.29307107, 0.0),
    "MBH": ("power", 293.07107, 0.0),
    "ton": ("power", 3516.8528, 0.0),  # ton of refrigeration
    # electrical
    "V": ("voltage", 1.0, 0.0),
    "kV": ("voltage", 1000.0, 0.0),
    "A": ("current", 1.0, 0.0),
    "Hz": ("frequency", 1.0, 0.0),
    "ph": ("phase", 1.0, 0.0),
    # sound: A-weighted and unweighted are NOT convertible
    "dBA": ("sound_a", 1.0, 0.0),
    "dB": ("sound_unweighted", 1.0, 0.0),
    # length (base m)
    "mm": ("length", 0.001, 0.0),
    "cm": ("length", 0.01, 0.0),
    "m": ("length", 1.0, 0.0),
    "in": ("length", 0.0254, 0.0),
    "ft": ("length", 0.3048, 0.0),
    # mass (base kg)
    "kg": ("mass", 1.0, 0.0),
    "lb": ("mass", 0.45359237, 0.0),
    # pressure (base Pa)
    "Pa": ("pressure", 1.0, 0.0),
    "kPa": ("pressure", 1000.0, 0.0),
    "psi": ("pressure", 6894.7573, 0.0),
    "bar": ("pressure", 1e5, 0.0),
    "in. w.c.": ("pressure", 249.08891, 0.0),
    # airflow (base m3/s)
    "m3/s": ("airflow", 1.0, 0.0),
    "m3/h": ("airflow", 1 / 3600.0, 0.0),
    "L/s": ("airflow", 0.001, 0.0),
    "cfm": ("airflow", 0.00047194745, 0.0),
    # temperature (base K)
    "°C": ("temperature", 1.0, 273.15),
    "°F": ("temperature", 5 / 9, 273.15 - 32 * 5 / 9),
    "K": ("temperature", 1.0, 0.0),
    # efficiency ratios. EER (Btu/W-h) and COP (W/W) are convertible.
    "EER": ("eer", 1.0, 0.0),
    "COP": ("eer", 3.412142, 0.0),
    "IEER": ("ieer", 1.0, 0.0),
    "SEER": ("seer", 1.0, 0.0),
    "%": ("percent", 1.0, 0.0),
}

# surface spelling -> canonical unit. Matched case-sensitively first, then
# case-insensitively for the entries marked in _CI.
ALIASES: dict[str, str] = {
    "W": "W", "watt": "W", "watts": "W",
    "kW": "kW", "KW": "kW", "kw": "kW",
    "MW": "MW",
    "hp": "hp", "HP": "hp",
    "Btu/h": "Btu/h", "BTU/h": "Btu/h", "BTU/H": "Btu/h", "Btuh": "Btu/h", "BTUH": "Btu/h",
    "Btu/hr": "Btu/h", "BTU/hr": "Btu/h",
    "MBH": "MBH", "MBh": "MBH",
    "ton": "ton", "tons": "ton", "TR": "ton", "RT": "ton",
    "V": "V", "volts": "V", "VAC": "V", "kV": "kV",
    "A": "A", "amps": "A", "amp": "A",
    "Hz": "Hz", "hz": "Hz", "HZ": "Hz",
    "ph": "ph", "phase": "ph", "Ph": "ph", "PH": "ph", "-phase": "ph", "Ø": "ph",
    "dBA": "dBA", "dB(A)": "dBA", "dBa": "dBA",
    "dB": "dB",
    "mm": "mm", "cm": "cm", "m": "m",
    "in": "in", "in.": "in", "inch": "in", "inches": "in", '"': "in",
    "ft": "ft", "ft.": "ft", "feet": "ft",
    "kg": "kg", "lb": "lb", "lbs": "lb", "lb.": "lb", "lbs.": "lb",
    "Pa": "Pa", "kPa": "kPa", "psi": "psi", "bar": "bar",
    "in. w.c.": "in. w.c.", "in w.c.": "in. w.c.", "in. wc": "in. w.c.", "in.wc": "in. w.c.",
    "inWC": "in. w.c.", "in. W.C.": "in. w.c.", "in WC": "in. w.c.", "in. WG": "in. w.c.",
    "in. w.g.": "in. w.c.",
    "m3/s": "m3/s", "m³/s": "m3/s",
    "m3/h": "m3/h", "m³/h": "m3/h", "m3/hr": "m3/h", "CMH": "m3/h",
    "L/s": "L/s", "l/s": "L/s",
    "cfm": "cfm", "CFM": "cfm", "scfm": "cfm",
    "°C": "°C", "° C": "°C", "deg C": "°C", "degC": "°C", "C°": "°C",
    "°F": "°F", "° F": "°F", "deg F": "°F", "degF": "°F",
    "K": "K",
    "EER": "EER", "COP": "COP", "IEER": "IEER", "SEER": "SEER", "SEER2": "SEER",
    "%": "%", "percent": "%",
}

# Ratio units commonly written before the number ("IEER 14.0").
PREFIX_UNITS = ("IEER", "SEER2", "SEER", "EER", "COP")

_NUM = r"(?<![\w.])(-?\d{1,3}(?:,\d{3})+(?:\.\d+)?|-?\d+(?:\.\d+)?)"
_alias_sorted = sorted(ALIASES, key=len, reverse=True)
_UNIT_ALT = "|".join(re.escape(a) for a in _alias_sorted)
# number, optional space or hyphen, unit, then a non-word boundary
_POSTFIX_RE = re.compile(_NUM + r"\s?-?\s?(" + _UNIT_ALT + r")(?![A-Za-z0-9])")
_PREFIX_RE = re.compile(
    r"\b(" + "|".join(PREFIX_UNITS) + r")\b\s*(?:of|=|:|is)?\s*" + _NUM
)


@dataclass(frozen=True)
class Quantity:
    value: float
    unit: str          # canonical unit
    dimension: str
    si: float          # value in base units of the dimension
    raw: str           # verbatim text matched
    start: int         # char offset in the source string
    end: int

    def to_dict(self) -> dict:
        return asdict(self)


def to_si(value: float, unit: str) -> float:
    dim, factor, offset = UNITS[unit]
    return value * factor + offset


def from_si(si: float, unit: str) -> float:
    dim, factor, offset = UNITS[unit]
    return (si - offset) / factor


def _parse_number(s: str) -> float:
    return float(s.replace(",", ""))


def find_quantities(text: str) -> list[Quantity]:
    """Return every quantity found in text, in reading order, no overlaps."""
    found: list[Quantity] = []
    taken: list[tuple[int, int]] = []

    def overlaps(a: int, b: int) -> bool:
        return any(a < e and s < b for s, e in taken)

    for m in _PREFIX_RE.finditer(text):
        unit = ALIASES[m.group(1)]
        v = _parse_number(m.group(2))
        found.append(Quantity(v, unit, UNITS[unit][0], to_si(v, unit), m.group(0), m.start(), m.end()))
        taken.append((m.start(), m.end()))

    for m in _POSTFIX_RE.finditer(text):
        if overlaps(m.start(), m.end()):
            continue
        alias = m.group(2)
        unit = ALIASES[alias]
        # "m" and "A" and "K" and "in" are too ambiguous as bare tokens unless
        # directly attached to a number; the regex already requires a number.
        v = _parse_number(m.group(1))
        found.append(Quantity(v, unit, UNITS[unit][0], to_si(v, unit), m.group(0), m.start(), m.end()))
        taken.append((m.start(), m.end()))

    found.sort(key=lambda q: q.start)
    return found


def fmt(value: float) -> str:
    """Human formatting that never rounds a failing value onto its limit."""
    if abs(value) >= 1000:
        return f"{value:,.0f}" if abs(value - round(value)) < 0.05 else f"{value:,.1f}"
    s = f"{value:.2f}".rstrip("0").rstrip(".")
    return s if s not in ("-0", "") else "0"
