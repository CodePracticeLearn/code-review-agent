"""
FastAPI server — exposes the Code Review Agent as an HTTP endpoint.

POST /review  { "repo_url": "https://github.com/owner/repo" }

Run:
  uvicorn code_review_agent.server:app --reload
"""
from __future__ import annotations
from fastapi          import FastAPI, HTTPException
from pydantic         import BaseModel, AnyHttpUrl
from .agent           import run

app = FastAPI(
    title="Code Review Agent",
    description="Paste a public GitHub repo URL — Claude reviews the code and opens a PR with fixes.",
    version="1.0.0",
)


class ReviewRequest(BaseModel):
    repo_url: AnyHttpUrl


class IssueOut(BaseModel):
    file:        str
    line:        int | None
    severity:    str
    category:    str
    description: str
    fix:         str


class ReviewResponse(BaseModel):
    summary:         str
    issues:          list[IssueOut]
    fixed_files:     list[str]        # just the paths
    pr_url:          str
    error:           str


@app.post("/review", response_model=ReviewResponse)
def review_repo(req: ReviewRequest) -> ReviewResponse:
    result = run(str(req.repo_url))
    if result.get("error"):
        raise HTTPException(status_code=400, detail=result["error"])

    review = result["review"]
    if review is None:
        raise HTTPException(status_code=500, detail="Review result unavailable.")

    return ReviewResponse(
        summary=review.summary,
        issues=[IssueOut(**i) for i in review.issues],
        fixed_files=list(review.fixed_files.keys()),
        pr_url=result.get("pr_url", ""),
        error="",
    )


@app.get("/health")
def health():
    return {"status": "ok"}
