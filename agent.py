"""
LangGraph orchestration for the Code Review Agent.

State flow:
  fetch_repo → review_code → (create_pr if fixes exist | done)

Run:
  python -m code_review_agent.agent --repo https://github.com/owner/repo
"""
from __future__ import annotations
import os
from typing import TypedDict
from langgraph.graph import StateGraph, END

from .github_client import GitHubClient
from .reviewer      import CodeReviewer, ReviewResult


# ── State ──────────────────────────────────────────────────────────────────

class AgentState(TypedDict):
    repo_url:    str
    files:       dict[str, str]
    review:      ReviewResult | None
    pr_url:      str
    error:       str


# ── Nodes ──────────────────────────────────────────────────────────────────

def _gh(state: AgentState) -> GitHubClient:
    return GitHubClient(os.environ["GITHUB_TOKEN"])

def _reviewer(state: AgentState) -> CodeReviewer:
    return CodeReviewer(os.environ["ANTHROPIC_API_KEY"])


def fetch_repo(state: AgentState) -> AgentState:
    try:
        files = _gh(state).fetch_repo_files(state["repo_url"])
        return {**state, "files": files}
    except Exception as e:
        return {**state, "error": str(e)}


def review_code(state: AgentState) -> AgentState:
    if state.get("error"):
        return state
    if not state["files"]:
        return {**state, "error": "No code files found in this repository."}
    try:
        result = _reviewer(state).review(state["files"])
        return {**state, "review": result}
    except Exception as e:
        return {**state, "error": str(e)}


def create_pr(state: AgentState) -> AgentState:
    if state.get("error"):
        return state
    review: ReviewResult = state["review"]
    if not review.fixed_files:
        return {**state, "pr_url": ""}    # nothing to push
    try:
        url = _gh(state).create_pr(
            state["repo_url"],
            review.fixed_files,
            review.pr_body,
        )
        return {**state, "pr_url": url}
    except Exception as e:
        return {**state, "error": str(e)}


# ── Routing ────────────────────────────────────────────────────────────────

def _should_create_pr(state: AgentState) -> str:
    if state.get("error"):
        return "done"
    review: ReviewResult | None = state.get("review")
    if review and review.fixed_files:
        return "create_pr"
    return "done"


# ── Graph ──────────────────────────────────────────────────────────────────

def build_graph() -> StateGraph:
    g = StateGraph(AgentState)
    g.add_node("fetch_repo",  fetch_repo)
    g.add_node("review_code", review_code)
    g.add_node("create_pr",   create_pr)

    g.set_entry_point("fetch_repo")
    g.add_edge("fetch_repo",  "review_code")
    g.add_conditional_edges("review_code", _should_create_pr,
                            {"create_pr": "create_pr", "done": END})
    g.add_edge("create_pr", END)
    return g.compile()


GRAPH = build_graph()


def run(repo_url: str) -> AgentState:
    initial: AgentState = {
        "repo_url":  repo_url,
        "files":     {},
        "review":    None,
        "pr_url":    "",
        "error":     "",
    }
    return GRAPH.invoke(initial)


# ── CLI entry ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import argparse, pprint
    p = argparse.ArgumentParser()
    p.add_argument("--repo", required=True, help="GitHub repo URL")
    args = p.parse_args()
    result = run(args.repo)
    pprint.pp(result)
