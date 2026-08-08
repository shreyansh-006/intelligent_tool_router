#!/usr/bin/env python3
"""Intelligent Tool Router — interactive test / demo CLI.

The router is middleware: given a natural-language query and a tool catalog, it
returns the small, high-precision tool subset (plus a call plan, confidence,
and token savings) to hand to your LLM/agent — instead of dumping the whole
catalog into the prompt.

This script makes that easy to *see*. Unlike a bare `print(result.tool_ids)`,
it surfaces everything the engine decided — including when it deliberately
returns NO tools because the query is ambiguous (asks a clarifying question) or
out of scope. That is why a query like "create a finance report" looks "empty":
the router is asking *which* report, not failing.

Usage
-----
    python script.py                       # INTERACTIVE — keeps taking queries
    python script.py "pull last quarter revenue and email the chart to finance"
    python script.py --demo                # run the built-in demo queries once
    python script.py -c productivity "file a Jira bug and DM my manager"
    python script.py -c crest "how hot is it in Mumbai right now"
    python script.py -f openai "schedule a Zoom with the client"   # show tools as OpenAI schema
    python script.py --batch queries.txt   # one query per line
    python script.py --json "..."          # raw JSON (for piping / assertions)

Interactive mode (the default when you pass no query) keeps a session open and,
crucially, does NOT stop at a clarifying question — it asks you the follow-up,
folds your answer back into the request, and re-routes, repeating until the
router actually understands (routes tools) or declares the request out of scope.
Meta-commands inside the session: `:help  :catalog <name>  :format <fmt>  :demo
:quit`.

Catalogs (-c / --catalog): enterprise (default, 64 tools) | crest (53) |
productivity (23: Slack/Jira/Drive/Zoom/...) | or a path to any *.json catalog.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# --- make the router importable whether or not it's pip-installed ---------- #
_ROOT = Path(__file__).resolve().parent
_BACKEND = _ROOT / "backend"
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from tool_router import ToolRouter  # noqa: E402

DATA = _BACKEND / "data"
CATALOGS = {
    "enterprise": DATA / "tools_catalog.json",
    "crest": DATA / "crest_tool_catalog.json",
    "productivity": DATA / "productivity_tools_catalog.json",
    "mega": DATA / "mega_tools_catalog.json",
}

DEMO_QUERIES = [
    "pull last quarter's revenue and email the chart to finance@corp.com",
    "restart the payments-api service in production",
    "Send it to the team.",              # intentionally under-specified -> clarify
    "what's the capital of France",      # out of scope -> no tools
]

# --- tiny ANSI helpers (auto-disabled when not a TTY) ---------------------- #
_TTY = sys.stdout.isatty()


def _c(text: str, code: str) -> str:
    return f"\033[{code}m{text}\033[0m" if _TTY else text


def _bold(t: str) -> str:
    return _c(t, "1")


def _dim(t: str) -> str:
    return _c(t, "2")


def _green(t: str) -> str:
    return _c(t, "32")


def _yellow(t: str) -> str:
    return _c(t, "33")


def _cyan(t: str) -> str:
    return _c(t, "36")


def resolve_catalog(name_or_path: str) -> Path:
    if name_or_path in CATALOGS:
        return CATALOGS[name_or_path]
    p = Path(name_or_path)
    if p.exists():
        return p
    sys.exit(f"error: unknown catalog '{name_or_path}' "
             f"(choose one of {', '.join(CATALOGS)} or a path to a .json catalog)")


def _render_plan(result) -> None:
    """Show the ORDERED, multi-tool execution plan — not just a flat list.

    Groups steps into phases: steps in the same phase run in parallel, phases
    run one after another. Annotates each step with its dependencies and, when a
    tool is invoked more than once, its repeat count (×N)."""
    plan = (result.to_dict() or {}).get("plan") or {}
    steps = plan.get("steps") or []
    if not steps:
        return
    by_num = {s["step_number"]: s for s in steps}
    groups = plan.get("parallel_groups") or [[s["step_number"]] for s in steps]

    # Sequential chain (every phase has one step) → compact single-line view.
    if all(len(g) == 1 for g in groups):
        chain = " → ".join(by_num[g[0]]["tool_id"] for g in groups if g[0] in by_num)
        print(f"  {_dim('Plan (in order):')} {_dim(chain)}")
        return

    # Otherwise show the phased view so parallelism is explicit.
    print(f"  {_dim('Execution plan:')} {len(steps)} step(s) · {len(groups)} phase(s)")
    for phase_i, group in enumerate(groups, 1):
        parallel = len(group) > 1
        tag = f" ({len(group)} in parallel)" if parallel else ""
        print(_dim(f"    phase {phase_i}{tag}:"))
        for num in group:
            s = by_num.get(num)
            if not s:
                continue
            deps = s.get("depends_on") or []
            dep_str = ("  ← after " + ", ".join(f"#{d + 1}" for d in deps)) if deps else ""
            rep = s.get("repeat_count", 1) or 1
            rep_str = _yellow(f" ×{rep}") if rep > 1 else ""
            print(f"      #{num + 1} {_cyan(s['tool_id'])}{rep_str}{_dim(dep_str)}")


def render(result, fmt: str, show_clarify: bool = True) -> None:
    """Human-readable summary of a single routing decision.

    ``show_clarify=False`` is used by the interactive loop, which surfaces the
    clarifying question itself (and follows up on it), so render shouldn't
    reprint it.
    """
    print(_bold(f"\nQ: {result.query}"))

    if result.out_of_scope:
        print(f"  {_yellow('out of scope')} — no tool matches this request; nothing to route.")
        return

    if result.clarify:
        if show_clarify:
            print(f"  {_yellow('needs clarification')} — the router is asking, not failing:")
            print(f"    {result.clarify_question}")
        else:
            print(f"  {_yellow('left unresolved')} — still ambiguous after follow-up.")
        return

    if not result.selected_tools:
        print(f"  {_yellow('no tools selected')} (and no clarification/out-of-scope flag).")
        return

    n = len(result.selected_tools)
    llm = result.llm_calls_made
    save = result.token_savings["savings_percent"] if result.token_savings else 0.0
    header = f"  {_green(f'{n} tool(s)')} · {llm} LLM call(s) · {save:.1f}% tokens saved"
    if result.latency_ms:
        header += f" · {result.latency_ms:.1f} ms"
    print(header)

    for i, t in enumerate(result.selected_tools, 1):
        conf = f"{t.get('confidence', 0) * 100:4.0f}%"
        se = t.get("side_effects", "read")
        se_str = _yellow(se) if se != "read" else _dim(se)
        line = f"  {i}. {_cyan(t['tool_id']):<42} {conf}  [{se_str}]"
        print(line)
        reason = t.get("selection_reason")
        if reason:
            print(f"       {_dim(reason)}")

    _render_plan(result)

    if fmt != "native" and result.tools:
        print(_dim(f"\n  -- selected tools as `{fmt}` schema (ready to pass to your model) --"))
        print(json.dumps(result.tools, indent=2))


class _Quit(Exception):
    """Raised inside a clarification follow-up to exit the whole session."""


def _print_help() -> None:
    print(_dim(
        "\n  commands:\n"
        "    :help              show this help\n"
        "    :catalog <name>    switch catalog (enterprise | crest | productivity | mega | path)\n"
        "    :format <fmt>      native | openai | anthropic | mcp | langchain\n"
        "    :demo              run the built-in demo queries\n"
        "    :quit / :q         exit  (Ctrl-D / Ctrl-C also work)\n"
        "  anything else is routed as a query. If the router needs clarification,\n"
        "  it will ask a follow-up right here and re-route with your answer.\n"))


def _resolve(router, query: str, fmt: str, max_rounds: int = 6):
    """Route ``query``; if the router asks to clarify, prompt for the missing
    detail and re-route with the answer folded in — repeating until it resolves
    (routes tools / out of scope) or we run out of rounds. This is the
    "understanding doesn't end until it's clear" behaviour."""
    accumulated = query
    result = router.route(accumulated, format=fmt)
    rounds = 0
    while result.clarify and rounds < max_rounds:
        rounds += 1
        print(f"  {_yellow('? ' + (result.clarify_question or 'Can you clarify?'))}")
        try:
            answer = input(_bold("  clarify> ")).strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if answer in (":quit", ":q"):
            raise _Quit
        if not answer or answer in (":skip", ":s"):
            print(_dim("  (skipped — leaving it unresolved)"))
            break
        accumulated = f"{accumulated} {answer}"
        result = router.route(accumulated, format=fmt)
    return result


def interactive(router, fmt: str) -> None:
    """Persistent session: keep taking queries, follow up on clarifications,
    and never exit on its own until the user asks to quit."""
    print(_dim("interactive mode — type a request (:help for commands, :quit to exit)."))
    while True:
        try:
            line = input(_bold("\nroute> ")).strip()
        except (EOFError, KeyboardInterrupt):
            print("\n" + _dim("bye."))
            return

        if not line:
            continue
        if line in (":quit", ":q", "quit", "exit"):
            print(_dim("bye."))
            return
        if line in (":help", ":h", "help"):
            _print_help()
            continue
        if line == ":demo":
            for q in DEMO_QUERIES:
                render(router.route(q, format=fmt), fmt)
            continue
        if line.startswith(":catalog"):
            parts = line.split(maxsplit=1)
            if len(parts) != 2:
                print(_dim("  usage: :catalog <enterprise|crest|productivity|path>"))
                continue
            name = parts[1].strip()
            if name not in CATALOGS and not Path(name).exists():
                print(_yellow(f"  unknown catalog '{name}'"))
                continue
            router = ToolRouter.from_catalog_file(str(resolve_catalog(name)))
            print(_dim(f"  switched -> {name} ({router.tool_count} tools · "
                       f"{router.catalog.raw.get('routing_profile', 'auto')})"))
            continue
        if line.startswith(":format"):
            parts = line.split(maxsplit=1)
            valid = ["native", "openai", "anthropic", "mcp", "langchain"]
            if len(parts) != 2 or parts[1].strip() not in valid:
                print(_dim(f"  usage: :format <{' | '.join(valid)}>"))
                continue
            fmt = parts[1].strip()
            print(_dim(f"  output format -> {fmt}"))
            continue

        try:
            result = _resolve(router, line, fmt)
        except _Quit:
            print(_dim("bye."))
            return
        render(result, fmt, show_clarify=False)


def main() -> None:
    ap = argparse.ArgumentParser(
        description="Test / demo the Intelligent Tool Router on any query.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    ap.add_argument("query", nargs="*",
                    help="natural-language query (omit for interactive mode)")
    ap.add_argument("-c", "--catalog", default="enterprise",
                    help="enterprise | crest | productivity | mega | path to a .json catalog")
    ap.add_argument("-f", "--format", default="native",
                    choices=["native", "openai", "anthropic", "mcp", "langchain"],
                    help="also emit the selected tools serialized in this schema")
    ap.add_argument("--batch", metavar="FILE", help="route each non-empty line of FILE")
    ap.add_argument("--json", action="store_true", help="print raw JSON instead of the summary")
    ap.add_argument("-i", "--interactive", action="store_true",
                    help="force the persistent interactive session")
    ap.add_argument("--plain", action="store_true",
                    help="use the plain-text console even if the rich TUI is available")
    ap.add_argument("--demo", action="store_true", help="run the built-in demo queries once")
    args = ap.parse_args()

    catalog_path = resolve_catalog(args.catalog)
    router = ToolRouter.from_catalog_file(str(catalog_path))

    # Interactive when asked, or by default when there's nothing else to do and
    # we're on a real terminal. A piped/non-TTY run with no args falls back to
    # the demo set so automated/non-interactive use stays deterministic.
    want_interactive = args.interactive or (
        not args.query and not args.batch and not args.demo
        and not args.json and sys.stdin.isatty()
    )
    if want_interactive:
        # Prefer the rich TUI; fall back to the plain ANSI console if rich isn't
        # installed (pip install -e backend[tui]) or --plain was requested.
        if not args.plain:
            try:
                from router_tui import run_tui

                run_tui(router, args.format, CATALOGS, DEMO_QUERIES, args.catalog)
                return
            except ImportError:
                print(_dim("(rich not installed — using plain console; "
                           "`pip install -e backend[tui]` for the rich UI)"))
        interactive(router, args.format)
        return

    if not args.json:
        print(_dim(f"catalog: {args.catalog} ({router.tool_count} tools · "
                   f"{router.catalog.raw.get('routing_profile', 'auto')})"))

    # gather queries for one-shot / batch / demo
    if args.batch:
        queries = [ln.strip() for ln in Path(args.batch).read_text().splitlines() if ln.strip()]
    elif args.query:
        queries = [" ".join(args.query)]
    else:
        queries = DEMO_QUERIES

    results = []
    for q in queries:
        result = router.route(q, format=args.format)
        results.append(result)
        if not args.json:
            render(result, args.format)

    if args.json:
        payload = [r.to_dict() for r in results]
        print(json.dumps(payload[0] if len(payload) == 1 else payload, indent=2))


if __name__ == "__main__":
    main()
