#!/usr/bin/env python3
"""Run the registry guardrail against submissions.json fixtures (gate G-6a).

Asserts every valid submission is ACCEPTED and every invalid one is REJECTED
with the exact expected reason code. Prints a 10/10 tally.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
sys.path.insert(0, BACKEND)

from app.catalog.loader import load_catalog  # noqa: E402
from app.config import DATA_DIR  # noqa: E402
from app.router.guardrails.structural_validator import StructuralValidator  # noqa: E402

catalog = load_catalog(str(DATA_DIR / "tools_catalog.json"))
fixtures = json.load(open(str(DATA_DIR / "submissions.json")))
validator = StructuralValidator(catalog)

total = 0
correct = 0
print(f"\n{'FIXTURE':<28}{'EXPECTED':<10}{'ACTUAL':<10}{'REASON':<26}RESULT")
print("-" * 90)

for sub in fixtures["valid_submissions"]:
    total += 1
    res = validator.validate(sub)
    ok = res.valid
    correct += ok
    print(f"{sub.get('id','<malformed>'):<28}{'accept':<10}{res.verdict:<10}"
          f"{'-':<26}{'PASS' if ok else 'FAIL'}")

for entry in fixtures["invalid_submissions"]:
    total += 1
    res = validator.validate(entry["submission"])
    expected_reason = entry["expected_reason"]
    ok = (not res.valid) and (res.reason == expected_reason)
    correct += ok
    sid = entry["submission"].get("id", "<malformed>") if isinstance(entry["submission"], dict) else "<malformed>"
    print(f"{sid:<28}{'reject':<10}{res.verdict:<10}"
          f"{str(res.reason):<26}{'PASS' if ok else 'FAIL (want ' + expected_reason + ')'}")

print("-" * 90)
print(f"\nGuardrail: {correct}/{total} correct\n")
sys.exit(0 if correct == total else 1)
