#!/usr/bin/env python3
"""Master gate runner — runs every validation gate in sequence and stops on the
first failure. This is the project's self-validating build harness.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)

# Use the interpreter that launched this script (works whether or not the venv
# is on PATH) so `python harness/gate_runner.py` behaves the same as gate.sh.
PY = sys.executable

GATES = [
    ("G-UNIT", f'"{PY}" -m pytest -q'),
    ("G-GUARDRAIL", f'"{PY}" harness/run_guardrail.py'),
    ("G-MUTATIONS", f'"{PY}" harness/run_mutations.py'),
    ("G-BM", f'"{PY}" harness/run_benchmark.py --router app.router.core:Router --threshold 27'),
    ("G-CREST", f'"{PY}" harness/run_crest.py'),
]


def run():
    results = []
    for gid, cmd in GATES:
        print(f"\n===== {gid}: {cmd} =====")
        proc = subprocess.run(cmd, shell=True, cwd=BACKEND)
        ok = proc.returncode == 0
        results.append((gid, ok))
        print(f"{'PASS' if ok else 'FAIL'} | {gid}")
        if not ok:
            print(f"BLOCKED at {gid}")
            break
    print("\n===== GATE SUMMARY =====")
    for gid, ok in results:
        print(f"  {'PASS' if ok else 'FAIL'}  {gid}")
    return all(ok for _, ok in results)


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
