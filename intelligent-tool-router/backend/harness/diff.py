#!/usr/bin/env python3
"""Regression diff — compare two run artifacts and fail on any regression.

    python harness/diff.py --baseline harness/runs/enterprise.json --current /tmp/new.json

Exits non-zero if case accuracy or F1 drops, or if any case that passed in the
baseline now fails. Use in CI to catch silent selection drift.
"""
import argparse
import json
import sys


def _detail_map(report):
    return {c["id"]: c for c in report.get("cases_detail", [])}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", required=True)
    ap.add_argument("--current", required=True)
    ap.add_argument("--tolerance", type=float, default=0.0,
                    help="allowed drop in accuracy/F1 before failing")
    args = ap.parse_args()

    base = json.load(open(args.baseline))
    cur = json.load(open(args.current))

    regressions = []
    acc_drop = base.get("case_accuracy", 0) - cur.get("case_accuracy", 0)
    if acc_drop > args.tolerance:
        regressions.append(f"case_accuracy dropped {base['case_accuracy']:.3f} → {cur['case_accuracy']:.3f}")
    f1_drop = base.get("tool_prf", {}).get("f1", 0) - cur.get("tool_prf", {}).get("f1", 0)
    if f1_drop > args.tolerance:
        regressions.append(f"F1 dropped {base['tool_prf']['f1']:.3f} → {cur['tool_prf']['f1']:.3f}")

    bmap, cmap = _detail_map(base), _detail_map(cur)
    for cid, b in bmap.items():
        c = cmap.get(cid)
        if b.get("passed") and c is not None and not c.get("passed"):
            regressions.append(f"case {cid} regressed PASS→FAIL: {c.get('reasons')}")

    if regressions:
        print("REGRESSIONS DETECTED:")
        for r in regressions:
            print(f"  ✗ {r}")
        sys.exit(1)
    print(f"No regressions. accuracy {cur.get('case_accuracy'):.3f}, "
          f"F1 {cur.get('tool_prf', {}).get('f1')}")


if __name__ == "__main__":
    main()
