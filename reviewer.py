"""Claude-powered code review — returns structured issues + fixed file contents."""
from __future__ import annotations
import json, os
from dataclasses import dataclass, field
import anthropic

SYSTEM_PROMPT = """\
You are a senior software engineer doing a thorough code review.
Always reply with a single JSON object — no markdown fences, no commentary outside the JSON.
"""

USER_PROMPT = """\
Review the code files below. For every real problem you find, add an entry to "issues".
For every file that needs a fix, include the COMPLETE corrected file content in "fixed_files".

Return exactly this JSON shape:
{
  "summary": "2-3 sentence overall assessment",
  "issues": [
    {
      "file":        "path/to/file.py",
      "line":        42,
      "severity":    "critical|high|medium|low",
      "category":    "bug|security|performance|style|error-handling",
      "description": "What is wrong and why it matters",
      "fix":         "The specific change to make"
    }
  ],
  "fixed_files": {
    "path/to/file.py": "<complete corrected file content>"
  },
  "pr_body": "Markdown body for the GitHub PR, listing all issues and fixes clearly"
}

Code files:
{files_block}
"""


@dataclass
class ReviewResult:
    summary:     str
    issues:      list[dict]            = field(default_factory=list)
    fixed_files: dict[str, str]        = field(default_factory=dict)
    pr_body:     str                   = ""


class CodeReviewer:
    def __init__(self, api_key: str, model: str = ""):
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY is not set or is empty.")
        self.client = anthropic.Anthropic(api_key=api_key)
        self.model  = model or os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-20241022")

    def review(self, files: dict[str, str]) -> ReviewResult:
        files_block = "\n\n".join(
            f"### {path}\n```\n{content}\n```"
            for path, content in files.items()
        )
        prompt = USER_PROMPT.replace("{files_block}", files_block)

        msg = self.client.messages.create(
            model=self.model,
            max_tokens=8192,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}],
        )

        if not msg.content:
            raise ValueError("Claude returned an empty response (no content blocks).")

        raw = msg.content[0].text.strip()
        data = self._extract_json(raw)
        return ReviewResult(
            summary=data.get("summary", ""),
            issues=data.get("issues", []),
            fixed_files=data.get("fixed_files", {}),
            pr_body=data.get("pr_body", data.get("summary", "")),
        )

    @staticmethod
    def _extract_json(raw: str) -> dict:
        """Extract the first complete JSON object from raw text.

        Tries a direct parse first, then falls back to scanning for the
        opening brace and using JSONDecoder.raw_decode() so that greedy
        regex issues with nested braces are avoided.
        """
        # Fast path: the entire response is valid JSON.
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            pass

        # Slow path: find the first '{' and decode from there.
        start = raw.find("{")
        if start == -1:
            raise ValueError(f"No JSON object found in Claude response: {raw[:300]}")
        try:
            obj, _ = json.JSONDecoder().raw_decode(raw, start)
            return obj
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"Failed to parse JSON from Claude response: {exc}\n"
                f"Response prefix: {raw[:300]}"
            ) from exc
