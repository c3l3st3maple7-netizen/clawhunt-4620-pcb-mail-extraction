"""Character-level normalisation that keeps string offsets stable.

Customer mail arrives with full-width ASCII (``１.６ｍｍ``, ``：``), the micro
sign ``µ`` (U+00B5) next to the Greek ``μ`` (U+03BC), curly quotes, en dashes
and non-breaking spaces.  Rectifying those one character at a time means the
match found in the normalised sentence still points at the same span of the
original sentence, so a quote can be cut from the text the customer wrote.

NFKC cannot be used here: it may expand one character into several (``ﬁ`` ->
``fi``) and would move every later offset.
"""

from __future__ import annotations

import re

_MAP: dict[int, str] = {}
for _code in range(0xFF01, 0xFF5F):  # full-width ASCII variants
    _MAP[_code] = chr(_code - 0xFEE0)

_MAP.update(
    {
        0x3000: " ",  # ideographic space
        0x00A0: " ",
        0x2007: " ",
        0x2009: " ",
        0x202F: " ",
        0x00B5: "u",  # micro sign
        0x03BC: "u",  # greek small letter mu
        0x2018: "'",
        0x2019: "'",
        0x2032: "'",
        0x201C: '"',
        0x201D: '"',
        0x2033: '"',
        0x2036: '"',
        0x3003: '"',
        0x2010: "-",
        0x2011: "-",
        0x2012: "-",
        0x2013: "-",
        0x2014: "-",
        0x2212: "-",
        0x00AD: "-",
    }
)

_TABLE = str.maketrans(_MAP)

# Unit spellings the catalogue accepts, mapped to the one form it reports.
UNIT_ALIASES: dict[str, str] = {
    "mm": "mm",
    "millimeter": "mm",
    "millimeters": "mm",
    "mil": "mil",
    "mils": "mil",
    "thou": "mil",
    "um": "um",
    "micron": "um",
    "microns": "um",
    "in": "in",
    "inch": "in",
    "inches": "in",
    '"': '"',
    "oz": "oz",
    "盎司": "oz",
    "毫米": "mm",
    "微米": "um",
    "密耳": "mil",
    "英寸": "in",
    "%": "%",
}


def normalise(text: str) -> str:
    """Return ``text`` with width/entity variants tidied, same length in code points."""
    return text.translate(_TABLE)


def canonical_number(raw: str) -> str:
    """``2.0`` -> ``2``, ``1.60`` -> ``1.6``, ``1/2`` stays a fraction."""
    raw = raw.strip().replace(" ", "").replace(",", ".")
    if not raw:
        return raw
    if "/" in raw:
        return raw
    try:
        value = float(raw)
    except ValueError:
        return raw
    if value == int(value):
        return str(int(value))
    return f"{value:.4f}".rstrip("0").rstrip(".")


def canonical_unit(raw: str) -> str:
    return UNIT_ALIASES.get(raw.strip().lower(), raw.strip().lower())


_TOL = re.compile(r"(?:±|\+/-|\+-)\s*([0-9]+(?:[.,][0-9]+)?)\s*(%|mm|mils?|um|\")?", re.IGNORECASE)


def canonical_tolerance(raw: str) -> str:
    """``+/- 0.10 MM`` -> ``±0.1 mm``."""
    found = _TOL.search(raw)
    if not found:
        return re.sub(r"\s+", " ", raw).strip()
    text = f"±{canonical_number(found.group(1))}"
    unit = found.group(2)
    if unit:
        text += canonical_unit(unit) if unit == "%" else f" {canonical_unit(unit)}"
    return text


def squeeze(text: str) -> str:
    return re.sub(r"[ \t]+", " ", text).strip()
