#!/bin/sh
# Full gate: lint, type check, unit/regression tests, then the acceptance
# metrics on the shipped test set.  No database, no network, no model.
set -e
cd "$(dirname "$0")/.."

python3 -m ruff check .
python3 -m mypy
python3 -m pytest -q
python3 scripts/score_testset.py --fixtures tests/fixtures --md docs/score-report.md > /dev/null
python3 -m pcb_mail.cli --input tests/fixtures/t01-thickness-change --out /tmp/pcb-mail-sample.json > /dev/null
echo "gate: ruff 0 / mypy 0 / pytest passed / score clean / sample json written"
