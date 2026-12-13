"""Normalisation regressions: full-width text, micro signs, decimal commas.

These are the character-level defects a third-party reviewer hit first: a
Chinese mail written with full-width digits (`１.６ｍｍ`) produced no rows at
all, and an Italian mail with a decimal comma (`1,6 mm`) produced `6 mm`.
"""

from __future__ import annotations

from pcb_mail.normalize import canonical_number, canonical_tolerance, canonical_unit, normalise


def test_full_width_ascii_becomes_ascii_without_shifting_offsets() -> None:
    original = "板厚１.６ｍｍ，层数４层"
    normalised = normalise(original)
    assert normalised == "板厚1.6mm,层数4层"
    assert len(normalised) == len(original)


def test_micro_sign_and_greek_mu_both_map_to_u() -> None:
    assert normalise("35µm") == normalise("35μm") == normalise("35um")


def test_curly_quotes_and_dashes_are_folded() -> None:
    assert normalise("0.062”") == '0.062"'
    assert normalise("3–5") == "3-5"


def test_decimal_comma_is_not_read_as_a_separate_number() -> None:
    assert canonical_number("1,6") == "1.6"
    assert canonical_number("2,00") == "2"
    assert canonical_number("1/2") == "1/2"


def test_numbers_drop_trailing_zeros() -> None:
    assert canonical_number("1.60") == "1.6"
    assert canonical_number("2.0") == "2"


def test_units_are_canonicalised() -> None:
    assert canonical_unit("MM") == "mm"
    assert canonical_unit("mils") == "mil"
    assert canonical_unit("微米") == "um"
    assert canonical_unit("Microns") == "um"


def test_tolerance_variants_share_one_form() -> None:
    assert canonical_tolerance("+/- 0.10 MM") == "±0.1 mm"
    assert canonical_tolerance("±0,1 mm") == "±0.1 mm"
    assert canonical_tolerance("+- 4 mils") == "±4 mil"
