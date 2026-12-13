"""Acceptance-2/3 checks on the shipped test set.

The numbers below are the ones the ticket asks to report: annotated mails and
their language mix, missed items, wrong confirmed items, the needs_review share
and false positives.  CI fails if any of them moves the wrong way.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

from pcb_mail.lexicon import ITEMS

ROOT = Path(__file__).parent.parent
FIXTURES = Path(__file__).parent / "fixtures"


def _threads() -> list[Path]:
    return sorted(folder for folder in FIXTURES.iterdir() if folder.is_dir() and (folder / "labels.json").exists())


def test_at_least_fifty_mails_and_seventy_percent_english() -> None:
    mails = [eml for thread in _threads() for eml in thread.iterdir() if eml.suffix in {".eml", ".msg", ".txt"}]
    assert len(mails) >= 50
    from pcb_mail.loader import english_share, load_mails

    share = english_share([mail for thread in _threads() for mail in load_mails(thread)])
    assert share >= 0.7, share


def test_every_thread_has_hand_written_labels() -> None:
    for thread in _threads():
        labels = json.loads((thread / "labels.json").read_text(encoding="utf-8"))
        assert labels.get("notes"), thread.name
        for entry in labels["requirements"]:
            assert entry["item"] in {item.key for item in ITEMS}, entry
            assert entry["status"] in {"confirmed", "needs_review"}
        assert labels["requirements"] or labels["not_requirements"]


def test_score_is_clean_on_the_shipped_test_set() -> None:
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "score_testset.py"), "--fixtures", str(FIXTURES)],
        capture_output=True,
        text=True,
        check=True,
    )
    report = json.loads(result.stdout)
    assert report["mails"] >= 50
    assert report["english_share"] >= 0.7
    assert report["missing"] == []
    assert report["wrong_confirmed"] == []
    assert report["false_positives"] == []
    assert report["commercial_leaks"] == []
    assert report["change_mismatch"] == []
    assert report["override_mismatch"] == []
    assert report["needs_review_ratio"] < 0.2
    assert report["threads"] == 13


def test_score_report_records_the_measured_numbers(tmp_path: Path) -> None:
    out = tmp_path / "report.md"
    subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "score_testset.py"), "--fixtures", str(FIXTURES), "--md", str(out)],
        capture_output=True,
        text=True,
        check=True,
    )
    text = out.read_text(encoding="utf-8")
    assert "漏掉的标注条目 0 条" in text
    assert "标确定却错了 0 条" in text


def test_every_label_is_grounded_in_the_thread_text() -> None:
    """A label must correspond to an item name that the thread actually uses.

    This does not prove the annotation is right (only a human can), but it
    catches a label list that drifted away from the mails it describes.
    """
    from pcb_mail.lexicon import ITEM_BY_KEY
    from pcb_mail.loader import load_mails
    from pcb_mail.normalize import normalise

    for thread in _threads():
        labels = json.loads((thread / "labels.json").read_text(encoding="utf-8"))
        bodies = normalise("\n".join(mail.body() for mail in load_mails(thread)))
        compact = re.sub(r"[.,]", "", bodies)
        for entry in labels["requirements"]:
            spec = ITEM_BY_KEY[entry["item"]]
            assert spec.keyword.search(bodies), (thread.name, entry["item"])
            digits = "".join(character for character in str(entry["value"] or "") if character.isdigit())
            if digits:
                assert digits[:2] in compact, (thread.name, entry)
