"""Extraction regressions from the third-party adversarial review.

Each test names the defect it pins down.
"""

from __future__ import annotations

from pathlib import Path

from conftest import extract_text, requirement_by_item, write_mail

from pcb_mail.extract import extract
from pcb_mail.loader import load_mails


def test_value_far_from_the_item_name(tmp_path: Path) -> None:
    rows = extract_text(
        tmp_path,
        "The finished board thickness after lamination and pressing must not exceed 1.60 mm.\n",
    )
    assert requirement_by_item(rows, "board_thickness").value == "1.6 mm"


def test_copper_thickness_is_not_read_as_board_thickness(tmp_path: Path) -> None:
    rows = extract_text(tmp_path, "Copper thickness is 35 um on the outer layers.\n")
    assert requirement_by_item(rows, "copper_weight").value == "35 um"
    assert all(row.item != "board_thickness" for row in rows)


def test_copper_in_mm_is_not_mistaken_for_another_value(tmp_path: Path) -> None:
    rows = extract_text(tmp_path, "Copper is 1 oz and the overall thickness stays at 1.6 mm.\n")
    assert requirement_by_item(rows, "copper_weight").value == "1 oz"
    assert requirement_by_item(rows, "board_thickness").value == "1.6 mm"


def test_change_from_old_to_new_keeps_the_new_value(tmp_path: Path) -> None:
    rows = extract_text(tmp_path, "Please change the surface finish from HASL to ENIG.\n")
    requirement = requirement_by_item(rows, "surface_finish")
    assert requirement.value == "ENIG"


def test_thickness_written_with_a_decimal_comma(tmp_path: Path) -> None:
    rows = extract_text(tmp_path, "Board thickness 1,6 mm and tolerance ±0,1 mm.\n")
    assert requirement_by_item(rows, "board_thickness").value == "1.6 mm"
    assert requirement_by_item(rows, "tolerance").value == "±0.1 mm"


def test_layer_count_in_words(tmp_path: Path) -> None:
    rows = extract_text(tmp_path, "The board is eight layers.\n")
    assert requirement_by_item(rows, "layer_count").value == "8"


def test_two_copper_values_in_one_sentence_are_flagged(tmp_path: Path) -> None:
    rows = extract_text(tmp_path, "Copper weight 1 oz on the outer layers and 0.5 oz on the inner layers.\n")
    requirement = requirement_by_item(rows, "copper_weight")
    assert requirement.status == "needs_review"
    assert any("two different values" in requirement.note for _ in [0])
    assert len(requirement.all_statements) == 2


def test_two_values_in_one_mail_without_a_marker_are_flagged(tmp_path: Path) -> None:
    write_mail(tmp_path, "a.eml", "Copper weight 1 oz on the outer layers.\n\nInner layers should be 0.5 oz copper.\n")
    requirement = requirement_by_item(extract(load_mails(tmp_path)).requirements, "copper_weight")
    assert requirement.status == "needs_review"


def test_open_value_keeps_the_last_concrete_value_and_points_at_the_open_mail(tmp_path: Path) -> None:
    write_mail(tmp_path, "a.eml", "Board thickness 1.0 mm.\n", date="Mon, 2 Nov 2026 09:00:00 +0000")
    write_mail(tmp_path, "b.eml", "Hold the thickness: TBD until the housing is measured.\n", date="Wed, 4 Nov 2026 09:00:00 +0000")
    requirement = requirement_by_item(extract(load_mails(tmp_path)).requirements, "board_thickness")
    assert requirement.value == "1 mm"
    assert requirement.status == "needs_review"
    assert "TBD" in requirement.pending


def test_last_value_wins_and_every_change_is_kept(tmp_path: Path) -> None:
    for index, (day, body) in enumerate(
        [
            ("Mon, 2 Nov 2026 09:00:00 +0000", "Board thickness 1.0 mm.\n"),
            ("Wed, 4 Nov 2026 09:00:00 +0000", "Thickness is now 1.2 mm.\n"),
            ("Fri, 6 Nov 2026 09:00:00 +0000", "Correction on the thickness: 1.6 mm for all panels.\n"),
        ]
    ):
        write_mail(tmp_path, f"{index}.eml", body, date=day)
    requirement = requirement_by_item(extract(load_mails(tmp_path)).requirements, "board_thickness")
    assert requirement.value == "1.6 mm"
    assert [(change["from"], change["to"]) for change in requirement.change_log] == [
        ("1 mm", "1.2 mm"),
        ("1.2 mm", "1.6 mm"),
    ]


