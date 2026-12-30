"""GitHub operations — fetch files, fork repo, push fixes, create PR."""
from __future__ import annotations
import base64, re, time
from datetime import datetime
from pathlib import Path
from github import Github, GithubException

CODE_EXTENSIONS = {
    ".py", ".js", ".ts", ".jsx", ".tsx",
    ".java", ".go", ".rb", ".rs",
    ".cpp", ".c", ".h", ".cs",
    ".php", ".swift", ".kt",
}
MAX_FILE_SIZE  = 50_000   # bytes — skip huge files
MAX_FILES      = 25       # cap so we stay within Claude's context

_REPO_RE = re.compile(r"github\.com/([^/]+)/([^/.\s]+?)(?:\.git)?/?$")


def _parse_url(repo_url: str) -> tuple[str, str]:
    m = _REPO_RE.search(repo_url)
    if not m:
        raise ValueError(f"Not a valid GitHub repo URL: {repo_url!r}")
    return m.group(1), m.group(2)


class GitHubClient:
    def __init__(self, token: str):
        self.gh   = Github(token)
        self.user = self.gh.get_user()

    # ── fetch ──────────────────────────────────────────────────────────────

    def fetch_repo_files(self, repo_url: str) -> dict[str, str]:
        """Return {path: content} for every code file in the repo (up to MAX_FILES)."""
        owner, name = _parse_url(repo_url)
        repo   = self.gh.get_repo(f"{owner}/{name}")
        files: dict[str, str] = {}
        self._walk(repo, "", files)
        return files

    def _walk(self, repo, path: str, acc: dict[str, str]) -> None:
        if len(acc) >= MAX_FILES:
            return
        try:
            items = repo.get_contents(path)
        except GithubException:
            return
        for item in items:
            if len(acc) >= MAX_FILES:
                return
            if item.type == "dir":
                self._walk(repo, item.path, acc)
            elif item.type == "file":
                ext = Path(item.path).suffix.lower()
                if ext in CODE_EXTENSIONS and item.size < MAX_FILE_SIZE:
                    raw = base64.b64decode(item.content).decode("utf-8", errors="ignore")
                    acc[item.path] = raw

    # ── PR ─────────────────────────────────────────────────────────────────

    def create_pr(
        self,
        repo_url:       str,
        fixed_files:    dict[str, str],
        review_summary: str,
    ) -> str:
        """Fork repo → apply fixes on a branch → open PR. Returns PR URL."""
        owner, name = _parse_url(repo_url)
        original    = self.gh.get_repo(f"{owner}/{name}")

        # Fork (idempotent)
        try:
            fork = self.user.create_fork(original)
            time.sleep(3)                               # GitHub needs a moment after fork
        except GithubException:
            fork = self.gh.get_repo(f"{self.user.login}/{name}")

        branch = f"ai-review-{datetime.utcnow().strftime('%Y%m%d-%H%M%S')}"
        base_sha = fork.get_git_ref(f"heads/{fork.default_branch}").object.sha

        # Create branch (idempotent)
        try:
            fork.create_git_ref(f"refs/heads/{branch}", base_sha)
        except GithubException:
            pass

        # Push each fixed file
        for fpath, new_content in fixed_files.items():
            try:
                existing = fork.get_contents(fpath, ref=branch)
                fork.update_file(
                    fpath,
                    f"fix: AI review suggestion — {fpath}",
                    new_content,
                    existing.sha,
                    branch=branch,
                )
            except GithubException:
                fork.create_file(
                    fpath,
                    f"fix: AI review suggestion — {fpath}",
                    new_content,
                    branch=branch,
                )

        # Open PR on the original repo
        pr = original.create_pull(
            title="🤖 AI Code Review — Suggested Fixes",
            body=review_summary,
            head=f"{self.user.login}:{branch}",
            base=original.default_branch,
        )
        return pr.html_url
