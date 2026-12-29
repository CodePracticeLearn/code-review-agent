"""Claude-powered code review — returns structured issues + fixed file contents."""
from __future__ import annotations
import json, re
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
    def __init__(self, api_key: str, model: str = "claude-opus-4-5"):
        self.client = anthropic.Anthropic(api_key=api_key)
        self.model  = model

    def review(self, files: dict[str, str]) -> ReviewResult:
        files_block = "\n\n".join(
            f"### {path}\n```\n{content}\n```"
            for path, content in files.items()
        )
        prompt = USER_PROMPT.format(files_block=files_block)

        msg = self.client.messages.create(
            model=self.model,
            max_tokens=8192,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}],
        )

        raw = msg.content[0].text.strip()
        # Strip markdown fences if the model added them despite the instruction
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)

        data = json.loads(raw)
        return ReviewResult(
            summary=data.get("summary", ""),
            issues=data.get("issues", []),
            fixed_files=data.get("fixed_files", {}),
            pr_body=data.get("pr_body", data.get("summary", "")),
        )
