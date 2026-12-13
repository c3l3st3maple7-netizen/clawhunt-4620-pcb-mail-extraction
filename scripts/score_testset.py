"""Score the extractor against the labelled test set and report the three numbers.

    python3 scripts/score_testset.py --fixtures tests/fixtures
    python3 scripts/score_testset.py --fixtures tests/fixtures/t01-thickness-change
    python3 scripts/score_testset.py --fixtures tests/fixtures --md docs/score-report.md

The three numbers the ticket measures (AC 3):

* ``missing`` - annotated requirements the tool did not report (must be 0);
* ``wrong_confirmed`` - rows marked ``confirmed`` whose value differs from the
  annotation (must be 0);
* ``needs_review_ratio`` and ``false_positives`` - reported as measured.

A folder is a thread when it holds a ``labels.json``.  A label may give
``"value": null`` for a row whose exact value the annotation does not fix (an
open value); the item and its status are still checked.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pcb_mail.extract import extract
from pcb_mail.loader import english_share, load_mails


def _norm_value(value: str) -> str:
    text = re.sub(r"\s+", " ", str(value)).strip().lower()
    text = text.replace("+/-", "±").replace("+-", "±")
    return text


def score_thread(folder: Path, labels: dict) -> dict[str, Any]:
    warnings: list[dict[str, Any]] = []
    mails = load_mails(folder, warnings)
    result = extract(mails, warnings)
    found = {requirement.item: requirement for requirement in result.requirements}
    expected = [entry for entry in (labels.get("requirements") or []) if isinstance(entry, dict)]

    missing: list[dict[str, Any]] = []
    wrong_confirmed: list[dict[str, Any]] = []
    status_mismatch: list[dict[str, Any]] = []
    change_mismatch: list[dict[str, Any]] = []
    override_mismatch: list[dict[str, Any]] = []
    matched: list[str] = []

    for entry in expected:
        item = str(entry.get("item") or "")
        wanted_value = entry.get("value")
        wanted_status = str(entry.get("status") or "confirmed")
        requirement = found.get(item)
        if requirement is None:
            missing.append({"item": item, "expected_value": wanted_value})
            continue
        matched.append(item)
        actual_value = requirement.value
        if wanted_value is not None and _norm_value(str(wanted_value)) != _norm_value(actual_value):
            row = {"item": item, "expected": wanted_value, "got": actual_value, "status": requirement.status}
            if wanted_status == "confirmed" and requirement.status == "confirmed":
                wrong_confirmed.append(row)
            else:
                status_mismatch.append(row)
        if requirement.status != wanted_status:
            status_mismatch.append(
                {"item": item, "expected_status": wanted_status, "got": requirement.status, "note": requirement.note}
            )
        wanted_changes = entry.get("changes")
        if isinstance(wanted_changes, int) and len(requirement.change_log) < wanted_changes:
            change_mismatch.append({"item": item, "expected": wanted_changes, "got": len(requirement.change_log)})
        wanted_overrides = entry.get("overrides")
        if isinstance(wanted_overrides, int) and len(requirement.overrides) < wanted_overrides:
            override_mismatch.append({"item": item, "expected": wanted_overrides, "got": len(requirement.overrides)})

    false_positives = [
        {"item": key, "value": requirement.value, "quote": requirement.quote[:120]}
        for key, requirement in found.items()
        if key not in matched
    ]

    forbidden = [str(token) for token in (labels.get("not_requirements") or [])]
    leaked = [
        token
        for token in forbidden
        if any(token.lower() in requirement.value.lower() for requirement in result.requirements)
    ]

    return {
        "thread": labels.get("thread") or folder.name,
        "mails": result.stats["mails"],
        "english_share": english_share(mails),
        "expected": len(expected),
        "found": len(found),
        "missing": missing,
        "wrong_confirmed": wrong_confirmed,
        "status_mismatch": status_mismatch,
        "change_mismatch": change_mismatch,
        "override_mismatch": override_mismatch,
        "false_positives": false_positives,
        "commercial_leaks": leaked,
        "needs_review": sum(1 for requirement in result.requirements if requirement.status == "needs_review"),
        "needs_review_ratio": round(
            sum(1 for requirement in result.requirements if requirement.status == "needs_review")
            / max(1, len(result.requirements)),
            3,
        ),
        "warnings": warnings,
    }


def _threads(root: Path) -> list[Path]:
    if (root / "labels.json").exists():
        return [root]
    return sorted(folder for folder in root.iterdir() if folder.is_dir() and (folder / "labels.json").exists())


def aggregate(root: Path) -> dict[str, Any]:
    threads = _threads(root)
    scores = [
        score_thread(folder, json.loads((folder / "labels.json").read_text(encoding="utf-8"))) for folder in threads
    ]
    mails = sum(int(score["mails"]) for score in scores)
    expected = sum(int(score["expected"]) for score in scores)
    found = sum(int(score["found"]) for score in scores)
    needs_review = sum(int(score["needs_review"]) for score in scores)
    latin = sum(float(score["english_share"]) * int(score["mails"]) for score in scores)
    keys = ("missing", "wrong_confirmed", "status_mismatch", "change_mismatch", "override_mismatch",
            "false_positives", "commercial_leaks")
    totals = {key: [row for score in scores for row in score[key]] for key in keys}
    return {
        "threads": len(scores),
        "mails": mails,
        "english_share": round(latin / mails, 3) if mails else 0.0,
        "expected_items": expected,
        "found_items": found,
        "confirmed_items": found - needs_review,
        "needs_review": needs_review,
        "needs_review_ratio": round(needs_review / found, 3) if found else 0.0,
        **totals,
        "warnings": sum(len(score["warnings"]) for score in scores),
        "threads_detail": scores,
    }


def markdown(report: dict[str, Any]) -> str:
    """Chinese report the buyer can read (the ticket is in Chinese)."""
    expected = report["expected_items"]
    lines = [
        "# 测试集评分结果（pcb-mail）",
        "",
        "复现：`python3 scripts/score_testset.py --fixtures tests/fixtures --md docs/score-report.md`。",
        "",
        f"- 线程 {report['threads']} 个 · 邮件 {report['mails']} 封 · 英文占比 {report['english_share']:.1%}"
        "（验收第 2 条：≥50 封、英文 ≥70%）",
        f"- 人工标注 {expected} 条 / 输出 {report['found_items']} 条"
        f"（确定 {report['confirmed_items']}、需复核 {report['needs_review']}、"
        f"占比 {report['needs_review_ratio']:.1%}）",
        f"- **漏掉的标注条目 {len(report['missing'])} 条 · 标确定却错了 {len(report['wrong_confirmed'])} 条**"
        f" · 误提 {len(report['false_positives'])} 条 · 状态不一致 {len(report['status_mismatch'])} 条",
        "",
        "| 线程 | 邮件 | 标注 | 输出 | 漏检 | 错检 | 误提 | 需复核占比 |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for score in report["threads_detail"]:
        lines.append(
            f"| {score['thread']} | {score['mails']} | {score['expected']} | {score['found']} |"
            f" {len(score['missing'])} | {len(score['wrong_confirmed'])} | {len(score['false_positives'])} |"
            f" {score['needs_review_ratio']:.0%} |"
        )
    if report["missing"]:
        lines += ["", "## 漏掉的条目", ""]
        lines += [f"- {row}" for row in report["missing"]]
    if report["wrong_confirmed"]:
        lines += ["", "## 标为确定但取值不同", ""]
        lines += [f"- {row}" for row in report["wrong_confirmed"]]
    if report["false_positives"]:
        lines += ["", "## 误提（标注里没有的条目）", ""]
        lines += [f"- {row['item']} = {row['value']}" for row in report["false_positives"]]
    if report["status_mismatch"]:
        lines += ["", "## 状态不一致", ""]
        lines += [f"- {row}" for row in report["status_mismatch"]]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Score pcb_mail against labelled mail threads")
    parser.add_argument("--fixtures", required=True, help="a fixtures root or one thread folder")
    parser.add_argument("--md", help="also write a markdown report to this path")
    args = parser.parse_args(argv)

    report = aggregate(Path(args.fixtures))
    if args.md:
        out = Path(args.md)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(markdown(report), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=1))

    failed = bool(
        report["missing"] or report["wrong_confirmed"] or report["false_positives"] or report["commercial_leaks"]
    )
    if report["mails"] < 50:
        print("FAIL: fewer than 50 mails", file=sys.stderr)
        failed = True
    if float(report["english_share"]) < 0.7:
        print("FAIL: English share below 70%", file=sys.stderr)
        failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