def test_drawing_override_is_recorded_even_in_the_next_sentence(tmp_path: Path) -> None:
    rows = extract_text(
        tmp_path,
        "Please change the surface finish to ENIG. Ignore the HASL note on the drawing for this order; per this email.\n",
    )
    requirement = requirement_by_item(rows, "surface_finish")
    assert requirement.overrides
    assert requirement.overrides[0]["supersedes"] == "drawing"
    assert "drawing" in str(requirement.overrides[0]["quote"])


def test_whole_mail_precedence_is_recorded(tmp_path: Path) -> None:
    write_mail(tmp_path, "a.eml", "Board thickness 1.6 mm.\n", date="Mon, 2 Nov 2026 09:00:00 +0000")
    write_mail(
        tmp_path,
        "b.eml",
        "From now on this email is the reference; ignore the previous emails.\n\nSolder mask green.\n",
        date="Wed, 4 Nov 2026 09:00:00 +0000",
    )
    rows = extract(load_mails(tmp_path)).requirements
    requirement = requirement_by_item(rows, "solder_mask_color")
    assert any(override["supersedes"] == "earlier mails" for override in requirement.overrides)


def test_hedged_value_is_needs_review_not_confirmed(tmp_path: Path) -> None:
    rows = extract_text(tmp_path, "Board thickness about 1.6 mm, if possible.\n")
    requirement = requirement_by_item(rows, "board_thickness")
    assert requirement.status == "needs_review"
    assert requirement.value == "1.6 mm"


def test_open_value_with_no_earlier_statement_is_reported_as_tbd(tmp_path: Path) -> None:
    rows = extract_text(tmp_path, "Solder mask color: TBD.\n")
    requirement = requirement_by_item(rows, "solder_mask_color")
    assert requirement.value == "TBD"
    assert requirement.status == "needs_review"


def test_a_bare_mention_is_not_a_requirement(tmp_path: Path) -> None:
    assert extract_text(tmp_path, "We discussed the thickness last time.\n") == []


def test_commercial_paragraph_is_skipped_with_a_reason(tmp_path: Path) -> None:
    write_mail(tmp_path, "a.eml", "Unit price 2.30 USD, 100 pcs, lead time 12 days.\n")
    result = extract(load_mails(tmp_path))
    assert result.requirements == []
    assert result.skipped_commercial and result.skipped_commercial[0]["reason"]


def test_price_is_not_captured_as_a_value(tmp_path: Path) -> None:
    rows = extract_text(tmp_path, "Board thickness 1.6 mm. Unit price 2.40 USD for 500 pcs.\n")
    values = " ".join(row.value for row in rows)
    assert "2.40" not in values and "500" not in values


def test_every_row_points_back_to_file_mail_and_paragraph(tmp_path: Path) -> None:
    write_mail(tmp_path, "a.eml", "Solder mask green.\n", date="Mon, 2 Nov 2026 09:00:00 +0000")
    write_mail(tmp_path, "b.eml", "Legend white.\n", date="Wed, 4 Nov 2026 09:00:00 +0000")
    for requirement in extract(load_mails(tmp_path)).requirements:
        assert requirement.source["file"].endswith(".eml")
        assert requirement.source["mail_number"] >= 1
        assert requirement.source["paragraph"] >= 1
        assert isinstance(requirement.source["char_start"], int)
        assert requirement.quote


def test_fullwidth_chines_units_are_understood(tmp_path: Path) -> None:
    rows = extract_text(tmp_path, "板厚１.６毫米，铜厚３５微米，层数６层。\n")
    assert requirement_by_item(rows, "board_thickness").value == "1.6 mm"
    assert requirement_by_item(rows, "copper_weight").value == "35 um"
    assert requirement_by_item(rows, "layer_count").value == "6"


def test_via_and_electrical_wording(tmp_path: Path) -> None:
    rows = extract_text(tmp_path, "Vias should be plugged and tented. Electrical test: 100% flying probe.\n")
    assert requirement_by_item(rows, "via_plug").value == "plugged and tented"
    assert requirement_by_item(rows, "electrical_test").value == "100% flying probe"


def test_value_only_correction_is_attributed_as_needs_review(tmp_path: Path) -> None:
    write_mail(tmp_path, "a.eml", "Board thickness 1.0 mm.\n\nCorrection: 1.6 mm.\n")
    requirement = requirement_by_item(extract(load_mails(tmp_path)).requirements, "board_thickness")
    assert requirement.value == "1.6 mm"
    assert requirement.status == "needs_review"
    assert "attributed" in requirement.note


def test_stats_match_the_rows(tmp_path: Path) -> None:
    write_mail(tmp_path, "a.eml", "Board thickness 1.6 mm. Solder mask TBD.\n")
    result = extract(load_mails(tmp_path))
    assert result.stats["requirements"] == len(result.requirements)
    assert result.stats["needs_review"] == sum(row.status == "needs_review" for row in result.requirements)
