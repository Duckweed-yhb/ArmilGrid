# ArmilGrid

> A local Windows desktop app for job hunting with an LLM: score skills and a resume against a job posting, produce a gap report, a project and lessons that close the gap, plus a question bank, mock interviews and an application log.

[简体中文](README.md) ｜ English

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Version](https://img.shields.io/badge/version-0.29.2-blue.svg)](CHANGELOG.md)
[![Last Commit](https://img.shields.io/github/last-commit/Duckweed-yhb/ArmilGrid)](https://github.com/Duckweed-yhb/ArmilGrid)

---

## Project overview

ArmilGrid is built for students preparing for technical internships and graduate hiring. Given a job posting and a resume, it scores each requirement, names the gap, and returns one project that closes the gap and is worth putting on a resume; the project is then split into Markdown lessons. All data stays on the machine, and the model endpoint is replaceable.

The main flow has five steps: set the role scale, score skills, compute the gap, generate a project and lessons, practise with the question bank and mock interviews.

The repository holds two layers, usable independently:

| Layer | Content | Location |
|---|---|---|
| Skill | One methodology instruction, nine modules, drop-in for any assistant with a skills directory | `skill/` |
| Agent | Those nine modules implemented as 15 tools, plus a loop that decides the call order and a desktop UI | `armilgrid/` |

Size: 13 functional modules, about 3,200 lines of Python; the UI is a single HTML file (about 2,300 lines) with no build step; 99 unit tests and 7 replay cases. `pywebview` is the only third-party runtime dependency, and the packaged exe needs no Python installation.

<img src="docs/screenshots/01-task.png" alt="Task view: tool timeline on the left, goal panel, files and artifacts on the right" width="900">

Task view. The left column is the tool timeline; the right column holds this session's goal, uploaded files and artifacts. The resume is uploaded by the user, and the app can only read inside the workspace.

## Features

### Role scale and capability scoring

- **Posting kept verbatim**: a job description pasted at task creation is written to `inbox/JD.md` first, and every scale item carries a `why` field pointing at the original text.
- **Scale constraints**: 2 to 6 abilities, 1 to 5 points each, ids shaped like `R1`, and `stage` limited to project, written test, interview, or empty; the UI groups by that field.
- **Hard gates separated**: degree, days per week and internship length take no slot on the scale and go into the hard-conditions section of the gap report.
- **Gap computation**: `gap` compares profile scores against the scale item by item and refuses to run on an empty scale.
- **Capability radar**: six fixed axes (languages and frameworks, data and storage, engineering practice, architecture and design, domain knowledge, soft skills), written to `radar.md`.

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

1. The desktop window (pywebview) loads the single-page UI, which talks to a local `http.server` over HTTP: 13 routes, 500 ms polling, no SSE or WebSocket.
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
  tools.py      15 tools: functions, schemas and the registry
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
evals/cases/    7 fixed tasks, each with a recorded reply and assertions
data/                default scale and databases, copied into every new session
  target.json        role scale (six axes, 0-5 each)
  questions.json     question bank: 52, each with a reference answer
  companies.json     company database: 20, stages and interview reports left blank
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
tests/               99 tests: end-to-end flow, bounds and server event collection
```

Acceptance criteria live in `docs/agent/DESIGN.md` 2.9, five items.

## Tech stack

| Component | Choice | Notes |
|---|---|---|
| Language | Python 3.13 | Standard library first |
| HTTP server | `http.server` | 13 routes, no web framework |
| Model calls | `urllib.request` | OpenAI-compatible `/chat/completions`, no retry, no swallowed errors |
| Desktop window | pywebview | The only third-party runtime dependency |
| UI | Plain HTML / CSS / JS | One file, no build step, Markdown renderer built in |
| Config | Hand-written `.env` read/write | No python-dotenv |
| Concurrency | threading + contextvars | One workspace context bound per run |
| Packaging | PyInstaller | Output in `dist/ArmilGrid/` |
| Tests | unittest + ruff | 99 tests, 7 replay cases |
| Optional parsing | pypdf / python-docx | Missing parsers report an explicit error instead of guessing |

### Selection notes

- **No agent framework**: the loop here does three things (ask the model, run tools, feed results back) and fits in under a hundred lines; a framework's abstraction layer would hide the actual behaviour of step limits, budget and error handling.
- **No SSE or WebSocket**: single machine, single user; 500 ms polling is cheaper to implement and debug, and refresh recovery needs no extra protocol.
- **No RAG or vector search**: 52 questions and 20 companies fit into the context with room to spare; at this size a retrieval layer only adds a surface for errors.
- **No Electron or React**: the page must open offline with no build step, a single HTML file already covers it, and package size and startup time stay predictable.
- **No python-dotenv**: fewer than ten config keys, under forty lines to read and write them.

Every trade-off is recorded in `docs/agent/DESIGN.md` 2.6, row by row, with the rejected option and the reason.

### Why not a general chat window

Pasting the same material into a general chat window also produces advice. The difference is not the model but three constraints:

| Aspect | General chat window | ArmilGrid |
|---|---|---|
| Where requirements come from | Paraphrased by the model, no source to check against | The posting is kept in `inbox/JD.md` and each scale item carries a `why` pointing at it; given only a job title, the app asks for the text instead of inventing requirements |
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
| Model | Base URL, API key and model name of any OpenAI-compatible endpoint |

### Download and run

Download `ArmilGrid-0.29.2-win64.zip` from [Releases](https://github.com/Duckweed-yhb/ArmilGrid/releases/latest), unzip anywhere and double-click `ArmilGrid.exe`.

The first launch creates `.env` and `runs\` next to the exe. Installed somewhere unwritable such as `Program Files`, it falls back to `%APPDATA%\ArmilGrid` automatically.

### Model configuration

Open **Settings** in the top right, fill in the base URL, API key and model name, and save; changes take effect immediately without a restart. The shipped default points at the official DeepSeek endpoint and can be replaced with any OpenAI-compatible one.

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
| Input | One input box | Name, one-line goal, job posting |
| Behaviour | Answer the question, done | Every step lands a piece in the artifacts |
| Right column | Files and artifacts | Goal panel, files, artifacts, drafts |

<img src="docs/screenshots/04-new.png" alt="The New menu: conversation and task" width="900">

A task requires a name, capped at 20 characters; the one-line goal is optional. The name identifies it in the session list, the goal is how completion is judged, and both stay editable. A name occupies one line in the list and the sidebar heading, so shorter is better; an unnamed session is named from the first question by taking its first clause up to 12 characters, falling back to a hard cut with an ellipsis.

The third field is the job posting, pasted whole. The app writes it to `inbox/JD.md` first, then builds the scale against the original text; a line under the goal shows company, city and job type, so the source of the scale is visible. Given only a job title with no text, it asks for the posting instead of inventing requirements.

<img src="docs/screenshots/05-jd.png" alt="New task: the scale follows a pasted posting and the panel shows its source" width="900">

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
[step 3] save({'target': 'profile', 'content': '{"skills": [...], "radar": {...}}'})
[step 4] gap({})
[step 5] save({'target': 'report', 'content': '# Now / Target / Gap...'})
[trace] runs\20261216-124313\trace.json
```

The tools and arguments in those `[step N]` lines are chosen by the model. It may read the resume first or the posting first, and it retries with another file when it picks wrong; this is not a hard-coded pipeline.

## Tool reference

| Tool | Arguments | Purpose |
|---|---|---|
| `set_target` | `role, requirements, source?, posting?` | Sets the role scale: 2 to 6 abilities, 1 to 5 each; with a posting it stores the summary too, so the scale's source is visible |
| `read_docs` | `path?` | Lists files in the upload area; with `path`, just that file |
| `read_file` | `path, offset?, limit?` | Reads a file in pages; PDF and Word come out as text; drafts read back too |
| `ls` | `path?` | Shows uploads, drafts and artifacts at once |
| `write_file` | `path, content` | Writes into the draft area, creating parent directories; revising means overwriting |
| `rm` | `path` | Deletes a draft or an empty draft directory; uploads and artifacts are off limits |
| `gap` | none | Compares profile scores against the scale, item by item |
| `radar` | none | Six-axis capability bars, written to `radar.md` |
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
| `profile` | `profile.json` | Valid JSON, scores are integers 0-5, ids present in the scale, all six radar axes |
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

Three JSON files under `data/`, populated on install:

| File | Content | Current state |
|---|---|---|
| `questions.json` | Interview and written-test questions with reference answers | 52: Python 12, Agent 14, LLM 10, algorithms 8, CS basics 8 |
| `companies.json` | Companies building LLM / agent products, by city and role area | 20, public product lines only, no interview reports or stages |
| `applications.json` | Template for the application log | Empty; the live log is not here |

All questions are general. Every `process` field in the company database is blank: hiring stages change with the year and the team, no stable public version exists, and a query returns:

```
Stages: not recorded (check the company's own careers page before applying)
```

The application log does not live in a session. A scale is "what this role wants", one per session, so applying to two directions does not interfere; the log is "what I have already applied to", the same fact across sessions, so it sits in `applications.json` next to the install (the repository root when running from source). When it is empty, `funnel` suggests recording with `apply`:

```
Recorded: ByteDance | Agent application development intern | applied (2026-12-16)
1 in total: applied 1
```

## Tests and evals

99 unit tests cover the end-to-end flow, workspace bounds and server event collection:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\ruff check armilgrid tools tests
```

### Replay evals

Changing a prompt or a tool signature cannot be judged without a run, and a real model costs money, takes time, and blurs whether a failure came from the code or from the model.

The 7 cases under `evals/cases/` record the model's replies; everything else (loop, argument parsing, tools, budget, writes) runs in seconds at no cost:

```powershell
.\.venv\Scripts\python.exe -m armilgrid eval
```

```
[pass] 01-read-gap.json  read profile -> score -> gaps
       tools: read_docs -> save -> gap
...
7 / 7 passed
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
| Needs a real model | One real run, two runs agreeing | One real run passed (session `20261216-124313`), agreement pending |

Items that have not been run are marked pending and are not counted as passed.

## Measured runs

2026-12-16, `deepseek-v4.1-flash` through OpenCode Go, session `20261216-121218`, an 11-line resume in the inbox:

```text
[1] read_docs({})            1 file
[2] read_file("resume.md")   11 lines
[3] save(profile)            six axes plus radar, first try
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

## Known limits

| Not done | Reason |
|---|---|
| OCR | Scanned and image-only resumes cannot be read. Adding a recognition service would turn an offline desktop app into one that needs the network |
| Cloud accounts and sync | Data stays on this machine; copying `runs/` is the backup. A server means login, storage and permissions, which conflicts with "install and use" |
| RAG and vector search | 52 questions and 20 companies fit in the context with room to spare; at this size retrieval only adds a surface for errors |
| "Real questions from company X" | All 52 are general; a bank claiming real questions is out of date the next year |
| Judging whether a conclusion is right | Tools catch structural problems (invented quotes, out-of-range scores, unfinished rounds) but not a judgement that is simply off; a report still needs a human read |

Only Windows x64 is packaged. The source runs as a browser version on macOS and Linux, but that is unverified and not claimed as supported.

## FAQ

**Calls return 400 after saving settings.** On OpenCode Go both the gateway header and the model name are required: set the header to `x-opencode-session` and use the model id from the subscription. Leave the header empty for other endpoints.

**It forgot what I said earlier.** The context budget is below the model's window, so early steps were folded. The originals remain in `trace.json` but the model cannot see them. Raise `MAX_TOKENS` to the model's window.

**A PDF or Word resume cannot be read.** Check that `pypdf` or `python-docx` is installed. If the file is a scan or a full-page image there is no text layer, which needs OCR and is not supported.

**Installed under `Program Files`, it cannot write.** When the directory is unwritable the app switches to `%APPDATA%\ArmilGrid`; `.env` and `runs\` live there.

**Stop does not take effect immediately.** A request already in flight cannot be interrupted. The turn ends before the next step starts, so expect up to one model call of delay; steps and context are kept and the conversation continues.

**Does the application log survive a new session.** Yes. The application log and mock interview rounds live next to the install and are shared across sessions; the role scale is per session.

**A company's interview stages are missing.** Every `process` field is blank and returns "not recorded"; check the company's own careers page before applying.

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
- **Acceptance and roadmap**: acceptance criteria in `docs/agent/DESIGN.md` 2.9, the settled tech stack in 2.6, release notes in `CHANGELOG.md`.

## License

MIT