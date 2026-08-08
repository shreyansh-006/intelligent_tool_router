#!/usr/bin/env python3
"""Run the 5 catalog-mutation scenarios (gate G-7a).

Each scenario applies a delta to a fresh copy of the catalog, rebuilds the
router (hot-swap, no restart), routes the probe query, and asserts the
invariant. Prints a 5/5 tally.
"""
import copy
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
sys.path.insert(0, BACKEND)

from app.catalog.loader import Catalog  # noqa: E402
from app.catalog.mutation_handler import scaled_catalog  # noqa: E402
from app.config import DATA_DIR  # noqa: E402
from app.router.core import ToolRouter  # noqa: E402

BASE = json.load(open(str(DATA_DIR / "tools_catalog.json")))
MUT = json.load(open(str(DATA_DIR / "test_cases" / "catalog_mutations.json")))


def route_ids(catalog_raw, query, context=None):
    engine = ToolRouter(Catalog(copy.deepcopy(catalog_raw)))
    resp = engine.route(query, context)
    return resp.to_harness_dict()["selected_tools"], resp


def apply_delta(raw, delta):
    raw = copy.deepcopy(raw)
    cat = Catalog(raw)
    cat.apply_delta(delta)
    raw["tools"] = cat.tools
    raw["tool_count"] = len(cat.tools)
    return raw


results = []


def record(name, ok, detail):
    results.append((name, ok, detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}: {detail}")


print("\nCatalog mutation resilience\n" + "-" * 60)

for scen in MUT["scenarios"]:
    sid = scen["id"]
    stype = scen["type"]

    if stype == "add_tool":
        raw = apply_delta(BASE, scen["delta"])
        ids, _ = route_ids(raw, scen["probe_query"])
        want = scen["expected_after"]["tools_required"][0]
        ok = want in ids
        record(sid, ok, f"probe→{ids}; want {want}")
        # regression: unrelated query unchanged
        rp = scen["regression_probe"]
        rids, _ = route_ids(raw, rp["query"])
        rok = all(t in rids for t in rp["expected_tools"])
        record(sid + "-regression", rok, f"{rids}; want {rp['expected_tools']}")

    elif stype == "remove_tool":
        raw = apply_delta(BASE, scen["delta"])
        ids, resp = route_ids(raw, scen["probe_query"])
        # graceful degradation: no crash + still routes the rest of the chain
        removed = scen["delta"]["remove"][0]
        ok = (removed not in ids) and len(ids) >= 1
        record(sid, ok, f"gracefully degraded → {ids} (removed {removed})")

    elif stype == "replace_tool":
        raw = apply_delta(BASE, scen["delta"])
        ids, _ = route_ids(raw, scen["probe_query"])
        want = scen["expected_after"]["tools_required"][0]
        ok = want in ids
        record(sid, ok, f"probe→{ids}; want {want}")

    elif stype == "version_upgrade_backward_compatible":
        allok = True
        for probe in scen["probes"]:
            ids, _ = route_ids(BASE, probe["query"])
            want = probe["expected_tools"][0]
            other = "fin.create_invoice" if "v2" in want else "fin.create_invoice_v2"
            ok = (want in ids) and (other not in ids)
            allok = allok and ok
            record(sid + ":" + ("current" if "v2" in want else "legacy"), ok,
                   f"{ids}; want {want}, never both")
        continue

    elif stype == "scale_stress":
        raw = scaled_catalog(BASE, 104)
        ids, _ = route_ids(raw, scen["probe_query"])
        want = scen["expected_after"]["tools_required"]
        ok = all(t in ids for t in want)
        record(sid, ok, f"@{raw['tool_count']} tools → {ids}; want {want}")

print("-" * 60)
passed = sum(1 for _, ok, _ in results if ok)
print(f"\nMutations: {passed}/{len(results)} invariants held\n")
sys.exit(0 if passed == len(results) else 1)
