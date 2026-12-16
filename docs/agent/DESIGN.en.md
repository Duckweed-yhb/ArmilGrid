# ArmilGrid Agent · Design

> Version: 1.0 (matches 0.27.0, implemented)
> Status: Parts I and II are the pre-build design; Part III is the 2026-12-16 check against the code
> One document answers three things: what this agent can do, how it is put together, and how far your Python has to go before building it yourself.
> Related: [README.en.md](../../README.en.md) (front page) · skill layer [SKILL.en.md](../../SKILL.en.md) (capability source) · [methodology.en.md](../../references/methodology.en.md) (decision rules and data discipline)

---

## Contents

- [Part I — Capabilities](#part-i--capabilities)
- [Part II — Architecture](#part-ii--architecture)
- [Part III — Python prerequisites: what was estimated, what was actually used](#part-iii--python-prerequisites-what-was-estimated-what-was-actually-used)
- [Appendix — Mapping to the skill layer](#appendix--mapping-to-the-skill-layer)

---

## Part I — Capabilities

> **In one line**: ArmilGrid Agent is the agent-side upgrade of this repository's skill layer — it keeps the nine career modules and adds three new layers (proactive orchestration, cross-session memory, a visual dashboard), turning "you ask, it answers" into a career coach that runs on its own.
> **Status legend**: ⚪ to confirm / 🟢 settled / 🔵 in progress

### 1.1 Capability overview

```
ArmilGrid Agent (three layers)
├── Agent runtime (kernel, required)
│   ├── Intent parsing      goals, background, emotions → tasks
│   ├── Planning            multi-step flow (role → gaps → project → course)
│   ├── Tool calls          the nine career modules as tools
│   ├── Reflection          write-back, difficulty calibration, re-routing
│   └── Follow-up           cross-session resume, reminders, reviews (opt-in)
│
├── Tool layer (nine modules, pluggable)
│   ├── Role radar          ├── Gap analysis
│   ├── Project generator   ├── Course builder
│   ├── Portfolio           ├── Resume gen & review
│   ├── Mock test + interview ├── Company intel
│   └── Full pipeline simulation
│
└── Memory and data layer
    ├── Session memory      context of the current conversation
    ├── Long-term profile   career-profile (profile, goals, projects, difficulty)
    ├── Vector index (RAG)  resumes / courses / reviews, searchable
    └── Progress            lesson checkmarks, milestones

Cross-cutting: dashboard (radar / progress / roadmap) · local data ownership · exportable
```

### 1.2 Runtime (kernel) capabilities

| Capability | What it does | Status |
|------|------|:---:|
| Intent parsing | Reads target role, experience level, time budget and emotional signals from natural language | ⚪ |
| Planning | Drives the multi-stage flow (role → gaps → project → course) automatically | ⚪ |
| Tool calls | Wraps the nine modules as tools, calls them on demand, parses results | ✅ |
| Reflection | Writes back after each stage, shifts difficulty on user feedback, re-routes | ⚪ |
| Follow-up | Resumes last progress across sessions, reminds at milestones, stage reviews (opt-in) | ⚪ |
| Unified contract | One schema for tool input/output — auditable, rollback-able | ✅ |

### 1.3 Tool layer (the nine career modules)

> All inherited from the skill layer, upgraded from "a flow inside a prompt" to "structured tool interfaces".

#### 1.3.1 Role targeting and capability radar

- Reads interests and background, locks 1–3 target roles, and produces a six-axis radar (language & frameworks / data & storage / engineering practice / architecture / domain knowledge / soft skills).

#### 1.3.2 Skill gap analysis

- Compares the current level against the role's requirements, ranks gaps by impact × urgency, and attacks the critical 20% first.

#### 1.3.3 Project generator

- Generates industrial-complexity project ideas aimed at the gaps — stack, predicted difficulties, acceptance criteria; no toy projects.

#### 1.3.4 Course builder

- Splits a chosen project into learning-by-doing Markdown lessons; each lesson carries a knowledge increment plus a project increment, with checkable acceptance criteria.

#### 1.3.5 Portfolio builder

- Turns projects into resume highlights: bullet rewrites plus a GitHub README guide.

#### 1.3.6 Resume generation and review

- Generation: drafts a version from the profile, projects and course sign-offs, one per role, and emits structured JSON for the local editor (`tools/resume-builder/index.html`).
- Review: scores across six dimensions (scannability / results over duties / role fit / project description / differentiation / polish) and lists issues as must-fix, should-fix, nice-to-have.

#### 1.3.7 Mock written test and interview

- Test: timed questions, scored one by one. Interview: one question at a time, feedback after each answer, strengths and gaps written back at the end.

#### 1.3.8 Company intelligence

- Verifies interview flow, written-test style and pay — every fact with a source and a date; fields without public data stay empty, never invented.

#### 1.3.9 Full pipeline simulation

- Apply → screening → written test → interview → outcome, with hard gates between stages and "simulated verdict" kept separate from "real advice".

### 1.4 Capabilities the agent adds (not in the skill)

| Capability | What it does | Status |
|------|------|:---:|
| Proactive follow-up | No need to retype commands each time; resumes last progress, reviews at milestones | ⚪ |
| Cross-session memory | Profile plus vector index, so the next session remembers your goals and progress | ⚪ |
| Task orchestration | One instruction drives a whole pipeline instead of one call per step | ⚪ |
| Visual dashboard | Capability radar, learning progress and roadmap rendered visually | ⚪ |
| Data ownership and export | Everything stays local; exportable as Markdown / JSON | ⚪ |

### 1.5 Capability tiers (suggested build order)

| Tier | Meaning | Capabilities |
|------|------|-----------|
| **P0 · Foundation** | Runtime and memory first | Intent parsing, tool calls, unified contract, profile persistence |
| **P1 · Core tools** | Straight port from the skill | Role targeting, gap analysis, project generation, course generation |
| **P2 · Job-hunt loop** | For real applications | Resume review, mock test and interview, portfolio |
| **P3 · Network and proactivity** | Needs the network and scheduling | Company intel, pipeline simulation, follow-up, dashboard |

> Suggestion: stand up the P0 skeleton and port the P1 tools to get the "role → project → course" minimal loop working; then add the job-hunt loop and the proactive layer.

### 1.6 Boundaries and trade-offs

| Trade-off | Why |
|------|------|
| Not a general assistant | Stays on career growth; does not compete with general-purpose AI |
| No invented company data | Inherits the skill's data discipline: unknown stays blank |
| The user's profile is authoritative | No guessing; self-assessment outranks inference |
| Follow-up is off by default | Respects the user; opt-in only |
| Sensitive data stays off the network | Profiles are local and exportable |

### 1.7 Decisions

| # | Decision | Outcome |
|---|---------|---------|
| 1 | Agent runtime | In-house lightweight loop; LangGraph rejected (§2.6) |
| 2 | Memory shape | Markdown profile + JSON state; no vector store yet (§2.6) |
| 3 | Integration form | CLI plus a local web UI, stdlib `http.server` with one HTML page; Electron / React rejected (§2.6) |
| 4 | Build a web dashboard | UI is done (tool calls left, artifacts right); real charts wait for stage 5 (§2.7) |
| 5 | Relationship to Crafts-Island | Unrelated to the 2027 spring internship; parked |

---

## Part II — Architecture

### 2.1 Positioning

Upgrade the skill layer from "an instruction file your assistant reads" to "a career growth agent that runs on its own":

- **Kernel (agent runtime)**: intent → planning → tool calls → reflection → follow-up
- **Tool layer**: the nine career modules wrapped as tools (a direct deposit from the skill)
- **Memory layer**: session memory + long-term profile + vector index RAG
- **Cross-cutting**: visual dashboard, data ownership and export

### 2.2 Architecture at a glance

```
Entry layer      chat (inside your assistant) · web dashboard · CLI / API
      ↓ natural language / intent
Agent runtime    intent → planning → tool calls → reflection → follow-up
                 (parse goals)  (multi-step)  (invoke tools)  (write back)  (resume)
      ↓ calls (unified schema)
Tool layer       role radar · gap analysis · project generator · course builder ·
                 portfolio · resume review · mock test & interview ·
                 company intel · full pipeline simulation
      ↓ read / write
Memory layer     session memory · long-term profile career-profile ·
                 vector index (RAG) · learning progress
```

### 2.3 Layers

#### 2.3.1 Agent runtime (kernel)

| Component | Responsibility |
|------|------|
| Intent parsing | Reads target role, experience level, time budget, emotional signals |
| Planning and orchestration | Multi-stage flow (role → gaps → project → course → job hunt), skippable and re-enterable |
| Tool calls | Calls the nine modules through a tool registry with a unified input/output schema |
| Reflection | Writes back after each stage, shifts difficulty on feedback, re-routes |
| Follow-up | Cross-session resume, milestone reminders, stage reviews (user can turn off) |

#### 2.3.2 Tool layer

Each career module is one tool with `name / description / input_schema / output_schema`. Rules:

- All inherit the skill's methodology (`references/methodology.md`)
- Results separate "inferred from general experience" from "verifiable facts"
- Sensitive data (e.g. real resume details) is processed locally only

#### 2.3.3 Memory and data layer

- Long-term profile: `career-profile.md` (profile, target roles, capability matrix, projects, difficulty preference) — the user's profile is authoritative
- Vector index: embeddings over resumes, courses and reviews, enabling RAG retrieval
- Progress: lesson checkmarks and milestones, read by the follow-up layer

### 2.4 One typical data flow

```
User: "I want to move from electrical engineering to backend, 10 hours a week, plan a year for me"
  ↓ intent: goal=backend · start=electrical · budget=10h/week · horizon=1 year
  ↓ planning: role → gaps → project → course
  ↓ tool calls: role radar (six-axis picture) → gap analysis (ranked) → project generator (2-3) → course builder
  ↓ reflection: calibrate difficulty to the time budget, write it into career-profile
  ↓ returns: route + first project + first lesson; marks "resume from here next time"
  ↓ (with follow-up on) next week it reviews lesson one and nudges you forward
```

### 2.5 From skill to agent

```
skill layer (today: SKILL.md instruction file)
   │  nine modules = candidates for tools
   │  methodology  = decision rules
   │  profile      = memory prototype
   ▼
ArmilGrid Agent (this project, the goal)
   │  tool layer: nine modules → tools (ported almost unchanged)
   │  kernel: new runtime (orchestration / reflection / follow-up / memory)
   ▼
A career growth agent that runs on its own
```

> Key insight: the module boundaries and methodology discipline accumulated in the skill stage are exactly the natural skeleton for tool-ification — the smoothest path for "a skill that later grows into an agent".

### 2.6 Tech stack (settled, 2026-12-15)

| Layer | Settled | Rejected | Why rejected |
|---|---|---|---|
| Agent runtime | In-house single-file loop, `while` + tool_calls, about 100 lines | LangGraph | A graph executor is a black box; it cannot explain "why this tool at step 3". A hand-written loop puts every step in the trace |
| LLM access | OpenAI-compatible `/chat/completions`, raw HTTP | LangChain, openai SDK | Wrappers swallow the raw error; debugging loses the HTTP status and the response body |
| Third-party dependencies | Zero. `urllib` + `json` + `pathlib`. The only options are `pypdf` (PDF) and `python-docx` (Word): install them and those formats open, skip them and the project still runs | requests, httpx, pydantic | Small data; every extra package is one more thing you cannot explain in an interview |
| Storage | Profile as Markdown, runtime state as JSON | SQLite | No concurrency or query needs; JSON opens in an editor |
| Retrieval | Filename plus keyword filter | Vector store / embeddings | Of 186 markdown files only a few dozen are ever relevant; vectors solve a problem that does not exist here |
| Entry point | CLI plus a local web UI (stdlib `http.server` + one HTML page) | Electron / React / bundling | The former runs from three files, the latter needs node and a build chain; the UI lays every tool call on screen and reads no worse than a terminal |

> Settled 2026-12-15. A row changes only when its "why rejected" stops being true — not because a newer technology exists.

### 2.7 Roadmap

| Stage | Goal | Key actions | Status |
|------|------|---------|:---:|
| **Stage 1 · Foundation** | Agent skeleton | Runtime + intent parsing + unified contract + profile persistence | ✅ |
| **Stage 2 · Port the tools** | Minimal loop | Read profile → score gaps → write the report; "input → output → artifact" works end to end | ✅ |
| **Stage 3 · Job-hunt loop** | Real applications | Resume review / mock test and interview / portfolio | ✅ |
| **Stage 4 · Network and proactivity** | Smart follow-up | Company intel online / full pipeline simulation / cross-session memory / proactive reviews | ⚪ |
| **Stage 5 · Dashboard** | Visualisation | Capability radar, progress, roadmap | 🟡 |

Stage 2 covers only read → compute → write; project and course generation wait for stage 3, because they need stable gap scores as input.

Stage 5 today is the UI plus character bars (`radar` draws `█` into `radar.md`), not real charts. A line or radar chart means generating SVG, which belongs to "if you have decided not to, do not half-do it" — character bars read fine in a terminal and in the browser, and a chart library for looks alone is not worth it.

"Company intel online" in stage 4 is out of scope: scraping job boards is the job of a library like `JobSpy`; this project queries a local database and says so when it misses.

### 2.8 Current state and next steps

#### 2.8.1 Repository layout

```
ArmilGrid/
├── README.md / README.en.md      front page (positioning)
├── start.bat                     double-click to launch the UI
├── armilgrid/                    agent-layer code
│   ├── loop.py                   the while loop; accepts injected model and messages
│   ├── budget.py                 context budget: truncate + fold
│   ├── tools.py                  fifteen tools + schemas
│   ├── workspace.py              session workspace: inbox / work / out / data + bounds check
│   ├── server.py                 local server: sessions, uploads, runs, history
│   ├── evals.py / check.py       replay evals / self-check
│   ├── trace.py                  process + context into one file
│   └── web/index.html            the single-page UI
├── evals/cases/                  five fixed tasks
├── skill/                        skill layer (SKILL.md nine modules + references + templates + examples)
├── docs/agent/DESIGN.md          this document (capabilities + architecture + Python prerequisites)
└── data/ · runs/                 blank rubric and empty databases · one directory per session (data lives there)
```

#### 2.8.2 Data boundary: one workspace per session

Before this version the agent read the directory named by `ARMIL_DOCS`. That only works for one person: on another machine, or for another user, it opens to an empty directory and the model starts guessing `/home` and `/Users`. **That is not a missing feature — it is a data boundary set in the wrong place, leaving "what this machine looks like" for the model to guess.**

The structure now:

```text
runs/<timestamp>/
  inbox/      what the user uploaded — the only place the agent reads
  out/        artifacts
  data/       a copy of the rubric (target.json and the three databases)
  trace.json  process + context
```

Four rules:

1. **The model never fills in an absolute path.** `read_docs()` with no arguments lists the whole inbox; `read_file("resume.md")` uses a relative path. No drive letter appears in any model-visible argument again.
2. **Bounds are enforced in code, not by good behaviour.** `Workspace.safe()` resolves a relative path inside the inbox; `../..`, `/etc/passwd` and `C:/Windows` all return `None`.
3. **The rubric goes straight into the system prompt, not behind a path.** The six ids, names and target scores are in the prompt, so the model never has to read a file — pointed at a path earlier, it tried to `read_file` something it could not reach and then answered "I cannot access the rubric".
4. **An empty inbox forbids improvising.** With nothing uploaded, the system prompt requires asking the user for materials; a test holds this (`test_empty_inbox_makes_agent_ask`).

Concurrency uses a `ContextVar` rather than module globals: `ThreadingHTTPServer` runs several sessions at once, and module-level variables would cross.

**PDF and Word are both optional dependencies.** The check lives in `has_pdf()` / `has_docx()`, sharing `_installed()`. Without the library, that suffix never enters `files()` — not listing it means there is no "listed, then failed halfway". With it, `read_file` extracts text: PDF up to 80000 characters (`PDF_MAX_CHARS`), Word paragraph by paragraph with tables flattened to `a | b | c`. Scanned PDFs (no text layer) and image-only docx files say "cannot read; needs OCR" instead of guessing. The core stays dependency-free, and CI stays green without either library.

**The limit is characters, not pages.** It used to be "first 30 pages", but page count is a bad proxy: a scanned page holds 0 characters, a text page tens of thousands, and a resume is one or two pages — 30 pages constrains nothing for a resume while cutting a long document at an arbitrary point. It now stops at a character budget, with 200 pages only as a hard stop, and the message says "extracted the first N pages (character budget reached)". A resume is always read in full.

**Word must flatten tables.** Resumes lay out projects as table rows (project | time | responsibility), and reading paragraphs alone reads half the document. Consecutive blank lines collapse into one so a single page does not yield a pile of empty lines.

The side effect is good: a session directory carries its own inbox and data, so copying the directory to another machine reproduces the run, and item 5 "portable" in §2.9 moves from "unverified" to "structurally true".

#### 2.8.3 Application shape: carry on, configure, stop

The UI is not "run one turn and show it"; it is built as something you keep using. Three hard requirements:

1. **Carry on.** The previous messages are read from `trace.json` and handed to `loop.run`, replacing only the first system message — it lists the files in the inbox, which may have changed. Without this the UI looks like a conversation while every turn starts from nothing, the most typical form of a "fake application".
2. **Configure in the UI.** Key, model and gateway header are written to `.env`; `save_env()` keeps comments and other keys and updates `os.environ`, so no restart is needed. An empty value means "leave this alone", otherwise one save wipes the existing key. The key is returned as its first six and last four characters, never whole.
3. **Stop.** `should_stop` is checked at the top of each step and `trace.save` still runs before returning, so finished steps are kept. A request already in flight cannot be interrupted — that is stated, not glossed over.

Two small things follow: the history list shows a session title (its first user message), and clicking one switches to that session.

**Replay renders by message, never by step.** Steps flatten all turns into one timeline, so replaying a multi-turn session shows "one question, two answers". Replay now rebuilds user / assistant / tool messages per turn, with each tool call carrying the arguments it was given. When the assistant talks and calls a tool in the same message, that text renders as a small "thinking out loud" line — otherwise "let me save this first" appears before the tool call and the final answer shows up above it.

**Answers have to be typeset.** The model writes markdown; plain `textContent` spills `**`, `#` and `|` at the reader, and a `save` call's arguments take a second `JSON.stringify` so `\n` prints as two characters and a 3000-character report becomes a wall. The page carries its own renderer of about a hundred lines (headings, lists, tables, code, quotes, inline code, bold), escaping `& < > "` before it builds anything and pulling in no CDN — the page has to open offline, and an external dependency would mean requiring a network.

#### 2.8.4 Open questions

- [x] Agent runtime (in-house lightweight; LangGraph rejected)
- [x] Memory shape (Markdown profile + JSON state first; no vector store yet)
- [x] Tech stack settled (§2.6)
- [x] Project-level acceptance (§2.9)
- [x] Data boundary (§2.8.2)
- [x] Application shape: carry on / configure in the UI / stop (§2.8.3)
- [ ] Whether to fold this into Crafts-Island as a "career growth islander" (unrelated to the 2027 spring internship; parked)

#### 2.8.5 Next steps

1. Stay on stage one until loop plus one tool works end to end
2. Move the skill's minimal loop across in stage two (read profile → score gaps → list learning items)
3. Before writing code for any new tool, update the acceptance items in §2.9

### 2.9 Project-level acceptance (what "done" means)

Not "how far you studied" — "what comes out".

```powershell
python -m armilgrid "what can I do now, and what am I missing"
```

One command, and five items must all hold:

| # | Item | How to verify |
|---|---|---|
| 1 | Reads real material | The file count in the output matches the inbox, with no absolute path anywhere |
| 2 | Process is replayable | `runs/<session>/trace.json` holds the arguments and results of every tool call |
| 3 | Artifacts land on disk | `career-profile.md` exists with now / target / gap sections |
| 4 | Conclusions are stable | Same input twice, same number of gap items and the same ids (wording may move, conclusions may not) |
| 5 | Portable | On another machine, the three README commands bring it up |

Item 4 guards against "a different pile of advice every time", item 5 against "only runs on my machine".

Current progress (2026-12-16):

| # | Item | Status | Evidence |
|---|---|:---:|---|
| 1 | Reads real material | ✅ | Session 121218: `read_docs({})` listed 1 file, only `resume.md` was read, no absolute path at all |
| 2 | Process is replayable | ✅ | One `trace.json` per session; "History" in the UI replays it |
| 3 | Artifacts land on disk | ✅ | `career-profile.md` with now / target / gap sections |
| 4 | Conclusions are stable | 🟡 | The replay layer proves determinism (`eval --twice` compares bytes); three real-model runs (md / PDF / Word) agreed, but the same input was never run twice and compared |
| 5 | Portable | 🟡 | Structurally true (sessions carry their own inbox and data, no hard-coded absolute paths); not yet tested on another machine |

Items 4 and 5 are 🟡 rather than ✅ because they need a real run or another machine to count. `python -m armilgrid check` always prints "pending" for "two runs agreeing"; for "one real run" it looks for a session with artifacts under `runs/` — found, it ticks and names the session; not found, it says pending. It will not turn green just because it ran in CI.

**First real-model run, 2026-12-16**: `deepseek-v4.1-flash` through OpenCode Go, 6 steps and 14 tool calls to converge, `profile.json` passing validation first try, context budget firing 4 times (`17497 → 9784`).

That day exposed three problems, none of them logic bugs — all of them "leaving something the model does not know for it to guess":
it did not know where the profile was (spent six steps guessing paths), did not know the profile shape (saved the wrong shape three times), did not know the names of the six radar axes (invented its own). The fix was always the same — **write down, before it speaks, the things it will inevitably ask about**, in the system prompt or the tool description.

Fifteen tools, 99 unit tests and 7 replay cases all pass; `questions.json` holds 52 questions, `companies.json` has 20 companies with the process column blank, and `applications.json` is a template only. Where the data stops, the tool says what is missing instead of inventing it.

**Data boundary rebuilt the same day**: from "a directory named by an environment variable" to "one workspace per session" (§2.8.2).
Two measurements: with an empty inbox and the same question it **called no tools at all**, asking directly for a resume, a problem count and a job description;
given an 11-line resume it converged in four steps with no absolute path anywhere.
Six bounds tests were added (`tests/test_workspace.py`, covering `../..`, `/etc/passwd`, `C:/Windows` and a directory in the upload name), bringing the total to 44.

**PDF and Word added the same day**: `read_file` now reads PDF text (`pypdf`, optional) and Word (`python-docx`, optional), with Word tables flattened to `a | b | c` — resumes use tables heavily, and reading paragraphs alone reads half. The limit moved from "first 30 pages" to "stop at 80000 characters": page count is a bad proxy, a scanned page holds 0 characters while a text page holds tens of thousands, and a resume is one or two pages.
Three real runs (md resume / one-page PDF / table-formatted docx) all converged in 4–5 steps with three artifacts written. In the docx run (session `20261216-124313`) the model turned the table row "scraper, 600 lines of Python" into the evidence for R1 and "course project, 85" into the evidence for R6 — the tables were not lost, so the report held up. The suite grew to 49 tests.

---

## Part III — Python prerequisites: what was estimated, what was actually used

> Answers one question: **to build this project, how far into `python-100-days` do you have to go?**
> Written 2026-10-18 · revisited 2026-12-16 (the project is at 0.27.0, every feature shipped)
> Conclusion: **`Day22` is enough. The asyncio lesson in `Day31`, added back then, was never needed.**

### 3.1 In one line

`Day22` is enough to start, and 0.27.0 never went past it. Why: this project has the same shape as hello-agents (agent runtime + tool set + memory), so **its Python bar is hello-agents' bar**.

`Day22` = `02-Python语言应用\Day22.对象的序列化和反序列化.md` (JSON / pickle)

That was an inference on paper. Counting the actual code: fourteen Python files, 3181 lines, zero `from typing`, zero `dataclass`, zero `asyncio`; the only third-party import is pywebview (in `desktop.py` alone, and `serve` runs without it). The other seventeen standard-library modules all sit inside the first 22 lessons.

### 3.2 Two premises written back then, neither still true

1. ~~The project is still in the "planning stage"~~: it is at 0.27.0, installable and released.
2. ~~The stack is not settled~~: settled as standard library plus pywebview — no framework, no ORM, no vector store, no pandas. The options §2.6 rejected (pydantic, vector search, LangGraph) were never revisited on the way to 0.27.0.

Both are kept because they explain why the bar was set at "enough to start" rather than "enough to change". In practice: **building was easier than estimated, changing was harder** — the most expensive rounds were not features but pulling the data boundaries (§2.8.2) and the prompts (§2.8) back into line.

### 3.3 The acceptance criteria, mapped to actual code

| # | Ability as written then | Where it landed |
|---|---|---|
| 1 | Functions and classes (a tool set is a class's methods) | The 15 tools are module-level functions in `tools.py`, dispatched by name through `REGISTRY`; `Workspace`, `Trace` and `Config` are the classes |
| 2 | File IO and `try/except` | `Workspace.safe_in()` is the single boundary: `../..`, absolute paths and drive letters all return `None`; every `except` is narrow |
| 3 | **JSON serialisation** | 25 `json.load(s)` and 10 `json.dump(s)` calls; `target.json`, `meta.json`, `trace.json`, `interviews.json` are all JSON |
| 4 | Read `typing` (`List/Dict/Optional/Any`) | Not used once. Signatures say `dict`, `list[str]`, `str | None` — builtin generics were enough |
| 5 | venv + pip + `.env` | `.venv`; `.env` is read and written by hand (`config.py`, sixty lines, `load_env` / `save_env`), **no `python-dotenv`** |
| 6 | (Stage five) a data interface for the dashboard | No dashboard. The right column is hand-written HTML calling `goal_view()`, which returns JSON directly |

**Lower bound** (run hello-agents ch1) was the 2026-10 wording. **Upper bound** — write a minimal agent of your own with tool calling and memory files — is now this project itself, only bigger: workspace isolation, trace replay, 15 tools and 7 regression cases.

### 3.4 Mapping: which 100-days lessons went where

| 100-days | Content | Where it is used here |
|---|---|---|
| Day01–17 | Syntax → functions | The 15 tools in `tools.py`, path resolution in `workspace.py` |
| Day18–20 | Object orientation | `Workspace`, `Trace`, `Config` |
| Day21 | File IO and exceptions | `workspace.py`, `trace.py`, `config.py`; not one bare `except` |
| **Day22** | **JSON serialisation** | All four on-disk formats (`target` / `meta` / `trace` / `interviews`) |
| ~~Day31 (asyncio lesson)~~ | ~~Async~~ | **Not used.** Concurrency comes from `threading`: one thread per request in `server.py`, `contextvars` for the current session |
| ~~Day72–75~~ | ~~pandas~~ | **Not used.** No dashboard |

### 3.5 Skip for now

Django (Day46–60) · web scraping (Day61–65) · Excel/PDF/image/email (Day23–29) · machine learning (Day81–90)

> Databases (Day36–45): **never touched**. Everything lives in files; sessions are indexed by `meta.json`, there is no SQL.

### 3.6 Gaps: not taught by python-100-days, as actually filled

| Gap | Note | How it was solved |
|---|---|---|
| **venv + pip usage** | Needed on day one | Read the commands once (100-days only mentions them in passing) |
| **HTTP serving** | `http.server` is not in 100-days | Hand-rolled `BaseHTTPRequestHandler` plus a route table; no framework |
| **Concurrency** | A request has to be interruptible | `threading.Thread` + `contextvars` |
| **Desktop shell** | It opens as a window, not a tab | `pywebview`, sixty lines in `desktop.py` |
| **Packaging** | The other machine has no Python | PyInstaller, one `.spec` file |
| ~~pydantic~~ | Rejected: zero dependencies, structured output as dicts with manual checks (§2.6) | Hand-written all the way to 0.27.0, no regrets |
| ~~Vector index / embedding search~~ | Rejected: keyword filtering suffices | Still not needed |
| ~~Agent framework (LangGraph)~~ | Rejected: hand-rolled loop | The loop is `loop.py`, a bit over two hundred lines |
| **Front end** | §2.6 suggested ECharts / HTML panel; "Day32-33 Web front end" is not enough | One hand-written `index.html` (about 2400 lines), no build step |

### 3.7 Who this is for

Not a tutorial: it assumes the reader can already write a Python script, read a traceback, and use pathlib and json. How you get there is out of scope.

The app ships with no one's files, job scale or API key. After install it is empty: the role comes from whoever uses it (set_target), the material is whatever they upload.

---

## Appendix — Mapping to the skill layer

```
nine modules of the skill layer   ──→  ArmilGrid Agent's tool layer (tools)
references/methodology.md         ──→  the agent's rule book (scoring / calibration / discipline)
career-profile.md                 ──→  the agent's long-term profile (upgraded to searchable memory)
courses / acceptance criteria     ──→  learning progress tracking (the follow-up layer's data source)
```
