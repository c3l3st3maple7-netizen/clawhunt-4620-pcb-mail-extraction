"""CLI contract: one command in, one JSON out, distinct exit codes."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pcb_mail.cli import build_payload, main
from pcb_mail.schema import validate


def test_single_thread_writes_json(tmp_path: Path, fixtures: Path) -> None:
    out = tmp_path / "out.json"
    assert main(["--input", str(fixtures / "t01-thickness-change"), "--out", str(out)]) == 0
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["thread"] == "t01-thickness-change"
    assert payload["stats"]["mails"] == 5
    assert payload["mails"][0]["mail_number"] == 1
    assert not validate(payload)


def test_stdout_mode_prints_json(capsys: pytest.CaptureFixture[str], fixtures: Path) -> None:
    assert main(["--input", str(fixtures / "t03-table-body"), "--stdout"]) == 0
    printed = capsys.readouterr().out
    payload = json.loads(printed)
    assert payload["requirements"]


def test_batch_mode_runs_every_thread(tmp_path: Path, fixtures: Path) -> None:
    out = tmp_path / "all.json"
    assert main(["--input", str(fixtures), "--batch", "--out", str(out)]) == 0
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert len(payload["threads"]) == 13
    assert sum(thread["stats"]["mails"] for thread in payload["threads"]) == 67


def test_missing_input_returns_2(tmp_path: Path) -> None:
    assert main(["--input", str(tmp_path / "nope"), "--out", str(tmp_path / "o.json")]) == 2


def test_output_required_returns_2(tmp_path: Path, fixtures: Path) -> None:
    assert main(["--input", str(fixtures / "t09-commercial-only")]) == 2


def test_schema_violation_is_caught(tmp_path: Path) -> None:
    payload: dict[str, Any] = {"thread": "x", "mails": [], "requirements": [{"item": "board_thickness"}], "skipped_commercial": [], "stats": {}}
    problems = validate(payload)
    assert any("misses value" in problem for problem in problems)
    assert any("status" in problem for problem in problems)


def test_payload_of_a_thread_without_requirements_is_still_valid(fixtures: Path) -> None:
    payload = build_payload(fixtures / "t09-commercial-only")
    assert payload["requirements"] == []
    assert not validate(payload)


def test_output_is_deterministic(fixtures: Path) -> None:
    first = build_payload(fixtures / "t04-multi-change")
    second = build_payload(fixtures / "t04-multi-change")
    first.pop("generated_at")
    second.pop("generated_at")
    assert first == second
