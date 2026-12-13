"""Command line entry point.

    pcb-mail --input mails/ --out out.json          # one thread
    pcb-mail --input threads/ --batch --out out.json  # one folder per thread
    pcb-mail --input mail-01.eml --stdout            # print JSON

Exit codes: 0 success, 2 bad usage or a missing input, 4 output failed the
built-in schema check.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from . import __version__
from .extract import extract
from .loader import english_share, load_mails
from .schema import validate

SCHEMA = "pcb-mail/2"


def build_payload(source: Path, recursive: bool = False) -> dict[str, Any]:
    warnings: list[dict[str, Any]] = []
    mails = load_mails(source, warnings)
    result = extract(mails, warnings)
    return {
        "tool": {"name": "pcb-mail-extractor", "version": __version__, "schema": SCHEMA},
        "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "thread": source.name,
        "mails": [
            {
                "file": mail.file,
                "subject": mail.subject,
                "sender": mail.sender,
                "date": mail.date,
                "mail_number": mail.index + 1,
                "paragraphs": len(mail.paragraphs),
            }
            for mail in mails
        ],
        "requirements": [requirement.as_dict() for requirement in result.requirements],
        "skipped_commercial": result.skipped_commercial,
        "stats": {**result.stats, "english_share": english_share(mails)},
        "warnings": warnings,
    }


def build_batch(source: Path, recursive: bool) -> dict[str, Any]:
    folders = sorted(item for item in source.iterdir() if item.is_dir())
    threads = [build_payload(folder, recursive=recursive) for folder in folders]
    files = [item for item in source.iterdir() if item.is_file()]
    if files:
        threads.insert(0, build_payload(source, recursive=recursive))
    return {
        "tool": {"name": "pcb-mail-extractor", "version": __version__, "schema": SCHEMA},
        "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "threads": threads,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="pcb-mail",
        description="Extract PCB production requirements from unstructured customer mail",
    )
    parser.add_argument("--input", required=True, help="one .eml/.msg/.txt file, or a folder of them")
    parser.add_argument("--out", help="output JSON path; omit with --stdout")
    parser.add_argument("--stdout", action="store_true", help="write JSON to standard output")
    parser.add_argument("--batch", action="store_true", help="treat each sub-folder of --input as one thread")
    parser.add_argument("--recursive", action="store_true", help="look for mails in sub-folders too")
    parser.add_argument("--strict", action="store_true", help="exit 4 when the output fails the schema check")
    parser.add_argument("--version", action="version", version=f"pcb-mail {__version__} ({SCHEMA})")
    args = parser.parse_args(argv)

    source = Path(args.input)
    if not source.exists():
        print(f"input not found: {source}", file=sys.stderr)
        return 2
    if not args.stdout and not args.out:
        print("either --out or --stdout is required", file=sys.stderr)
        return 2

    payload = build_batch(source, args.recursive) if args.batch else build_payload(source, args.recursive)
    problems = validate(payload) if not args.batch else [
        f"{thread.get('thread')}: {problem}"
        for thread in payload.get("threads", [])
        if isinstance(thread, dict)
        for problem in validate(thread)
    ]
    text = json.dumps(payload, ensure_ascii=False, indent=1)

    if args.stdout:
        print(text)
    else:
        out = Path(str(args.out))
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        stats = payload.get("stats", {})
        print(json.dumps(stats, ensure_ascii=False))
    if problems:
        for problem in problems:
            print(f"schema: {problem}", file=sys.stderr)
        return 4 if args.strict else 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
