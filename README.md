# Code Review Agent 🤖

> Built in the **Python AI Agents — Zero to Deploy** series on [YouTube](https://www.youtube.com/@CodePracticeLearn)

Paste any public GitHub repo URL — this agent reviews the code with Claude AI and **opens a pull request with the fixes**.

---

## What it does

1. Fetches all code files from a public GitHub repo
2. Sends them to Claude for a full code review (bugs, security, performance, style)
3. Gets back structured issues **and** corrected file contents
4. Forks the repo → creates a branch → pushes fixes → opens a PR

---

## Quick start

```bash
# 1. Clone
git clone https://github.com/CodePracticeLearn/code-review-agent.git
cd code-review-agent

# 2. Create virtual environment
python3 -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Set up your keys
cp .env.example .env
# → edit .env and fill in ANTHROPIC_API_KEY and GITHUB_TOKEN
```

---

## Get your API keys

| Key | Where to get it |
|-----|----------------|
| `ANTHROPIC_API_KEY` | [console.anthropic.com](https://console.anthropic.com) → API Keys |
| `GITHUB_TOKEN` | GitHub → Settings → Developer settings → Personal access tokens → Generate new token (classic) → tick **repo** scope |

---

## Run it

```bash
# Review any public repo
python -m code_review_agent.cli https://github.com/someone/their-repo

# Or start the API server
uvicorn code_review_agent.server:app --reload
# Then POST to http://localhost:8000/review
```

---

## Project structure

```
code_review_agent/
├── agent.py          # LangGraph orchestration: fetch → review → PR
├── github_client.py  # GitHub API — fetch files, fork, create PR
├── reviewer.py       # Claude API — structured code review
├── cli.py            # Rich terminal UI
└── server.py         # FastAPI endpoint (for deploy)
```

---

## Series episodes

| EP | Topic | What you build |
|----|-------|---------------|
| EP1 | Setup | Clone this repo, set up Python + VS Code, run your first script |
| EP2 | GitHub API | `github_client.py` — fetch files from any public repo |
| EP3 | Claude Review | `reviewer.py` — send code to Claude, parse structured issues |
| EP4 | LangGraph | `agent.py` — wire everything into a stateful agent graph |
| EP5 | Scale | Handle large repos, stream output |
| EP6 | App | `cli.py` + `server.py` — Rich terminal + FastAPI |
| EP7 | Deploy | Docker + Railway — live URL anyone can hit |
| EP8 | Ship | Package as a CLI tool, list it on Gumroad |

---

## Security note

Never commit your `.env` file. It is in `.gitignore`. Only commit `.env.example`.
