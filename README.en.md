# ArmilGrid

> A job-planning Agent that calls 16 tools (Windows desktop, data stays local): score skills and a resume against a job posting, compute the gap, draft a project and lessons that close it, and keep a question bank, mock interviews and an application log.

[简体中文](README.md) ｜ English

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Version](https://img.shields.io/badge/version-0.32.1-blue.svg)](CHANGELOG.md)
[![Release](https://img.shields.io/github/v/release/Duckweed-yhb/ArmilGrid)](https://github.com/Duckweed-yhb/ArmilGrid/releases/latest)
[![Last Commit](https://img.shields.io/github/last-commit/Duckweed-yhb/ArmilGrid)](https://github.com/Duckweed-yhb/ArmilGrid)

## Contents

- [Project overview](#project-overview) · [Features](#features) · [Architecture](#architecture) · [Tech stack and trade-offs](#tech-stack-and-trade-offs)
- [Quick start](#quick-start) · [Usage](#usage) · [Tools and data](#tools-and-data) · [Tests and evals](#tests-and-evals)
- [Known limits](#known-limits) · [FAQ](#faq) · [Using the skill alone](#using-the-skill-alone) · [Development conventions](#development-conventions)

---

## Project overview

ArmilGrid is a **job-planning Agent** for students preparing for technical internships and graduate hiring. Given a job posting and a resume, the model decides which of 16 tools to call next: it saves the original JD, sets the role scale, scores each requirement, computes the gap, and returns one project that closes the gap and is worth putting on a resume; the project is then split into Markdown lessons. It is not free-form chat advice: every tool call, basis and artifact is constrained, checkable and replayable. The app runs as a Windows desktop app and all data stays on the machine. Model calls use the OpenAI-compatible `/chat/completions` protocol and the endpoint is configurable; with a real model only OpenCode Go's `deepseek-v4.1-flash` has been tested so far.

Five steps: role scale → capability scoring → gap calculation → project and lessons → question bank and mock interviews.

**Current state (v0.32.1)**: 140 unit tests and 8/8 replay cases pass; two real-model runs on the same input gave identical bands on all six items; the Windows x64 release (no Python needed) is on [Releases](https://github.com/Duckweed-yhb/ArmilGrid/releases/latest).

The repository has two independently usable layers:

| Layer | Content | Location |
|---|---|---|
| Skill | Nine methodology modules, usable in any AI assistant that supports skill directories | `skill/` |
| Agent | The same nine modules as 16 tools, plus a loop that decides call order and a desktop UI | `armilgrid/` |

Size: 13 functional modules, about 4,000 lines of Python; the single-file HTML UI is about 2,900 lines with no build step; the only third-party runtime dependency is `pywebview`.

<img src="docs/screenshots/01-task.png" alt="Task view: tool timeline on the left, goal panel, files and artifacts on the right" width="900">

Task view: tool calls and results on the left; goal panel, uploaded files and artifacts on the right. Resumes are uploaded by the user and the app only reads files inside the workspace.

For the visual design system (tokens, components, Do/Don't, coding-agent prompt guide) see [DESIGN.md](DESIGN.md); for Agent architecture and scoring design see [docs/agent/DESIGN.md](docs/agent/DESIGN.md).

## Features

### Role scale and capability scoring

- **JD saved verbatim**: a pasted JD is written to `inbox/JD.md`, and every scale item carries a `why` pointing to the original text; hard requirements (degree, weekly attendance, internship length) are listed separately in the gap report.
- **Direction presets**: without a JD, pick a technical direction and the app drafts a reference scale from offline JD statistics labelled "reference", kept distinct from a scale derived from original text.
- **Six bands and quote gate**: a scale has 2–6 requirements scored 1–5; the six bands 0–5 with criteria, counting evidence and counter-examples live in `data/levels.json`. `save(profile)` requires evidence of at least 12 characters, and band 1+ must quote an original phrase in 「」 — without a quote the item must be stored as band 0.
- **Radar derived from bands**: the six axes aggregate scores via the mapping table in `data/levels.json` (mean within an axis ×2 to 0–10); model-supplied radar values are ignored. Axes with no requirement show "not covered", not zero.
- **Direction market**: skill mention rates and experience signals for 12 technical directions from an offline ByteDance careers JD snapshot (1,714 campus JDs, 10,705 experienced JDs). Rates are JD mentions only — not headcount, offer probability or salary.

### Resume review

- Reads Markdown / TXT / PDF (`pypdf`) / DOCX (`python-docx`); Word tables are flattened to `a | b | c`. Missing optional packages give a clear error; scanned images are not OCR'd.
- Four scores (project evidence, role fit, structure, expression), 25 points each; the total is summed by a tool, never taken from the model's own claim.
- Every comment must cite the resume verbatim; unmatched quotes are rejected. Output goes to `out/resume-review.md` with original text, issue and rewrite per item.

### Projects and courses

- Generates `projects.md` and lesson-by-lesson `course.md` from the gap, plus `resume.md` and `portfolio.md`.
- Six artifact types (`profile`, `report`, `projects`, `course`, `resume`, `portfolio`) are written under fixed file names with minimum validation; they stay editable and archivable.

### Question bank and mock interviews

- 52 general questions with reference answers (Python 12 / Agent 14 / LLM 10 / algorithms 8 / CS basics 8).
- One question at a time, answers recorded verbatim, no finishing before all are answered; the report lands in `out/interview-<time>.md` and a summary in `interviews.json`, with session count and average score across sessions.

### Applications and company data

- 20 companies with public product lines only; the `process` field is always blank and queries return "not recorded" instead of invented interview loops.
- Applications persist across sessions in `applications.json`; the same company and role updates the existing record; `funnel` reports counts and shares by status.

### Sessions and workspace

- Two session kinds: chat Q&A and work tasks (name, goal, scale and artifacts).
- One workspace per session: `inbox` read-only, `work` drafts, `out` artifacts, `data` scale copy; any path escape is rejected.
- Every run writes `runs/<timestamp>/trace.json` (`steps` process + `messages` context) for replay and resume.

## Architecture

![Architecture](docs/architecture.svg)

### Run path

1. A pywebview desktop window or a browser talks to the local `http.server` over 15 routes with 500 ms polling — no SSE or WebSocket.
2. The server creates a workspace and starts one agent loop per request.
3. Each `loop.py` step assembles context (folding oldest steps when over budget) → calls the model → runs the requested tool → feeds the result back; 12 steps by default, configurable 1–60.
4. Tool reads and writes stay inside the session directory; the only external call is one OpenAI-compatible endpoint. Process and context go to `trace.json`.

The model decides which tool to call next. The loop only enforces a step limit, records every step, and feeds errors back instead of swallowing them.

### Layout

```text
armilgrid/            Agent core: loop.py / tools.py / workspace.py / server.py / budget.py / check.py (13 modules)
  web/index.html      Single-file UI (vanilla HTML/CSS/JS, no build)
data/                 Scale, question bank, companies, direction presets and six-band definitions
skill/                Methodology instructions and templates (SKILL.md, references/, templates/, examples/)
evals/cases/          8 fixed replay cases
tests/                140 unit tests
docs/                 agent/DESIGN.md (architecture and acceptance), ROADMAP, architecture.svg, screenshots/
DESIGN.md             Visual design system for coding agents
ArmilGrid.spec        PyInstaller config; output in dist/ArmilGrid/
runs/                 Local session artifacts (gitignored): one folder per run with inbox/work/out/data/trace.json
```

Acceptance criteria are in `docs/agent/DESIGN.md` §2.9 (five items); full tool parameters, data-generation details and more screenshots live in that design and the repository files.

## Tech stack and trade-offs

| Component | Choice | Notes |
|---|---|---|
| Language / server | Python 3.13 + `http.server` | Mostly standard library; 15 routes, no web framework |
| Model calls | `urllib.request` | OpenAI-compatible `/chat/completions`, no retry, no swallowed errors |
| Desktop window | pywebview | Only third-party runtime dependency; PyInstaller makes a Python-free exe |
| UI | Vanilla HTML / CSS / JS | Single file, no build, built-in Markdown renderer |
| Concurrency / config | threading + contextvars, hand-written `.env` | One workspace context per run; no python-dotenv |
| Tests | unittest + ruff | 140 tests, 8 replay cases |
| Optional parsing | pypdf / python-docx | Clear error when missing, no guessing |

### Selection notes

- **No agent framework**: the loop only asks the model, runs tools and feeds results back; framework abstractions hide step, budget and error behaviour.
- **No SSE / WebSocket**: single user on one machine; 500 ms polling is cheaper to build and debug and refresh recovery needs no extra protocol.
- **No RAG / vector search**: 52 questions, 20 companies and 12 direction presets fit in context when needed; a retrieval layer only adds failure surface.
- **No Electron / React, no python-dotenv**: the UI must open offline with no build step; fewer than ten config keys are fine with a hand-written reader.

Full trade-off records are in `docs/agent/DESIGN.md` §2.6.

### Why not a general chat window

| Aspect | General chat | ArmilGrid |
|---|---|---|
| Source of role requirements | Restated by the model, nothing to check | JD saved to `inbox/JD.md`, each item's `why` points at it; without a JD, statistics-derived presets are labelled "reference" |
| Checkability | Quotes and scores cannot be verified | Quotes must match the resume verbatim or are rejected; totals summed by tools; empty scale refuses scoring; unfinished mock interview refuses to close |
| Where artifacts go | Trapped in the conversation | Six artifact types validated under fixed names, workspace-isolated, editable, archivable and replayable |

These are checks in code, not prompt conventions. The cost is a narrower surface: data the library lacks is answered as "not recorded".

## Quick start

### Requirements

| Scenario | Requirement |
|---|---|
| Release build | Windows x64, no Python installation needed |
| From source | Python 3.13 (development and packaging version), `pip install pywebview` |
| Browser mode | Double-click `start.bat`, standard library only |
| Optional | `pypdf` (PDF resumes), `python-docx` (Word resumes) |
| Model | OpenAI-compatible base URL, API key and model name (real model tested only with OpenCode Go / `deepseek-v4.1-flash`) |

### Download and run

Download `ArmilGrid-0.32.1-win64.zip` from [Releases](https://github.com/Duckweed-yhb/ArmilGrid/releases/latest), unzip anywhere and double-click `ArmilGrid.exe`. The first launch creates `.env` and `runs\` beside the exe; unwritable locations such as `Program Files` fall back to `%APPDATA%\ArmilGrid`.

### Model configuration

Open **Settings** in the top right and fill in base URL, API key and model name; changes take effect immediately. The default points at the official DeepSeek endpoint.

| Provider | Base URL | Gateway header | Model name |
|---|---|---|---|
| DeepSeek official (default) | `https://api.deepseek.com/v1` | leave empty | `deepseek-chat` |
| OpenCode Go | `https://opencode.ai/inference/go/v1` | `x-opencode-session` | model id from the subscription, e.g. `deepseek-v4.1-flash` |
| Local Ollama | `http://127.0.0.1:11434/v1` | leave empty | a local tag such as `qwen2.5:14b` |

Runtime knobs: `MAX_STEPS` 1–60 (default 12); `MAX_TOKENS` 4000–2,000,000 (default 65,536) — match the model's context window.

### Running from source

```powershell
python -m venv .venv
.\.venv\Scripts\pip install pywebview
copy .env.example .env
# edit .env and fill in LLM_API_KEY
.\start.bat
```

The browser opens `http://127.0.0.1:8770`, or run one turn from the command line:

```powershell
.\.venv\Scripts\python.exe -m armilgrid "what can I do now and what is missing"
```

Core features use no third-party packages (`urllib`, `os.environ`, `http.server`); PDF/Word parsing is optional and missing packages are named explicitly.

### Packaging

```powershell
.\.venv\Scripts\pip install pywebview pyinstaller
.\.venv\Scripts\pyinstaller ArmilGrid.spec
```

Output is in `dist\ArmilGrid\`; copy the whole folder to a Windows machine without Python.

## Usage

### Two kinds of session

| | Chat | Work task |
|---|---|---|
| Input | One prompt box | Name, one-line goal, technical direction or job JD |
| Behaviour | Answers questions directly | Writes an artifact as each step advances |
| Right panel | Files and artifacts | Goal panel, files, artifacts, drafts |

A work task needs a name (up to 20 characters) and an optional goal; a technical direction and a JD are mutually exclusive (pasting a JD disables the direction dropdown). Without a JD the app drafts from a preset and labels the source, snapshot date and sample size; a bare role name asks for a JD or direction instead of inventing one.

### Interface

- Left: tool calls, arguments and results in time order; right: artifacts and a collapsible goal panel. Reading column is centred at 760px, widening to 880px with the panel collapsed (`Ctrl+\` or `?panel=off`).
- Six themes (Paper, Ink, Dusk, Moss, Clay, Graphite) and four fonts (Sans, Song, Kai, Fang; Song 16px / 1.75 is the default). Theme and font are remembered in the browser; `?theme=ink` / `?font=kai` preview without saving.
- Light frosted-glass materials fall back to opaque surfaces without `backdrop-filter`; Markdown is rendered in-page with no external libraries so the UI works offline.

### History and replay

"Sessions" in the top right lists every run under `runs/`; click to review every tool, argument and result. `?session=xxx` jumps to a session directly. `trace.json` stores both process and full context, so a session can be resumed. Settings write to `.env` and take effect immediately; the key is masked. Stop ends the run before the next step and keeps finished steps and context.

### Command line

```powershell
.\.venv\Scripts\python.exe -m armilgrid app        # open the desktop window
.\.venv\Scripts\python.exe -m armilgrid serve      # local browser service
.\.venv\Scripts\python.exe -m armilgrid "what am I missing"
.\.venv\Scripts\python.exe -m armilgrid --resume runs\20261216-121218\trace.json "continue"
```

The tools and arguments in `[step N]` are chosen by the model — it may read the JD or the resume first and retry another file on error; this is not a hard-coded pipeline.

## Tools and data

### Tool groups

- **Reading materials**: `read_docs`, `read_file`, `ls`, `write_file`, `rm` (drafts only).
- **Scale and scoring**: `set_target` (scale/preset), `jobs` (direction market), `gap`, `radar`, `save` (six artifact types).
- **Practising and tracking**: `quiz` (question bank), `resume` (resume review), `mock` (mock interview), `company`, `apply`, `funnel`.

Adding a tool means adding a function, schema and registry entry in `armilgrid/tools.py`; the loop itself stays unchanged. Full arguments and returns are in `tools.py` and `docs/agent/DESIGN.md`.

### Writes and validation

- Workspace duties are fixed: `inbox/` is read-only and the single source of truth; `work/` is free-form drafts; only `save` may write `out/`.
- `profile`: valid JSON, integer bands 0–5, ids within the scale, evidence at least 12 characters, band 1+ quoting original text in 「」; `radar` is recomputed from bands.
- `report` / `projects` / `course` / `resume` / `portfolio`: fixed file names with minimum length and at least two heading levels.
- Resume scores are summed by tools and every comment must quote the resume; unfinished mock interviews cannot close; an empty scale refuses scoring; missing data is stated as missing.

### Bundled data

| File | Content |
|---|---|
| `data/questions.json` | 52 general questions with reference answers |
| `data/companies.json` | Public product lines of 20 companies; `process` always blank |
| `data/roles.json` | Skill statistics and reference scales for 12 technical directions (77 KB, derived data) |
| `data/levels.json` | Six bands 0–5 with criteria, counting evidence, counter-examples and placement rules |
| `data/applications.json` | Application log template; real records live next to the app |

### Score bands and direction data

- **Six bands**: 0 no evidence / 1 followed along / 2 finished independently / 3 explained trade-offs / 4 handled complexity / 5 set the standard. Criteria, counting evidence and counter-examples live in `data/levels.json`: listing technology names stays at band 2; claiming mastery without verifiable output is not band 5.
- **Three rules easiest to break**: evidence is only this session's material or the user's own words (label self-report); when between bands choose the lower one and state what is missing; integers only, and 0 differs from "not rated".
- **Radar is derived, not scored again**: each requirement maps to one of six axes via the mapping table; the mean band in an axis ×2 gives 0–10. Axes with no requirement show "not covered", not zero. Model-supplied `radar` is dropped and recomputed.
- **Direction data**: offline ByteDance careers JD snapshots (campus snapshot 2026-08-04, 1,714 JDs; experienced snapshots 2026-07-11/13, 10,705 after dedup). `tools/build_roles.py` applies deterministic rules: language merging, mention-rate bands, stage mapping, at most six items, `low_sample` below 30 campus JDs.
- **Boundaries**: ByteDance sample mentions only — not the whole industry, headcount, offer probability or salary; experienced-firm data shows skills 3–5 years out, not entry thresholds. Representative JD links ship with the data; raw corpora are not included.

## Tests and evals

### Replay evals

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\ruff check armilgrid tools tests
.\.venv\Scripts\python.exe -m armilgrid eval          # 8/8 replay; add --twice to compare byte for byte
```

140 unit tests cover end-to-end flows, workspace boundaries, server events and scoring gates. The 8 replay cases record model replies so the whole path (loop, argument parsing, tools, budget, writes) runs in seconds at zero cost. Replay tests the engineering path, not model quality.

### Self-check

```powershell
.\.venv\Scripts\python.exe -m armilgrid check
```

Offline items (tools present, data parses, replay passes, output directory writable) and real-model items (one real run; last two runs agreeing within a one-band tolerance) are judged separately. A real-model item only passes with real runs on the same scale; missing valid configuration shows pending.

### Measured runs

- **2026-12-16**: `deepseek-v4.1-flash` via OpenCode Go converged in 5 steps on an 11-line Markdown resume; a table-laid-out Word resume (36 KB) took 6 steps with table content correctly used as evidence.
- **2026-12-18**: after the v0.32 tightening, two runs on the same `resume.md` and question (sessions `20261218-153453` / `20261218-153523`) produced identical bands on all six items (R1=2, R2=0, R3=0, R4=1, R5=0, R6=0), identical six-axis radar and gap total 19 in both; `check` passes both real-model items with "every band identical". The 12-17 pre-tightening pair had differed by one band on Team collaboration; the quote gate has not reproduced that difference.

## Known limits

- **Six bands are project-defined**: not calibrated against real interview outcomes. They fix the scoring language for the same material; the score is not an interview pass rate, and tools can block structural problems but not a wrong judgement — reports still need a human read.
- **"Two runs agree" means every band differs by at most one**: not byte-identical reports; the prose still varies. This 12-18 pair happened to be identical on every band.
- **Model endpoints**: configurable by the OpenAI-compatible protocol, but a real model has only been tested with OpenCode Go / `deepseek-v4.1-flash`; other endpoints are unverified one by one.
- **Platform**: only Windows x64 is packaged; source browser mode on macOS/Linux is unverified. Portability was verified only as "fresh unzip + isolated user profile launch", not on a physically separate machine.
- **Out of scope**: OCR for scanned/image resumes, cloud accounts and multi-device sync, RAG/vector search, "real company interview questions", live job scraping, non-engineering roles.

## FAQ

- **HTTP 400 after saving settings**: OpenCode Go needs both the `x-opencode-session` header and the model id from the subscription; leave the header empty for other endpoints.
- **It forgot what was said earlier**: a context budget smaller than the model window folds early steps; raise `MAX_TOKENS` and read the original in `trace.json`.
- **PDF / Word resumes fail to read**: check `pypdf` / `python-docx`; scans and full-page images have no text layer and are not supported.
- **Installed under Program Files and cannot write**: the app falls back to `%APPDATA%\ArmilGrid`, where `.env` and `runs\` live.
- **Stop does not interrupt immediately**: an in-flight HTTP request cannot be cancelled; the run ends before the next step and keeps finished steps and context.
- **A zero score / application log across sessions**: zero means no evidence in this material, not inability; applications and mock interview summaries live next to the app and are shared across sessions.

## Using the skill alone

Put the whole `skill/` folder into an assistant's skills directory, or paste `skill/SKILL.md` into the conversation, then say "follow ArmilGrid's process and tell me what to do now". `skill/SKILL.md` is Chinese and `skill/SKILL.en.md` is English; the nine modules map one-to-one to commands.

## Development conventions

- **Bilingual docs**: Chinese is primary, every doc has an `.en.md` counterpart, and `tools/check_docs.py` checks level-2/3 heading structure.
- **Commit messages**: `<type>(<scope>): <description>`, English imperative, capitalised, ≤72 characters, no trailing period — checked by `tools/check_commits.py`.
- **Before committing**: unittest, ruff and `check_docs.py` must pass.
- **Doc map**: visual design system in [DESIGN.md](DESIGN.md); Agent architecture and acceptance in [docs/agent/DESIGN.md](docs/agent/DESIGN.md) §2.9; changes in [CHANGELOG.md](CHANGELOG.md).

## License

MIT
