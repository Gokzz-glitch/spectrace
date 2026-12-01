"""Parameter vocabulary for packaged rooftop units (CSI 23 74 13).

One package type only, on purpose (see docs/JURY-REVIEW.md). Each parameter
lists the phrases that identify it in a spec or a submittal, and the unit
dimension a value must have to count as evidence.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Param:
    key: str
    label: str
    phrases: tuple[str, ...]           # most specific first
    dimension: str | None = None       # numeric params
    kind: str = "numeric"              # numeric | text
    pattern: str | None = None         # text params: regex for the value
    # phrases that look related but must never be used as evidence
    exclude: tuple[str, ...] = ()
    # generic phrases that may be evidence but only with human review
    weak: tuple[str, ...] = ()
    allows_equal: bool = False         # "or approved equal": text mismatch -> review


# one electrical line usually carries voltage, phase and frequency together
_ELEC = ("electrical characteristics", "power supply", "electrical", "voltage", "volts", "phase", "frequency")

PARAMS: tuple[Param, ...] = (
    Param("cooling_capacity", "Cooling capacity",
          ("total cooling capacity", "net cooling capacity", "cooling capacity", "nominal cooling"),
          "power"),
    Param("heating_capacity", "Heating capacity",
          ("heating capacity", "heating output", "heat output"), "power"),
    Param("ieer", "IEER", ("integrated energy efficiency ratio", "ieer"), "ieer"),
    Param("eer", "EER", ("energy efficiency ratio", "eer"), "eer"),
    Param("airflow", "Supply airflow",
          ("supply airflow", "supply air flow", "nominal airflow", "airflow", "air flow"), "airflow"),
    Param("esp", "External static pressure",
          ("external static pressure", "external static", "esp"), "pressure"),
    Param("sound", "Sound pressure level",
          ("sound pressure level", "sound pressure", "sound level", "noise level"), "sound_a",
          exclude=("sound power",)),
    Param("voltage", "Voltage", _ELEC, "voltage"),
    Param("phase", "Phase", _ELEC, "phase"),
    Param("frequency", "Frequency", _ELEC, "frequency"),
    Param("mca", "Minimum circuit ampacity", ("minimum circuit ampacity", "mca"), "current"),
    Param("mocp", "Max overcurrent protection",
          ("maximum overcurrent protection", "max overcurrent protection", "mocp", "max fuse"), "current"),
    Param("weight", "Operating weight", ("operating weight",), "mass",
          exclude=("shipping weight", "ship weight"), weak=("unit weight", "weight")),
    Param("height", "Overall height", ("overall height", "unit height", "height"), "length"),
    Param("ambient_max", "Max ambient operating temperature",
          ("maximum ambient operating temperature", "maximum operating ambient",
           "maximum ambient", "max ambient", "high ambient"), "temperature"),
    Param("refrigerant", "Refrigerant", ("refrigerant",), kind="text",
          pattern=r"\bR-?\s?\d{2,3}[A-Z]?\b"),
    Param("model", "Basis-of-design model",
          ("basis of design model", "basis of design", "model number", "model no", "model"),
          kind="text", pattern=r"\b[A-Z]{2,}[A-Z0-9]*(?:-[A-Z0-9]+){1,}\b", allows_equal=True),
)

BY_KEY = {p.key: p for p in PARAMS}

# "electrical characteristics: 460 V, 3 phase, 60 Hz" yields three requirements
ELECTRICAL_KEYS = ("voltage", "phase", "frequency")


def _phrase_re(phrase: str) -> re.Pattern:
    # tolerate abbreviation dots and extra spaces: "Max. Ambient" ~ "max ambient"
    body = r"\.?\s+".join(re.escape(w) for w in phrase.split())
    return re.compile(r"(?<![A-Za-z])" + body + r"(?![A-Za-z])", re.IGNORECASE)


_CACHE: dict[str, re.Pattern] = {}


def phrase_hit(text: str, phrase: str) -> re.Match | None:
    if phrase not in _CACHE:
        _CACHE[phrase] = _phrase_re(phrase)
    return _CACHE[phrase].search(text)


def first_phrase(text: str, phrases: tuple[str, ...]) -> str | None:
    for ph in phrases:
        if phrase_hit(text, ph):
            return ph
    return None


def any_param_phrase(text: str) -> bool:
    return any(first_phrase(text, p.phrases + p.weak + p.exclude) for p in PARAMS)


def normalize_id(s: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", s.upper())
