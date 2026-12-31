# ArmilGrid

> A job-planning Agent that calls 16 tools (Windows desktop, data stays local): score skills and a resume against a job posting, compute the gap, draft a project and lessons that close it, and keep a question bank, mock interviews and an application log.

[简体中文](README.md) ｜ English

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Version](https://img.shields.io/badge/version-0.32.1-blue.svg)](CHANGELOG.md)
[![Last Commit](https://img.shields.io/github/last-commit/Duckweed-yhb/ArmilGrid)](https://github.com/Duckweed-yhb/ArmilGrid)

---

## Project overview

ArmilGrid is a job-planning Agent for students preparing for technical internships and graduate hiring. Given a job posting and a resume, the model decides which of 16 tools to call next: it saves the original JD, sets the role scale, scores each requirement, computes the gap, and returns one project that closes the gap and is worth putting on a resume; the project is then split into Markdown lessons. It is not free-form chat advice: every tool call, basis and artifact is constrained, checkable and replayable. The app runs as a Windows desktop app and all data stays on the machine. Model calls use the OpenAI-compatible `/chat/completions` protocol and the endpoint is configurable; with a real model only OpenCode Go's `deepseek-v4.1-flash` has been tested so far.

The main flow has five steps: set the role scale, score skills, compute the gap, generate a project and lessons, practise with the question bank and mock interviews.

The repository holds two layers, usable independently:

| Layer | Content | Location |
|---|---|---|
| Skill | One methodology instruction, nine modules, drop-in for any assistant with a skills directory | `skill/` |
| Agent | Those nine modules implemented as 16 tools, plus a loop that decides the call order and a desktop UI | `armilgrid/` |

Size: 13 functional modules, about 4,000 lines of Python; the UI is a single HTML file (about 2,900 lines) with no build step; 140 unit tests and 8 replay cases. `pywebview` is the only third-party runtime dependency, and the packaged exe needs no Python installation.

<img src="docs/screenshots/01-task.png" alt="Task view: tool timeline on the left, goal panel, files and artifacts on the right" width="900">

Task view. The left column is the tool timeline; the right column holds this session's goal, uploaded files and artifacts. The resume is uploaded by the user, and the app can only read inside the workspace.

## Features

### Role scale and capability scoring

- **Posting kept verbatim**: a job description pasted at task creation is written to `inbox/JD.md` first, and every scale item carries a `why` field pointing at the original text.
- **Direction preset**: with no posting yet, pick a technical direction and the app drafts a reference scale from offline JD statistics; the source line marks it "reference", distinct from a scale taken from the original text.
- **Scale constraints**: 2 to 6 abilities, 1 to 5 points each, ids shaped like `R1`, and `stage` limited to project, written test, interview, or empty; the UI groups by that field.
- **Hard gates separated**: degree, days per week and internship length take no slot on the scale and go into the hard-conditions section of the gap report.
- **Gap computation**: `gap` compares profile scores against the scale item by item and refuses to run on an empty scale.
- **Bands must quote a line**: any score at band 1 or above needs one line of the material, quoted in 「」, as its basis; with nothing to quote, the material does not reach that step and the item is stored as band 0.
- **Capability radar**: six fixed axes (languages and frameworks, data and storage, engineering practice, architecture and design, domain knowledge, soft skills), not scored separately but aggregated from the bands of the scale items, written to `radar.md`; an axis with no requirement mapped into it reads "not covered" instead of 0.

### Direction market

- Skill mention rates, experience signals and a senior-hiring comparison for 12 technical directions, derived from an offline snapshot of ByteDance's careers site (1,714 campus and 10,705 experienced postings).
- Each direction carries a preset scale: at most 6 items, `need` banded from the mention rate, `why` stating "how many out of how many mentioned it", so it can be checked.
- Representative postings are kept as official links for verifying the original text; the snapshot date is returned with the data, and directions with fewer than 30 campus postings are flagged as low-sample.
- Coverage means mention rate in a JD. It is never converted into headcount, offer probability or salary.

### Resume review

- **Format support**: Markdown and TXT read directly; PDF needs `pypdf`, DOCX needs `python-docx`, and Word tables are flattened to `a | b | c` so they are read too.
- **Four scored items**: project evidence, role fit, structure and wording, 25 points each; the tool adds the total and ignores a total reported by the model.
- **Quote validation**: every comment must quote the resume verbatim; a quote that cannot be matched in the source is rejected and nothing is written.
- **Artifact**: `out/resume-review.md`, each item holding the quote, the problem and a rewritten line.

### Projects and courses

- A project plan (`projects.md`) and a lesson-by-lesson course (`course.md`) generated from the gap, both Markdown and editable after they land.
- Two further artifact types: a resume draft (`resume.md`) and a portfolio (`portfolio.md`).

### Question bank and mock interviews

- 52 general questions with reference answers, grouped into Python, Agent, LLM, algorithms and CS basics.
- Mock interviews ask one question at a time and record each answer verbatim; a session cannot close with questions unanswered.
- Closing writes two places: the round report to `out/interview-<time>.md`, and one summary row to `interviews.json` next to the install, so rounds and averages are countable across sessions.

### Applications and company data

- 20 companies grouped by city and role area, public product lines only; every `process` field is blank and queries return "not recorded".
- The application log is shared across sessions, stored in `applications.json` next to the install; the same company and role updates the existing row.
- `funnel` reports counts and ratios per stage.

### Sessions and workspace

- Two session types: conversation (question and answer) and task (name, goal, scale and artifact list).
- One workspace per session: read-only `inbox`, `work` drafts, `out` artifacts and a `data` copy of the scale; out-of-bounds paths are always refused.
- Each run writes a `trace.json` holding both `steps` (the process) and `messages` (the context), which supports replay and continuation.

## Architecture

![Architecture](docs/architecture.svg)

### Run path

1. The desktop window (pywebview) loads the single-page UI, which talks to a local `http.server` over HTTP: 15 routes, 500 ms polling, no SSE or WebSocket.
2. The server creates a session workspace for a request and starts one run.
3. Each step in `loop.py` does five things in order: read config, assemble context (folding oldest first when over budget), call the model, execute the tools it asks for, write results back into the context. The default ceiling is 12 steps, configurable from 1 to 60.
4. Tool reads and writes stay inside this session's directory; the only external call is one OpenAI-compatible endpoint.
5. Process and context are written to `runs/<timestamp>/trace.json`.

The model decides which tool comes next. The loop guarantees three things only: a step ceiling, a record of every step, and errors fed back rather than dropped.

### Layout

```
armilgrid/
  __main__.py   CLI entry: one run / --resume / serve / eval / check
  loop.py       main loop: ask the model, run tools, feed results back, ask again
  budget.py     context budget: truncate one, fold oldest first, keep both ends
  tools.py      16 tools: functions, schemas and the registry
  workspace.py  session workspace: inbox / work / out / data and the bounds check
  server.py     local server: sessions, uploads, runs, settings, stop, history
  llm.py        one HTTP call, no retry, no swallowed errors
  trace.py      one run, one JSON: process plus context
  check.py      self-check: offline items and real-model items judged separately
  evals.py      replay cases: tool sequence, artifacts, determinism
  config.py     environment variables and .env read/write
  paths.py      path resolution: a writable directory once packaged, repo root in development
  desktop.py    desktop window: pick a free port, start the server, point the window at it
  web/
    index.html  the UI, plain JS, no build step
start.bat       double-click: start the server and open the browser
ArmilGrid.spec  PyInstaller config; output goes to dist/ArmilGrid/
DESIGN.md       visual design system (tokens, components, Do/Don't, Agent Prompt Guide)
evals/cases/    8 fixed tasks, each with a recorded reply and assertions
data/                default scale and databases; copied into every new session except the three noted below
  target.json        role scale (six axes, 0-5 each)
  questions.json     question bank: 52, each with a reference answer
  companies.json     company database: 20, stages and interview reports left blank
  roles.json         direction presets: skill statistics and reference scales for 12 directions, read-only, not copied per session
  levels.json        score bands: criteria, counting evidence and counter-examples for 0-5, read-only, not copied per session
  applications.json  template for the log; the live log sits next to the install
  interviews.json    mock interview rounds; also next to the install, created after round one
runs/                sessions, one directory each:
  <timestamp>/meta.json     session type, name and goal
  <timestamp>/inbox/        files uploaded by the user
  <timestamp>/work/         draft area: intermediate notes, samples, multi-file plans
  <timestamp>/out/          artifacts from this session
  <timestamp>/data/         this session's copy of the scale
  <timestamp>/trace.json    process plus context
skill/               methodology: nine modules with supporting material
  SKILL.md
  references/        scoring rules and data discipline
  templates/         starting skeletons for projects and courses
  examples/          full conversation walkthroughs
docs/agent/          design doc (tech stack in 2.6), acceptance criteria (2.9) and roadmap
tests/               140 tests: end-to-end flow, bounds and server event collection
```

Acceptance criteria live in `docs/agent/DESIGN.md` 2.9, five items.
The visual design system (for coding agents to keep the UI consistent) is in `DESIGN.md` at the repository root; the Agent architecture and scoring design are in `docs/agent/DESIGN.md` — they are two different documents.

## Tech stack

| Component | Choice | Notes |
|---|---|---|
| Language | Python 3.13 | Standard library first |
| HTTP server | `http.server` | 15 routes, no web framework |
| Model calls | `urllib.request` | OpenAI-compatible `/chat/completions`, no retry, no swallowed errors |
| Desktop window | pywebview | The only third-party runtime dependency |
| UI | Plain HTML / CSS / JS | One file, no build step, Markdown renderer built in |
| Config | Hand-written `.env` read/write | No python-dotenv |
| Concurrency | threading + contextvars | One workspace context bound per run |
| Packaging | PyInstaller | Output in `dist/ArmilGrid/` |
| Tests | unittest + ruff | 140 tests, 8 replay cases |
| Optional parsing | pypdf / python-docx | Missing parsers report an explicit error instead of guessing |

### Selection notes

- **No agent framework**: the loop here does three things (ask the model, run tools, feed results back) and fits in under a hundred lines; a framework's abstraction layer would hide the actual behaviour of step limits, budget and error handling.
- **No SSE or WebSocket**: single machine, single user; 500 ms polling is cheaper to implement and debug, and refresh recovery needs no extra protocol.
- **No RAG or vector search**: 52 questions, 20 companies and 12 direction presets; taking one of them into the context still leaves room, and at this size a retrieval layer only adds a surface for errors.
- **No Electron or React**: the page must open offline with no build step, a single HTML file already covers it, and package size and startup time stay predictable.
- **No python-dotenv**: fewer than ten config keys, under forty lines to read and write them.

Every trade-off is recorded in `docs/agent/DESIGN.md` 2.6, row by row, with the rejected option and the reason.

### Why not a general chat window

Pasting the same material into a general chat window also produces advice. The difference is not the model but three constraints:

| Aspect | General chat window | ArmilGrid |
|---|---|---|
| Where requirements come from | Paraphrased by the model, no source to check against | The posting is kept in `inbox/JD.md` and each scale item carries a `why` pointing at it; with no posting, a scale drafted from offline JD statistics is marked "reference" and its source shown in the panel, instead of invented requirements |
| Whether conclusions can be checked | Quotes and scores cannot be verified | Resume quotes are matched verbatim against the source and rejected if absent; the tool adds the total; an empty scale scores nothing; an unfinished round cannot close |
| Where output goes | Stays in the conversation, copied out and filed by hand | Six artifact types are validated and written under fixed filenames, isolated per session workspace, editable, archivable and replayable |

All three are checks in code, not conventions in a prompt. The cost is a narrower surface: anything absent from the databases comes back as "not recorded".

## Quick start

### Requirements

| Scenario | Requirement |
|---|---|
| Release build | Windows x64, no Python installation needed |
| From source | Python 3.13 (the version used for development and packaging), `pip install pywebview` |
| Browser mode | Same, double-click `start.bat`, standard library only |
| Optional | `pypdf` (PDF resumes), `python-docx` (Word resumes) |
| Model | Base URL, API key and model name of an OpenAI-compatible endpoint (configurable by protocol; only OpenCode Go / `deepseek-v4.1-flash` tested with a real model) |

### Download and run

Download `ArmilGrid-0.32.1-win64.zip` from [Releases](https://github.com/Duckweed-yhb/ArmilGrid/releases/latest), unzip anywhere and double-click `ArmilGrid.exe`.

The first launch creates `.env` and `runs\` next to the exe. Installed somewhere unwritable such as `Program Files`, it falls back to `%APPDATA%\ArmilGrid` automatically.

### Model configuration

Open **Settings** in the top right, fill in the base URL, API key and model name, and save; changes take effect immediately without a restart. The shipped default points at the official DeepSeek endpoint and other OpenAI-compatible endpoints can be filled in from the table below; only OpenCode Go + `deepseek-v4.1-flash` has been tested with a real model, the others are configured by protocol and not verified one by one.

| Provider | Base URL | Gateway header | Model name |
|---|---|---|---|
| DeepSeek official (default) | `https://api.deepseek.com/v1` | leave empty | `deepseek-chat` |
| OpenCode Go | `https://opencode.ai/inference/go/v1` | `x-opencode-session` | the model id from the subscription, e.g. `deepseek-v4.1-flash` |
| Local Ollama | `http://127.0.0.1:11434/v1` | leave empty | a local tag such as `qwen2.5:14b` |

Two runtime parameters:

- **Step ceiling** (`MAX_STEPS`): 1 to 60, default 12.
- **Context budget** (`MAX_TOKENS`): 4000 to 2000000, default 65536. Set it to the model's window: 64000 for a 64k window, 128000 for 128k. Below the window, early steps get folded away and it looks like "it forgot what I said"; above the window there is no error, the provider truncates.

### Running from source

```powershell
python -m venv .venv
.\.venv\Scripts\pip install pywebview
copy .env.example .env
# edit .env and fill in LLM_API_KEY
```

Then double-click `start.bat` and the browser opens `http://127.0.0.1:8770`, or run one turn from the command line:

```powershell
.\.venv\Scripts\python.exe -m armilgrid "what is in my career profile"
```

The core has no third-party dependencies: `urllib` for HTTP, `os.environ` for config, `http.server` for the service. PDF and Word parsing are the two optional installs; without them that format returns "this machine has no pypdf / python-docx, cannot read it" rather than guessing. Scanned PDFs without a text layer and image-only DOCX files need OCR and are out of scope.

### Packaging

```powershell
.\.venv\Scripts\pip install pywebview pyinstaller
.\.venv\Scripts\pyinstaller ArmilGrid.spec
```

Output lands in `dist\ArmilGrid\`; the whole folder runs on a machine without Python installed.

## Usage

On first launch there is no session: the reading area states how to start and offers two entries, New task and Ask directly. The sidebar is empty until files are uploaded and artifacts are written.

### Two kinds of session

**+ New** in the top left offers two session types:

| | Conversation | Task |
|---|---|---|
| Input | One input box | Name, one-line goal, direction, job posting |
| Behaviour | Answer the question, done | Every step lands a piece in the artifacts |
| Right column | Files and artifacts | Goal panel, files, artifacts, drafts |

<img src="docs/screenshots/04-new.png" alt="New task: name, goal and technical direction, with common requirements and the snapshot date once a direction is picked" width="900">

A task requires a name, capped at 20 characters; the one-line goal is optional. The name identifies it in the session list, the goal is how completion is judged, and both stay editable. A name occupies one line in the list and the sidebar heading, so shorter is better; an unnamed session is named from the first question by taking its first clause up to 12 characters, falling back to a hard cut with an ellipsis.

The third field is the technical direction and the fourth the job posting; pick one of the two. A pasted posting is written to `inbox/JD.md` first, then the scale is built against the original text, and a line under the goal shows company, city and job type so the source is visible. Once a posting is pasted the direction selector is disabled: the original text beats statistics, and the two sources must not both write into one scale.

With no posting yet, choosing a direction drafts a scale from that direction's offline statistics; the source line reads "reference" and states the snapshot date and sample size. It is a reference, not the original text, and is adjusted against the user's material afterwards. Given only a job title, with neither a direction nor a posting, the app asks for the posting instead of inventing requirements.

<img src="docs/screenshots/07-preset.png" alt="A task created from a direction preset: the goal panel marks it as reference and states the snapshot date and sample size" width="900">

<img src="docs/screenshots/05-jd.png" alt="New task: the direction selector is disabled once a posting is pasted and the scale follows the original text" width="900">

<img src="docs/screenshots/02-chat.png" alt="Conversation view: the right column holds files and artifacts only" width="900">

A conversation carries no scale: ask "which part of Python should I fix first" and it answers directly. The same question inside a task scores against the role first, then picks. Tasks continue across turns with the full previous context. Measured: the first turn read a resume and found a gap of 15; asked only "so what do I fix first", the second turn did not re-read the resume and went straight to projects for that 15.

### Interface

The left column is the run itself: every tool, its arguments and its return value in time order. The right column is what the session produced, headed by the session name and file/artifact counts; a task adds a collapsible goal panel that groups the remaining gap by project and written test. The reading column is centred at a 760px measure, and the composer aligns with it.

- **Files**: uploaded resumes, notes and postings, dragged into the chat or added with the paperclip left of the input box; the × at the end of a row removes one.
- **Artifacts**: what the app wrote, such as `career-profile.md`, `profile.json` and `radar.md`, one tab each.
- **Sidebar**: "hide sidebar" in the toolbar, or `Ctrl+\`, collapses the right column so the reading area fills the window and the measure widens to 880px; the state is remembered in the browser and `?panel=off` previews it.
- **Materials**: a wallpaper supplies the colour, the toolbar and sidebar are translucent glass, and the reading column sits on a raised thick-material card; sheets, the session drawer and popovers blur what is behind them. Environments without `backdrop-filter` fall back to opaque surfaces.
- **Themes**: six (paper, ink, dusk, moss, clay, graphite), remembered in the browser; `?theme=ink` previews one without overwriting the choice.
- **Fonts**: four (sans, Song, Kai, FangSong), switched at the bottom of the theme panel, Song by default; `?font=kai` previews one. Body text is 16px at 1.75 line height, and emphasis under a serif face switches to sans so the browser does not synthesise a smudged bold. Monospace is reserved for tool arguments, JSON and code blocks.

<img src="docs/screenshots/06-wide.png" alt="Sidebar collapsed: the reading area fills the window with a wider centred column" width="900">

The model writes Markdown and the built-in renderer lays out headings, lists, tables and code blocks with no external library, so the page opens offline. Long text inside tool arguments gets its own card, folded past a screenful.

### History and replay

**Sessions** in the top right lists every run under `runs/`; picking one replays each step's tool, arguments and return value. One run is one JSON: `steps` records the process and `messages` the full context, both kept, so a run can be reviewed and continued.

<img src="docs/screenshots/03-sessions.png" alt="Session list: conversations and tasks, with title, goal and step count" width="900">

Append `?session=xxx` to the URL to return to a session; the id lives in the browser and survives a refresh. **Settings** edits the endpoint, key, model, session header, step limit and budget, writes `.env` and takes effect at once; the key is shown as its first six and last four characters. While a turn runs, **send** becomes **stop**: the turn ends before the next step starts, and the steps and context already taken are kept.

### Command line

```powershell
.\.venv\Scripts\python.exe -m armilgrid app          # open the desktop window
.\.venv\Scripts\python.exe -m armilgrid serve        # start the server, use a browser
.\.venv\Scripts\python.exe -m armilgrid "what am I missing"  # one run, text only
.\.venv\Scripts\python.exe -m armilgrid --resume runs\20261216-121218\trace.json "keep going on my gaps"
```

One run prints:

```
[step 1] read_docs({})
[step 2] read_file({'path': 'resume.docx'})
[step 3] save({'target': 'profile', 'content': '{"skills": [...]}'})
[step 4] gap({})
[step 5] save({'target': 'report', 'content': '# Now / Target / Gap...'})
[trace] runs\20261216-124313\trace.json
```

The tools and arguments in those `[step N]` lines are chosen by the model. It may read the resume first or the posting first, and it retries with another file when it picks wrong; this is not a hard-coded pipeline.

## Tool reference

| Tool | Arguments | Purpose |
|---|---|---|
| `set_target` | `role, requirements?, source?, posting?, preset?` | Sets the role scale: 2 to 6 abilities, 1 to 5 each; with a posting it stores the summary too, so the scale's source is visible; with `preset` it drafts from a direction preset, mutually exclusive with `posting` |
| `jobs` | `direction?` | Direction market: without arguments lists 12 directions and posting counts; with one, returns mention rates, the preset scale and representative posting links |
| `read_docs` | `path?` | Lists files in the upload area; with `path`, just that file |
| `read_file` | `path, offset?, limit?` | Reads a file in pages; PDF and Word come out as text; drafts read back too |
| `ls` | `path?` | Shows uploads, drafts and artifacts at once |
| `write_file` | `path, content` | Writes into the draft area, creating parent directories; revising means overwriting |
| `rm` | `path` | Deletes a draft or an empty draft directory; uploads and artifacts are off limits |
| `gap` | none | Compares profile scores against the scale, item by item |
| `radar` | none | Six-axis capability bars: reads the band-derived axes in `profile.json` and writes `radar.md`; unassessed axes read "not covered" |
| `quiz` | `action?, topic?, count?, qid?` | Draws questions and reveals answers |
| `resume` | `action, path?, role?, review?` | Resume review: four items at 25 each, comments anchored to quotes, written to `resume-review.md` |
| `mock` | `action, topic?, count?, qid?, answer?, report?, score?` | Mock interview: draw, record answers, close with a report in `interview-<time>.md` |
| `company` | `name?` | Looks up hiring areas in the company database |
| `apply` | `company, role, status?, date?, note?` | Records an application; the same company and role updates the row |
| `funnel` | none | Counts and ratios per application stage |
| `save` | `target, content, out_dir?` | Writes the six artifact types |

### Write and validation rules

Each of the six `save` targets maps to a fixed filename and a minimum check. Paths are hard-coded in `tools.py` rather than exposed as arguments:

| target | File | Check |
|---|---|---|
| `profile` | `profile.json` | Valid JSON, scores are integers 0-5, ids present in the scale, at least 12 characters of basis per item, a 「」 quote at band 1 or above; `radar` is not supplied, it is computed on write |
| `report` | `career-profile.md` | At least 80 characters and two heading levels |
| `projects` | `projects.md` | At least 150 characters and two heading levels |
| `course` | `course.md` | At least 150 characters and two heading levels |
| `resume` | `resume.md` | At least 150 characters and two heading levels |
| `portfolio` | `portfolio.md` | At least 80 characters and two heading levels |

Three general constraints:

1. **Few parameters**: `gap` and `save` expose no path argument, which removes room for the model to get it wrong; add another tool before adding five parameters to one.
2. **Validate before writing**: a resume quote absent from the source is rejected, the tool adds the total, a round cannot close with questions unanswered, an empty scale scores nothing.
3. **Missing data is declared missing**: company process fields are blank, an empty question bank is called empty, and no template fills in.

The three workspace areas have fixed roles: `inbox/` is read-only and the only source of fact; `work/` is the draft area, free to create and revise; only `save` writes `out/`, which is the artifacts column. Intermediate drafts stay in `work` so the artifact list never mixes in half-finished work.

### Adding a tool

Add a function in `armilgrid/tools.py`, add a schema, register it in `REGISTRY`. The loop itself does not change.

## Bundled data

Five JSON files under `data/`, populated on install:

| File | Content | Current state |
|---|---|---|
| `questions.json` | Interview and written-test questions with reference answers | 52: Python 12, Agent 14, LLM 10, algorithms 8, CS basics 8 |
| `companies.json` | Companies building LLM / agent products, by city and role area | 20, public product lines only, no interview reports or stages |
| `roles.json` | Skill statistics and reference scales for 12 technical directions | 77 KB of derived data; source and method stored in the file |
| `levels.json` | Criteria, counting evidence and counter-examples for the six bands 0-5 | 6 bands and 6 rules, defined by this project, not an official standard |
| `applications.json` | Template for the application log | Empty; the live log is not here |

All questions are general. Every `process` field in the company database is blank: hiring stages change with the year and the team, no stable public version exists, and a query returns:

```
Stages: not recorded (check the company's own careers page before applying)
```

### Score bands: how 0-5 is assigned

`need` in the scale is how much the role demands; `level` in the profile is where the user stands. Both use 0-5 but mean different things. The six bands for `level` live in `data/levels.json` and describe how far the material can prove — not how clever the person is, and not a job grade at any company:

| Score | Band | Criterion |
|---|---|---|
| 0 | No evidence | Nothing related in the material |
| 1 | Followed along | Completed something by following a tutorial, course or someone else's code, and can state the steps |
| 2 | Built it alone | Built something runnable from a blank page and debugged it himself |
| 3 | Explains trade-offs | Can say why this choice, what was dropped, with a comparison or a number |
| 4 | Handled real constraints | Worked under real constraints and solved problems outside the tutorial |
| 5 | Set the standard | Defined a practice others adopted, or has verifiable external recognition |

Each band carries two more columns: the evidence that counts, and the counter-examples that do not. The counter-examples are what make the ladder usable — a list of technology names stops at 2, a solo toy project does not rise to 4 for having more lines, and a self-declared "expert" with nothing checkable does not get 5.

Seven rules for placing a band live in `data/levels.json`; the score-band dialog, the system prompt and the write check all read that one file. Three are the easiest to trip: only two kinds of basis (a line from this session's material, or something the user said explicitly, marked as his own statement); unsure between two bands, take the lower one and state which condition is missing; integers only, no 3.5, and 0 is not the same as unassessed.

The band table enters the system prompt once a scale exists, carrying only the criterion column, not the evidence and counter-example columns, to avoid several thousand extra characters per turn. The enforcement point is the write check: `save profile` refuses any item whose `evidence` is under 12 characters; so does an item at band 1 or above whose basis quotes no line of the material (a quote in 「」, at least four characters inside). The refusal names the current band and says the way out is band 0, rather than keeping the score and rewording the basis.

Beyond those two checks, this version closes a third hole: **the radar is not scored separately**. The six axes are aggregated from the bands of the scale items — each requirement is mapped to one axis with the keyword table in `data/levels.json`, the bands inside an axis are averaged, doubled and clamped to 0-10; an axis with no requirement mapped into it reads "not covered" rather than 0. A `radar` object supplied by the model is dropped silently and never used, because the radar and the bands are the same judgement written twice, and two copies will drift.

Why not widen the scale to 100 points: that only renames the units. One band apart is 2 points on a 10-point scale and 20 points on a 100-point scale — the same ratio; the model, told the radar is 0-10, only ever used 1, 2 and 3, so 100 would just add false precision. The instability came from an unwritten rule — a basis reading "nothing in the material shows teamwork" alongside a score of band 1. So this version tightens the rules and the ruler: band 1 and above must quote a line, the radar is derived from bands, and `check`'s "two runs agree" compares band by band with a tolerance of one band (allowing the model to sit between neighbouring bands; two bands apart fails).

<img src="docs/screenshots/08-levels.png" alt="Score-band dialog: criteria, counting evidence and counter-examples for six bands, followed by the rules" width="900">

The "score bands" button in the UI opens the full table. Hovering any row in the goal panel shows which band the score is, its criterion, and the line of material behind it; tabbing to the row with the keyboard opens the same card.

<img src="docs/screenshots/09-evidence.png" alt="Goal panel hover card: band name, criterion and the quoted basis" width="900">

`gap` prints the band name too: `我 2 独立做完 / 要 4` is easier to sanity-check than `我 2 / 要 4`.

### Source and method of the direction data

`roles.json` is not model-generated. It is derived from a snapshot of ByteDance's careers site:

| Item | Value |
|---|---|
| Campus source | `jobs.bytedance.com/campus/position`, snapshot 2026-08-04, 1,714 records (1,717 at source, 3 failed to parse) |
| Experienced source | `jobs.bytedance.com/experienced/position`, two snapshots 2026-07-11 / 07-13, 10,705 after deduplication |
| Direction split | A deterministic 20-way classification; this project takes the 12 technical directions |
| Coverage | A skill is matched only in the requirements field, counted once per posting; the denominator is the number of postings in that direction and hiring type |
| Generated | Index 2026-09-11, derivation script `tools/build_roles.py` |

The derivation rules are fixed in the script and stored with the output (the `rules` field), so they can be recomputed:

- **Languages merged**: Go, Java, Python, C/C++ and others collapse into one item, "programming languages (A / B / C)", with coverage taken from the highest member. Postings usually say "at least one", not all three added up.
- **need bands**: mention rate ≥75% gives 5, ≥50% gives 4, ≥30% gives 3, ≥15% gives 2, otherwise 1.
- **stage mapping**: data structures and algorithms go to the written test, general abilities to the interview, everything else to projects.
- **Item cap**: at most 6 (5 hard skills plus 1 general ability), matching the 2-to-6 scale constraint.
- **Sample floor**: fewer than 30 campus postings sets `low_sample`, and the output says the conclusion is indicative only.

Only the derived result is committed, not the raw corpus: the original JD text is about 21 MB and the source package carries no licence. Each direction keeps at most 4 representative postings as titles and official links; verifying the original text goes through those links.

Three boundaries come with every number the tool returns: this is a ByteDance sample and is not extrapolated to the whole industry; coverage is a mention rate, not headcount, offer probability or salary; the experienced board shows what the role wants after 3-5 years, not the bar for a new graduate.

The application log does not live in a session. A scale is "what this role wants", one per session, so applying to two directions does not interfere; the log is "what I have already applied to", the same fact across sessions, so it sits in `applications.json` next to the install (the repository root when running from source). When it is empty, `funnel` suggests recording with `apply`:

```
Recorded: ByteDance | Agent application development intern | applied (2026-12-16)
1 in total: applied 1
```

## Tests and evals

140 unit tests cover the end-to-end flow, workspace bounds and server event collection:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\ruff check armilgrid tools tests
```

### Replay evals

Changing a prompt or a tool signature cannot be judged without a run, and a real model costs money, takes time, and blurs whether a failure came from the code or from the model.

The 8 cases under `evals/cases/` record the model's replies; everything else (loop, argument parsing, tools, budget, writes) runs in seconds at no cost:

```powershell
.\.venv\Scripts\python.exe -m armilgrid eval
```

```
[pass] 01-read-gap.json  read profile -> score -> gaps
       tools: read_docs -> save -> gap
...
[pass] 08-evidence.json  thin basis refused, written only once filled in
       tools: save -> save
8 / 8 passed
```

`--twice` runs each case twice and compares artifacts byte for byte. This tests the engineering path, not model quality: the fake model only plays back recorded replies.

### Self-check

```powershell
.\.venv\Scripts\python.exe -m armilgrid check
```

Two categories, judged separately:

| Category | Content | Current state |
|---|---|---|
| Verifiable offline | Tools present, data parses, replay passes, output directory writable | All pass |
| Needs a real model | One real run, two runs agreeing | All pass. One real run: session `20261216-124313`; two runs on the same input after the v0.32 tightening: sessions `20261218-153453` / `20261218-153523`, identical bands on all six items (R1=2, R2=0, R3=0, R4=1, R5=0, R6=0), identical six-axis radar and gap total 19 in both; `check` prints "每项档位全同" (every band identical) |

Items that have not been run are marked pending and are not counted as passed.

## Measured runs

2026-12-16, `deepseek-v4.1-flash` through OpenCode Go, session `20261216-121218`, an 11-line resume in the inbox:

```text
[1] read_docs({})            1 file
[2] read_file("resume.md")   11 lines
[3] save(profile)            six bands, first try (the radar follows)
[4] gap({})                  gap of 15
[5] save(report)             the gap report
```

Five steps to converge, no absolute path anywhere. Asked the same question with an empty inbox, it called no tools and asked for materials.

With a table-formatted Word resume (`resume.docx`, 36 KB), session `20261216-124313`:

```text
[1] read_docs({})            1 file (Word)
[2] read_file("resume.docx") paragraphs plus tables flattened to a | b | c
[3] save(profile)
[4] gap({})
[5] save(report)
[6] radar({})
```

The table row "scraper, 600 lines of Python" became the evidence for R1 and "course project, 85" the evidence for R6; no table content was lost.

Two earlier versions each failed once: one spent six steps guessing drive letters, one saved a wrong shape three times within twelve steps. Both were fixed the same way, by moving what the model must know into the system prompt or the tool description.

On 2026-12-18, after the v0.32 tightening, the same `resume.md` and question were run twice as real-model sessions `20261218-153453` / `20261218-153523`: identical bands on all six items (R1=2, R2=0, R3=0, R4=1, R5=0, R6=0), identical six-axis radar, and gap total 19 in both. Every band-1+ item quotes the resume line in 「」, and `python -m armilgrid check` passes both real-model items. The 12-17 pre-tightening pair had differed by one band on Team collaboration; the quote gate removed that difference.

## Known limits

| Not done | Reason |
|---|---|
| OCR | Scanned and image-only resumes cannot be read. Adding a recognition service would turn an offline desktop app into one that needs the network |
| Cloud accounts and sync | Data stays on this machine; copying `runs/` is the backup. A server means login, storage and permissions, which conflicts with "install and use" |
| RAG and vector search | 52 questions and 20 companies fit in the context with room to spare; at this size retrieval only adds a surface for errors |
| "Real questions from company X" | All 52 are general; a bank claiming real questions is out of date the next year |
| Live posting scraping | Direction data is an offline snapshot and is never refreshed online. Snapshots go stale, so the date comes with the output; for current requirements, paste the posting |
| Splitting embedded hardware from software | The corpus has one "hardware, chip and embedded" direction: of 17 campus postings, 8 are chip design/verification and 4 embedded, too few to split, so the output is flagged low-sample |
| Non-engineering directions | The 8 product, operations and similar directions are left out: the six radar axes and the question bank are built for technical roles and would distort them |
| Judging whether a conclusion is right | Tools catch structural problems (invented quotes, out-of-range scores, thin bases, unfinished rounds) but not a judgement that is simply off; a report still needs a human read |
| Calibrating bands against outcomes | The six bands are criteria defined by this project, never compared with real interview results. They fix the scoring standard for the same material; a score is not a pass probability |

Only Windows x64 is packaged. The source runs as a browser version on macOS and Linux, but that is unverified and not claimed as supported.

## FAQ

**Calls return 400 after saving settings.** On OpenCode Go both the gateway header and the model name are required: set the header to `x-opencode-session` and use the model id from the subscription. Leave the header empty for other endpoints.

**It forgot what I said earlier.** The context budget is below the model's window, so early steps were folded. The originals remain in `trace.json` but the model cannot see them. Raise `MAX_TOKENS` to the model's window.

**A PDF or Word resume cannot be read.** Check that `pypdf` or `python-docx` is installed. If the file is a scan or a full-page image there is no text layer, which needs OCR and is not supported.

**Installed under `Program Files`, it cannot write.** When the directory is unwritable the app switches to `%APPDATA%\ArmilGrid`; `.env` and `runs\` live there.

**Stop does not take effect immediately.** A request already in flight cannot be interrupted. The turn ends before the next step starts, so expect up to one model call of delay; steps and context are kept and the conversation continues.

**Does the application log survive a new session.** Yes. The application log and mock interview rounds live next to the install and are shared across sessions; the role scale is per session.

**A company's interview stages are missing.** Every `process` field is blank and returns "not recorded"; check the company's own careers page before applying.

**An item scored 0 — does that mean I cannot do it at all?** No. 0 means this session's material holds no evidence for that item, which is also different from "not assessed yet". Write what you have done into a resume or notes, upload it, and the score follows.

**How a preset scale differs from a posting scale.** A preset is a reference derived from ByteDance's offline JD statistics; the source line reads "reference" with the snapshot date and sample size. A posting scale is listed item by item from the text you pasted, and its source line reads "JD". With the original text present the preset is not applied, and the two never write into one scale together.

## Using the skill alone

1. Clone the repository or download and extract it:

   ```bash
   git clone https://github.com/Duckweed-yhb/ArmilGrid.git
   ```

2. Drop the whole `skill/` directory into the assistant's skills folder, or paste the contents of `skill/SKILL.md` into the conversation.

3. Say: "follow the ArmilGrid process and tell me what to do next".

`skill/SKILL.md` is the Chinese version and `skill/SKILL.en.md` the English one, with nine modules and commands matching one for one.

## Development conventions

- **Bilingual docs**: Chinese is primary, every document has an `.en.md` twin, and the second- and third-level heading structure must match, checked by `tools/check_docs.py`.
- **Commit messages**: `<type>(<scope>): <summary>`, English imperative, capitalised, at most 72 characters, no trailing period, checked by `tools/check_commits.py`.
- **Verify before committing**: unittest, ruff and `check_docs.py` must all pass.
- **Acceptance and roadmap**: acceptance criteria in `docs/agent/DESIGN.md` 2.9, the settled tech stack in 2.6, the visual design system in `DESIGN.md`, release notes in `CHANGELOG.md`.

## License

MIT
