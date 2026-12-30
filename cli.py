"""
Rich CLI — the main interface for the Code Review Agent.

Usage:
  python -m code_review_agent.cli https://github.com/owner/repo
"""
from __future__ import annotations
import os, sys
from dotenv import load_dotenv
load_dotenv()
from rich.console    import Console
from rich.panel      import Panel
from rich.table      import Table
from rich.progress   import Progress, SpinnerColumn, TextColumn
from rich.markdown   import Markdown
from rich.prompt     import Confirm
from rich            import box

from .agent import fetch_repo, review_code, create_pr, AgentState

console = Console()

SEVERITY_COLOUR = {
    "critical": "bold red",
    "high":     "red",
    "medium":   "yellow",
    "low":      "dim",
}
CATEGORY_ICON = {
    "bug":           "🐛",
    "security":      "🔒",
    "performance":   "⚡",
    "style":         "🎨",
    "error-handling":"🛡️",
}


def _banner():
    console.print(Panel.fit(
        "[bold cyan]Code Review Agent[/bold cyan]\n"
        "[dim]Powered by Claude · GitHub PR automation[/dim]",
        border_style="cyan",
    ))


def _issues_table(issues: list[dict]):
    t = Table(box=box.ROUNDED, show_lines=True, expand=True)
    t.add_column("Sev",      style="bold",  width=8)
    t.add_column("File",     style="cyan",  no_wrap=False)
    t.add_column("Line",     justify="right", width=5)
    t.add_column("Category", width=16)
    t.add_column("Description")

    for iss in issues:
        sev   = iss.get("severity", "low")
        cat   = iss.get("category", "")
        icon  = CATEGORY_ICON.get(cat, "•")
        t.add_row(
            f"[{SEVERITY_COLOUR.get(sev, '')}]{sev.upper()}[/]",
            iss.get("file", ""),
            str(iss.get("line") or "—"),
            f"{icon} {cat}",
            iss.get("description", ""),
        )
    console.print(t)


def _step(msg: str):
    console.print(f"[dim]⟳[/dim]  {msg}")


def main():
    if len(sys.argv) < 2:
        console.print("[red]Usage:[/red]  python -m code_review_agent.cli <github-repo-url>")
        sys.exit(1)

    repo_url = sys.argv[1]
    _banner()
    console.print()

    state: AgentState = {
        "repo_url":  repo_url,
        "files":     {},
        "review":    None,
        "pr_url":    "",
        "error":     "",
    }

    # ── Step 1: Fetch ─────────────────────────────────────────────────────
    with Progress(SpinnerColumn(), TextColumn("{task.description}"),
                  console=console, transient=False) as prog:
        t = prog.add_task("[cyan]Fetching repo files from GitHub…[/cyan]", total=None)
        state = fetch_repo(state)
        if state.get("error"):
            prog.stop()
            console.print(f"\n[bold red]Error:[/bold red] {state['error']}")
            sys.exit(1)
        n_files = len(state["files"])
        prog.update(t, description=f"[green]✓ Fetched {n_files} file(s) from GitHub[/green]")
        prog.stop()

    # ── Step 2: Review ────────────────────────────────────────────────────
    with Progress(SpinnerColumn(), TextColumn("{task.description}"),
                  console=console, transient=False) as prog:
        t = prog.add_task(
            f"[cyan]Sending {n_files} file(s) to Claude for review…[/cyan]", total=None
        )
        state = review_code(state)
        if state.get("error"):
            prog.stop()
            console.print(f"\n[bold red]Error:[/bold red] {state['error']}")
            sys.exit(1)
        prog.update(t, description="[green]✓ Code review complete[/green]")
        prog.stop()

    review = state["review"]

    # ── Summary ───────────────────────────────────────────────────────────
    console.print()
    console.print(Panel(
        Markdown(review.summary),
        title="[bold]Review Summary[/bold]",
        border_style="green",
    ))

    total   = len(review.issues)
    n_crit  = sum(1 for i in review.issues if i.get("severity") == "critical")
    n_fixed = len(review.fixed_files)
    console.print(
        f"\n  Found [bold]{total}[/bold] issue(s) · "
        f"[bold red]{n_crit}[/bold red] critical · "
        f"[bold green]{n_fixed}[/bold green] file(s) auto-fixed\n"
    )

    if review.issues:
        _issues_table(review.issues)

    # ── Step 3: PR (optional) ─────────────────────────────────────────────
    if n_fixed == 0:
        console.print("\n[dim]No auto-fixable issues — no PR created.[/dim]")
        return

    console.print()
    if not Confirm.ask(f"  Create a PR with fixes for [bold]{n_fixed}[/bold] file(s)?"):
        console.print("[dim]  Skipped PR creation.[/dim]")
        return

    with Progress(SpinnerColumn(), TextColumn("{task.description}"),
                  console=console, transient=False) as prog:
        t = prog.add_task("[cyan]Forking repo and opening PR on GitHub…[/cyan]", total=None)
        state = create_pr(state)
        if state.get("error"):
            prog.stop()
            console.print(f"\n[bold red]Error:[/bold red] {state['error']}")
            sys.exit(1)
        prog.update(t, description="[green]✓ Pull request created[/green]")
        prog.stop()

    console.print()
    console.print(Panel(
        f"[link={state['pr_url']}]{state['pr_url']}[/link]",
        title="[bold green]✅ Pull Request Created[/bold green]",
        border_style="green",
    ))


if __name__ == "__main__":
    main()
