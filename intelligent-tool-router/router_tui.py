"""Rich terminal UI for the Intelligent Tool Router test console.

A `rich`-powered interactive session: it keeps taking queries, renders each
routing decision as a live-updating panel (selected tools with confidence bars,
the ordered execution plan, token savings), and — like the plain console — does
not stop at a clarifying question: it asks the follow-up inline and re-routes
until the request is understood.

`script.py` uses this automatically when `rich` is installed
(`pip install -e backend[tui]`); otherwise it falls back to the plain
ANSI console. Nothing here is imported unless rich is present, so the core stays
dependency-free.
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, List

from rich.box import ROUNDED, SIMPLE_HEAD
from rich.console import Console, Group
from rich.panel import Panel
from rich.prompt import Prompt
from rich.rule import Rule
from rich.table import Table
from rich.text import Text
from rich.tree import Tree

from tool_router import ToolRouter

_VALID_FORMATS = ["native", "openai", "anthropic", "mcp", "langchain"]
_MAX_CLARIFY_ROUNDS = 6


# ------------------------------------------------------------------ helpers #
def _conf_bar(conf: float, width: int = 12) -> Text:
    """A colored proportional bar for a confidence in [0, 1]."""
    filled = max(0, min(width, round(conf * width)))
    color = "green" if conf >= 0.66 else "yellow" if conf >= 0.4 else "red"
    bar = Text("█" * filled, style=color)
    bar.append("░" * (width - filled), style="grey37")
    bar.append(f" {conf * 100:3.0f}%", style=color)
    return bar


def _effect(side_effects: str) -> Text:
    if side_effects == "read":
        return Text("read", style="cyan")
    return Text(side_effects, style="bold yellow")   # write / delete = mutating


def _tools_table(result) -> Table:
    t = Table(box=SIMPLE_HEAD, expand=True, show_edge=False, pad_edge=False)
    t.add_column("#", justify="right", style="grey50", width=2)
    t.add_column("tool", style="bold cyan", no_wrap=True)
    t.add_column("confidence", width=18)
    t.add_column("effect", width=6)
    t.add_column("why", style="grey62", overflow="fold")
    for i, tool in enumerate(result.selected_tools, 1):
        t.add_row(
            str(i),
            tool["tool_id"],
            _conf_bar(tool.get("confidence", 0.0)),
            _effect(tool.get("side_effects", "read")),
            tool.get("selection_reason", ""),
        )
    return t


def _plan_tree(result) -> Tree:
    """Render the ORDERED plan: phases (parallel steps share a phase),
    dependencies, and repeat counts."""
    plan = (result.to_dict() or {}).get("plan") or {}
    steps = plan.get("steps") or []
    by_num = {s["step_number"]: s for s in steps}
    groups = plan.get("parallel_groups") or [[s["step_number"]] for s in steps]
    root = Tree(f"[bold]execution plan[/] · {len(steps)} step(s) · {len(groups)} phase(s)")
    for phase_i, group in enumerate(groups, 1):
        parallel = len(group) > 1
        label = f"phase {phase_i}" + (f"  [yellow]({len(group)} in parallel)[/]" if parallel else "")
        branch = root.add(label)
        for num in group:
            s = by_num.get(num)
            if not s:
                continue
            deps = s.get("depends_on") or []
            rep = s.get("repeat_count", 1) or 1
            line = Text(f"#{num + 1} ", style="grey50")
            line.append(s["tool_id"], style="cyan")
            if rep > 1:
                line.append(f"  ×{rep}", style="bold yellow")
            if deps:
                line.append("  ← after " + ", ".join(f"#{d + 1}" for d in deps), style="grey50")
            branch.add(line)
    return root


def _result_panel(result, fmt: str) -> Panel:
    query = result.query

    if result.out_of_scope:
        return Panel(Text("no tool matches this request — nothing to route.", style="yellow"),
                     title="[yellow]out of scope[/]", title_align="left",
                     border_style="yellow", box=ROUNDED)

    if not result.selected_tools:
        return Panel(Text("no tools selected.", style="yellow"),
                     title="[yellow]no route[/]", border_style="yellow", box=ROUNDED)

    save = result.token_savings["savings_percent"] if result.token_savings else 0.0
    summary = Text()
    summary.append(f"{len(result.selected_tools)} tool(s)", style="bold green")
    summary.append(f"  ·  {result.llm_calls_made} LLM call(s)", style="grey62")
    summary.append(f"  ·  {save:.1f}% tokens saved", style="bold green")
    if result.latency_ms:
        summary.append(f"  ·  {result.latency_ms:.1f} ms", style="grey62")

    body: List = [summary, Rule(style="grey30"), _tools_table(result), _plan_tree(result)]

    if fmt != "native" and result.tools:
        from rich.syntax import Syntax
        import json as _json
        body.append(Rule(f"selected tools as `{fmt}` schema", style="grey30"))
        body.append(Syntax(_json.dumps(result.tools, indent=2), "json",
                           theme="ansi_dark", word_wrap=True))

    return Panel(Group(*body), title=f"[bold]Q:[/] {query}", title_align="left",
                 border_style="green", box=ROUNDED)


def _help_panel() -> Panel:
    t = Table.grid(padding=(0, 2))
    t.add_column(style="bold cyan")
    t.add_column(style="grey70")
    t.add_row(":help", "show this help")
    t.add_row(":catalog <name>", "switch catalog (enterprise | crest | productivity | mega | path)")
    t.add_row(":format <fmt>", " | ".join(_VALID_FORMATS))
    t.add_row(":demo", "run the built-in demo queries")
    t.add_row(":quit", "exit  (Ctrl-D / Ctrl-C also work)")
    note = Text("\nanything else is routed as a query. On a clarifying question the UI asks a "
                "follow-up right here and re-routes with your answer.", style="grey62")
    return Panel(Group(t, note), title="[bold]commands[/]", title_align="left",
                 border_style="grey37", box=ROUNDED)


def _header(catalog_name: str, router, fmt: str) -> Panel:
    prof = router.catalog.raw.get("routing_profile", "auto")
    txt = Text()
    txt.append("Intelligent Tool Router", style="bold")
    txt.append("  ·  interactive console\n", style="grey62")
    txt.append("catalog ", style="grey62")
    txt.append(f"{catalog_name}", style="bold cyan")
    txt.append(f" ({router.tool_count} tools · {prof})", style="grey62")
    txt.append("   format ", style="grey62")
    txt.append(f"{fmt}", style="bold cyan")
    txt.append("\ntype a request · :help for commands · :quit to exit", style="grey50")
    return Panel(txt, border_style="cyan", box=ROUNDED)


# --------------------------------------------------------------------- main #
def run_tui(router, fmt: str, catalogs: Dict[str, Path], demo_queries: List[str],
            catalog_name: str = "enterprise") -> None:
    console = Console()

    def resolve(name: str) -> Path:
        if name in catalogs:
            return catalogs[name]
        return Path(name)

    def route_and_show(query: str) -> None:
        """Route with clarification follow-up, then render the result panel."""
        accumulated = query
        result = router.route(accumulated, format=fmt)
        rounds = 0
        while result.clarify and rounds < _MAX_CLARIFY_ROUNDS:
            rounds += 1
            console.print(Panel(
                Text(result.clarify_question or "Can you clarify?", style="yellow"),
                title="[yellow]needs clarification — answer to continue[/]",
                title_align="left", border_style="yellow", box=ROUNDED))
            try:
                answer = Prompt.ask("  [bold yellow]clarify[/]", console=console).strip()
            except (EOFError, KeyboardInterrupt):
                console.print()
                break
            if answer in (":quit", ":q"):
                raise _QuitTUI
            if not answer or answer in (":skip", ":s"):
                console.print("  [grey50](skipped — left unresolved)[/]")
                break
            accumulated = f"{accumulated} {answer}"
            result = router.route(accumulated, format=fmt)
        console.print(_result_panel(result, fmt))

    console.print(_header(catalog_name, router, fmt))
    while True:
        try:
            line = Prompt.ask("\n[bold cyan]route[/]", console=console).strip()
        except (EOFError, KeyboardInterrupt):
            console.print("\n[grey50]bye.[/]")
            return

        if not line:
            continue
        if line in (":quit", ":q", "quit", "exit"):
            console.print("[grey50]bye.[/]")
            return
        if line in (":help", ":h", "help"):
            console.print(_help_panel())
            continue
        if line == ":demo":
            for q in demo_queries:
                try:
                    route_and_show(q)
                except _QuitTUI:
                    console.print("[grey50]bye.[/]")
                    return
            continue
        if line.startswith(":catalog"):
            parts = line.split(maxsplit=1)
            if len(parts) != 2:
                console.print("  [grey50]usage: :catalog <enterprise|crest|productivity|path>[/]")
                continue
            name = parts[1].strip()
            if name not in catalogs and not Path(name).exists():
                console.print(f"  [yellow]unknown catalog '{name}'[/]")
                continue
            router = ToolRouter.from_catalog_file(str(resolve(name)))
            catalog_name = name
            console.print(_header(catalog_name, router, fmt))
            continue
        if line.startswith(":format"):
            parts = line.split(maxsplit=1)
            if len(parts) != 2 or parts[1].strip() not in _VALID_FORMATS:
                console.print(f"  [grey50]usage: :format <{' | '.join(_VALID_FORMATS)}>[/]")
                continue
            fmt = parts[1].strip()
            console.print(f"  [grey50]output format -> [cyan]{fmt}[/][/]")
            continue

        try:
            route_and_show(line)
        except _QuitTUI:
            console.print("[grey50]bye.[/]")
            return


class _QuitTUI(Exception):
    """Signal to exit the whole session from inside a clarification loop."""
