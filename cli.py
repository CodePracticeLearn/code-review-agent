"""
Rich CLI — the main interface for the Code Review Agent.

Usage:
  python -m code_review_agent.cli https://github.com/owner/repo
"""
from __future__ import annotations
import sys
from dotenv import load_dotenv
load_dotenv()
from rich.console    import Console
from rich.panel      import Panel
from rich.table      import Table
from rich.progress   import Progress, SpinnerColumn, TextColumn
from rich.markdown   import Markdown
from rich            import box

from .agent import run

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


def main():
    if len(sys.argv) < 2:
        console.print("[red]Usage:[/red]  python -m code_review_agent.cli <github-repo-url>")
        sys.exit(1)

    repo_url = sys.argv[1]
    _banner()

    with Progress(
        SpinnerColumn(), TextColumn("[progress.description]{task.description}"),
        console=console, transient=True,
    ) as progress:
        task = progress.add_task("Fetching repo files from GitHub…", total=None)
        # We call run() — it blocks, but we update description between internal steps
        # via a wrapper that re-uses the same progress bar
        result = run(repo_url)

    if result.get("error"):
        console.print(f"\n[bold red]Error:[/bold red] {result['error']}")
        sys.exit(1)

    review = result["review"]

    # ── Summary ──────────────────────────────────────────────────────────
    console.print()
    console.print(Panel(
        Markdown(review.summary),
        title="[bold]Review Summary[/bold]",
        border_style="green",
    ))

    # ── Stats ─────────────────────────────────────────────────────────────
    total   = len(review.issues)
    n_crit  = sum(1 for i in review.issues if i.get("severity") == "critical")
    n_fixed = len(review.fixed_files)
    console.print(
        f"\n  Found [bold]{total}[/bold] issue(s) · "
        f"[bold red]{n_crit}[/bold red] critical · "
        f"[bold green]{n_fixed}[/bold green] file(s) auto-fixed\n"
    )

    # ── Issues table ──────────────────────────────────────────────────────
    if review.issues:
        _issues_table(review.issues)

    # ── PR link ───────────────────────────────────────────────────────────
    pr_url = result.get("pr_url", "")
    if pr_url:
        console.print()
        console.print(Panel(
            f"[link={pr_url}]{pr_url}[/link]",
            title="[bold green]✅ Pull Request Created[/bold green]",
            border_style="green",
        ))
    elif n_fixed == 0:
        console.print("[dim]No auto-fixable issues found — no PR created.[/dim]")


if __name__ == "__main__":
    main()
