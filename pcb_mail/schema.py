"""Shape of the delivered JSON, and a validator the tests and CI can call.

The ticket fixes the per-entry fields (``quote``, ``source`` with file and
paragraph, ``status``, and for this ticket ``item``/``value``/``overrides``).
Validation is intentionally explicit rather than a schema library so the tool
stays standard-library only.
"""

from __future__ import annotations

from typing import Any

REQUIRED_REQUIREMENT_FIELDS: dict[str, type] = {
    "item": str,
    "label": str,
    "value": str,
    "status": str,
    "quote": str,
    "source": dict,
}
STATUSES = {"confirmed", "needs_review"}
SOURCE_FIELDS: dict[str, type] = {"file": str, "mail_number": int, "paragraph": int}


def validate(payload: dict[str, Any]) -> list[str]:
    problems: list[str] = []
    for field in ("thread", "mails", "requirements", "skipped_commercial", "stats"):
        if field not in payload:
            problems.append(f"missing top-level field: {field}")
    mails = payload.get("mails")
    if isinstance(mails, list):
        for index, mail in enumerate(mails):
            if not isinstance(mail, dict):
                problems.append(f"mails[{index}] is not an object")
                continue
            for key in ("file", "mail_number", "paragraphs"):
                if key not in mail:
                    problems.append(f"mails[{index}] misses {key}")
    requirements = payload.get("requirements")
    if isinstance(requirements, list):
        for index, requirement in enumerate(requirements):
            if not isinstance(requirement, dict):
                problems.append(f"requirements[{index}] is not an object")
                continue
            for name, expected_type in REQUIRED_REQUIREMENT_FIELDS.items():
                if name not in requirement:
                    problems.append(f"requirements[{index}] misses {name}")
                elif not isinstance(requirement[name], expected_type):
                    problems.append(f"requirements[{index}].{name} has the wrong type")
            status = requirement.get("status")
            if isinstance(status, str) and status not in STATUSES:
                problems.append(f"requirements[{index}].status is not confirmed/needs_review")
            source = requirement.get("source")
            if isinstance(source, dict):
                for name, expected_type in SOURCE_FIELDS.items():
                    if name not in source:
                        problems.append(f"requirements[{index}].source misses {name}")
                    elif not isinstance(source[name], expected_type):
                        problems.append(f"requirements[{index}].source.{name} has the wrong type")
            if isinstance(requirement.get("quote"), str) and not requirement["quote"].strip():
                problems.append(f"requirements[{index}].quote is empty")
            overrides = requirement.get("overrides")
            if not isinstance(overrides, list):
                problems.append(f"requirements[{index}].overrides is not a list")
    return problems
