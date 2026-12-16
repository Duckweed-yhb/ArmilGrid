# ArmilGrid

> A career coach for Windows: set a scale for the job you want, measure the gap, close it with one project.

[简体中文](README.md) ｜ English

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Version](https://img.shields.io/badge/version-0.27.0-blue.svg)](CHANGELOG.md)
[![Last Commit](https://img.shields.io/github/last-commit/Duckweed-yhb/ArmilGrid)](https://github.com/Duckweed-yhb/ArmilGrid)

---

## What this is

Give it a target role and a resume. It scores you against the role's requirements line by line, names what is missing, then hands you one project that closes the gap and is worth showing. The project gets split into Markdown lessons, so building it is the studying.

Five steps: pick the role, score, find the gap, get a project, practise the interview.

The repository holds two layers:

| Layer | What it is | Where |
|---|---|---|
| Skill | One instruction, nine modules. Paste it into any AI assistant and it walks you through the same process | `skill/` |
| Agent | Those nine modules turned into fifteen tools, plus a loop that decides what to call next, with a window on top | `armilgrid/` |

The fifteen tools live in 13 modules, about 3000 lines of Python. The UI is one HTML file with no build step, and there are 99 tests. `pywebview` is the only third-party package at runtime, and the packed exe does not even need Python installed.

<img src="docs/screenshots/01-task.png" alt="Task view: tool calls on the left, goal panel, files and artifacts on the right" width="900">

Left is the work, right is what came out of it. The resume was uploaded by the user; the workspace is all it can read.

## How it is built

![Architecture](docs/architecture.svg)

Four blocks, top to bottom: a window holding a single-page UI that talks to a local `http.server`; the server starts a run and `loop.py` turns one question at a time, twelve steps at most; the tools it asks for live in `tools.py`, fifteen of them, and every read and write lands in that session's own directory. One external call: any OpenAI-compatible endpoint.

One run does five things: read config, assemble context (fold oldest first when over budget), ask the model, run the tools it asks for, write the results back. The loop does not know what should happen next — that is the model's call. The loop only guarantees a step ceiling, a record of every step, and that errors flow back instead of vanishing.

- **The server is local**: no account, no second device, and closing the window stops it.
- **One trace per run**: `runs/<time>/trace.json` holds both `steps` (the process, for humans) and `messages` (the context, for the model). Steps alone let you review but not continue; context alone shows the words but not why.
- **Three parts to a workspace**: `inbox` is read-only and holds what you gave it; `work` is its scratch space; only `save` can write `out`. Drafts never mix into artifacts, so that panel is never half finished work.

### Layout

```
armilgrid/
  __main__.py   CLI entry: one run / --resume / serve / eval / check
  loop.py       the while loop: ask the model, run tools, feed results back, ask again
  budget.py     context budget: truncate one, fold oldest first, keep both ends
  tools.py      fifteen tools, functions plus schemas
  workspace.py  one workspace per session: inbox / work / out / data, and the bounds check
  server.py     local server: sessions, uploads, runs, settings, stop, history
  llm.py        one HTTP call. no retry, no swallowed errors
  trace.py      one run, one JSON: process plus context
  check.py      self-check: offline items tick, real-model items judged on evidence in runs/
  evals.py      replay cases, compare tool sequence, artifacts, determinism
  config.py     environment variables
  paths.py      where things live: next to the exe once packaged, the repo root otherwise
  desktop.py    desktop window: find a free port, start the server, point the window at it
  web/
    index.html  the UI. plain JS, no build step
start.bat       double-click: start the server, open the browser
ArmilGrid.spec  PyInstaller config; output goes to dist/ArmilGrid/
evals/cases/    seven fixed tasks, each with a recorded reply and assertions
data/                default scale and databases, copied into every new session
  target.json        the role scale (six axes, 0-5 each)
  questions.json     question bank: 52, each with a reference answer
  companies.json     company database: 20, stages and interview reports left blank
  applications.json  template for the log; the live log sits next to the install
  interviews.json    mock interview rounds; also next to the install, created after round one
runs/                sessions, one directory each:
  <timestamp>/meta.json     conversation or task, its name, its goal
  <timestamp>/inbox/        what the user uploaded
  <timestamp>/work/         its draft area: intermediate notes, samples, multi-file plans
  <timestamp>/out/          artifacts from this session
  <timestamp>/data/         this session's copy of the scale
  <timestamp>/trace.json    process + context
skill/               the recipe: nine modules, docs and examples
  SKILL.md
  references/        scoring rules and data discipline
  templates/         starting skeletons for projects and courses
  examples/          full conversation walkthroughs
docs/agent/          design doc (tech stack in 2.6, acceptance in 2.9) and roadmap
tests/               99 tests: end-to-end flow, bounds, server event collection
```

Acceptance lives in `docs/agent/DESIGN.md` 2.9, five items, missing one means not done. Every row of the tech stack records who was rejected and why, in 2.6.

## Install and run

**[Download the latest release](https://github.com/Duckweed-yhb/ArmilGrid/releases/latest)** (`ArmilGrid-0.27.0-win64.zip`), unzip anywhere, double-click `ArmilGrid.exe`. No Python, no terminal.

The first launch writes a `.env` and a `runs\` next to the exe. Open **Settings** in the top right, fill in the base URL, key and model name, save. It takes effect immediately. It ships pointing at the OpenCode Go gateway; any OpenAI-compatible endpoint works.

| | Base URL | Gateway header | Model name |
|---|---|---|---|
| OpenCode Go | `https://opencode.ai/inference/go/v1` | `x-opencode-session` | Whatever the subscription gives you, e.g. `deepseek-v4.1-flash` |
| DeepSeek official | `https://api.deepseek.com/v1` | leave empty | `deepseek-chat` |
| Local Ollama | `http://127.0.0.1:11434/v1` | leave empty | a local tag such as `qwen2.5:14b` |

On OpenCode Go, missing either of those two fields is a 400: drop the session header and it rejects the call, point a model name at the wrong gateway and it says no such model.

**The context budget** follows the model's window. A 64k window gets 64000, a 128k window 128000. Set it lower and early steps get folded away mid-run (the originals stay in the trace, the model can no longer see them), which shows up as "it forgot what I told it". Set it higher than the window and the provider truncates, so the extra room buys nothing. Default is 65536.

Installed somewhere unwritable such as `Program Files`? It falls back to `%APPDATA%\ArmilGrid` on its own.

### Build your own

```powershell
.\.venv\Scripts\pip install pywebview pyinstaller
.\.venv\Scripts\pyinstaller ArmilGrid.spec
```

Output lands in `dist\ArmilGrid\`; the whole folder runs on a machine with no Python installed. To just run the source, double-click `start.bat` and the browser opens `http://127.0.0.1:8770`.

### Running from source

```powershell
python -m venv .venv
copy .env.example .env
# open .env and fill in LLM_API_KEY (any OpenAI-compatible endpoint works)
```

Then double-click `start.bat`, or:

```powershell
.\.venv\Scripts\python.exe -m armilgrid "what is in my career profile"
```

No third-party dependencies: `urllib` for HTTP, `os.environ` for config, `http.server` for the UI. For the core, `pip install` is empty.

Two things are optional: PDF resumes (`pip install pypdf`) and Word resumes (`pip install python-docx`). Install them and `read_file` reads the text; skip them and the project still runs, with that format saying "this machine has no pypdf / python-docx, cannot read it" instead of guessing. Word tables are flattened to `a | b | c`, and resumes use tables heavily, so reading only paragraphs reads half. Scanned PDFs without a text layer and image-only docx files are out of scope; that needs OCR.

## The window

The left column is the work itself: every tool call, the arguments, what came back, in order. The right column is what the run produced.

At the top sits the session name, the one you typed for a task or 对话 for a conversation, followed by file and artifact counts. A task also gets a **goal** panel: which abilities the role wants, how much of each, what you were rated, what to fix next, collapsible. Expanded, it groups by projects and written test, each showing the remaining gap.

**Files** are yours: drag a resume, notes or a job description onto the chat, or use the paperclip left of the input box. That is all it can read; the × at the end of a row takes one back.

**Artifacts** are what it wrote: `career-profile.md`, `profile.json`, `radar.md`, one tab each.

Six palettes under **theme**: paper, ink, dusk, moss, clay, graphite. Your pick is remembered in the browser; `?theme=ink` previews one without overwriting it.

Four typefaces sit at the bottom of the same panel: sans, Song, Kai and FangSong; also remembered, and `?font=kai` previews one. The default is Song — body text and every report you read use it, while monospace is kept for tool arguments, JSON and code blocks.

No Electron, no React, no npm. A standard-library `http.server` plus one HTML file.

After cloning, the command line works too:

```powershell
.\.venv\Scripts\python.exe -m armilgrid app          # open the desktop window
.\.venv\Scripts\python.exe -m armilgrid serve        # start the server, use a browser
.\.venv\Scripts\python.exe -m armilgrid "what am I missing"  # one run, text only
```

Append `?session=xxx` to the URL to return to that session. The id lives in the browser, so a refresh keeps it.

### Two kinds of session

Two paths under **+ New** in the top left:

| | Conversation | Task |
|---|---|---|
| What it has | One input box | A name, a one-line goal, a role scale, an artifact list |
| How it answers | Answer, done | Every step lands a piece in the artifacts |
| Right column | Files and artifacts | Goal panel + files + artifacts + drafts |

<img src="docs/screenshots/04-new.png" alt="The + New menu: conversation and task, one line each" width="900">

A task asks for a name (required) and a one-line goal (optional). The name is how it shows up in the list; the goal is how it decides whether the job is done. Both stay editable.

The third field is the **job description**. Paste it whole and the app first writes it to `inbox/JD.md`, then quotes it line by line while building the scale; the goal panel gains a line under the role with company, city and job type, so you can see which posting the scale came from. A bare job title is not a posting: it asks for the real text instead of inventing requirements.

<img src="docs/screenshots/05-jd.png" alt="New task: paste a posting and the scale quotes it; the panel shows where it came from" width="900">

The scale holds only abilities practice can move. Degree, days per week and internship length are hard gates: they do not take a slot, they go into the hard-conditions section of the gap report.

<img src="docs/screenshots/02-chat.png" alt="A conversation: ask, answer; the right column holds files and artifacts only" width="900">

A conversation carries no scale. Ask "which part of Python should I fix first" and it answers. Ask the same thing inside a task and it scores you against the role first, then picks.

Inside one task you keep going. From the second turn on it carries the full previous context: what you asked, which tools ran, what came back. Measured: the first turn read a resume and found a gap of 15; asked only "so what do I fix first", it did not re-read the resume and went straight to projects for that 15.

A refresh returns you to the session with the earlier turns laid out by round, parked on the last question. **Sessions** lists the old ones, each row marked as conversation or task.

<img src="docs/screenshots/03-sessions.png" alt="Session list: each row marked as conversation or task, with title, goal and step count" width="900">

The model writes Markdown and the window lays it out: headings, lists, tables and code blocks look the way they should instead of leaving you to read `#` and `|`. Long text inside tool arguments gets its own card, folded past a screenful. The renderer is written into the page with no external library, because this page has to open offline.

### Settings and stopping

**Settings** edits the endpoint, key, model, session header, step limit and budget. It writes `.env` and takes effect without a restart. The key is shown as its first six and last four characters; fill it in only to change it.

While a turn runs, **send** becomes **stop**. Pressing it ends the turn before the next step starts; the steps already taken stay in the trace and the context stays, so the next question picks up. A request already in flight cannot be interrupted, so expect up to one model call of delay.

### History and replay

**History** lists every run under `runs/`. Pick one and it replays: which step, which tool, what came back.

One run is one JSON file with two things in it: `steps` for humans (the process) and `messages` for the model (the full context). Steps alone let you review but not continue; context alone shows the words but not why. Both, and a single path replays the run.

To continue from the command line:

```powershell
.\.venv\Scripts\python.exe -m armilgrid --resume runs\20261216-121218\trace.json "keep going on my gaps"
```

## Fifteen tools

| Tool | Arguments | What it does |
|---|---|---|
| `set_target` | `role, requirements, source?, posting?` | Sets the role scale: 2 to 6 abilities, 1 to 5 each. Empty on install, so this is the first thing it does. Given a posting, it keeps the summary too, so the panel can show what the scale was based on |
| `read_docs` | `path?` (relative, optional) | Lists everything in the upload area; with `path`, just that file |
| `read_file` | `path, offset, limit` | Reads a file in pages; PDF and Word come out as text; its own drafts read back too |
| `ls` | `path?` | All three areas at once: what you gave, its drafts, shipped artifacts |
| `write_file` | `path, content` | Writes into the draft area, creating parent directories. Revising means overwriting |
| `rm` | `path` | Deletes a draft or an empty draft directory; your files and artifacts are off limits |
| `gap` | none | Scores the profile against the scale, item by item |
| `radar` | none | Six-axis capability bars, written to `radar.md` |
| `quiz` | `action, topic, count, qid` | Draws questions, reveals answers |
| `resume` | `action, path?, role?, review?` | Resume review: four items at 25 each, every note anchored to a quote, written to `resume-review.md` |
| `mock` | `action, topic, count, qid, answer, report, score?` | Mock interview: draw, record answers, close with a report in `interview-<time>.md` |
| `company` | `name` | Looks up hiring areas in the company database |
| `apply` | `company, role, status?, date?, note?` | Records an application. Same company and role updates the row |
| `funnel` | none | Counts and ratios at each application stage |
| `save` | `target, content` | Six targets: profile / report / projects / course / resume / portfolio |

The workspace is split three ways: `inbox/` is yours, read-only, and the only source of fact; `work/` is its draft area, free to create and revise; only `save` writes to `out/`, which is the **artifacts** column. Half-finished work stays in `work`, otherwise the artifact list is half drafts.

```powershell
python -m armilgrid "what am I missing"
```

```
[step 1] read_docs({})
[step 2] read_file({'path': 'resume.docx'})
[step 3] save({'target': 'profile', 'content': '{"skills": [...], "radar": {...}}'})
[step 4] gap({})
[step 5] save({'target': 'report', 'content': '# Now / Target / Gap...'})
[trace] runs\20261216-124313\trace.json

The largest gap is R2 (agent loop and tool calls): 0 out of 4...
```

Those `[step N]` lines are the model choosing what to call and with which arguments. It may read the resume first, or the job description, or pick wrong and try another file. It is not a hard-coded pipeline.

### Resume, questions, interview

Four jobs on this line, and four tools, because they fail in different ways:

| You want | Tool | What it blocks |
|---|---|---|
| Which abilities the role wants and which are missing | `gap` | No scale, no score: it refuses to compute a gap against a blank scale |
| Whether the resume reads well | `resume` | Every comment carries a quote; a quote it cannot find in the file is rejected |
| Memorising answers | `quiz` | An empty bank is stated as empty, never filled with a template |
| Saying it out loud | `mock` | No closing before every question is answered; a report shorter than the questions is refused |

The resume review scores four items at 25 each: project evidence, role fit, structure, wording. Each item carries three things: the quote, the problem, the rewritten line. The tool adds the total; a total the model reports itself is ignored.

A mock interview asks one question at a time and records your exact words as you answer. Closing writes two places: the report into `out/interview-<time>.md`, one summary row into `interviews.json` next to the install, beside the application log. Ask in another session how many rounds you have done and the average, and it reads the same file.

### Three places it does not improvise

1. **Few parameters**: `gap` and `save` take no path argument; paths are fixed in `tools.py`. The model has no room to get them wrong. The more flexible a tool looks, the more often the model misuses it: add another tool before adding five parameters to this one.
2. **Validate before writing**: checks run before anything hits disk. A resume quote not in the file is rejected, the total is added by the tool, a session cannot close with questions unanswered, a blank scale scores nothing. Better to write nothing than to write something wrong.
3. **Missing data is stated as missing**: every company's process field is blank, an empty question bank is called empty. A blank makes you go look it up; an invented answer does not, and that is the whole difference.

The cost is that it looks less capable than it could: ask about one company's interview stages and it answers "not recorded".

### Adding one

Write a function in `armilgrid/tools.py`, add a schema, register it in `REGISTRY`. The loop does not change.

## The bundled libraries

Three JSON files under `data/`, populated on install:

| File | What is in it | Now |
|---|---|---|
| `questions.json` | Interview and written-test questions, each with a reference answer | 52: Python 12, Agent 14, LLM 10, algorithms 8, CS basics 8 |
| `companies.json` | Companies that build LLM / agent products, by city and role area | 20, public product lines only, no interview reports or stages |
| `applications.json` | The template for your application log | Empty. The live log is not here |

The questions are generic, not anyone's originals. Every `process` field in the company library is blank: hiring stages change with the year and the team, no stable public version exists, and a plausible-looking guess does more harm than a blank. Ask it and it answers:

```
Stages: not recorded (check the company's own careers page before applying)
```

**The application log does not live in a session.** A scale is "what this role wants", so one per session makes sense: apply to two directions and the two scales do not interfere. The log records "what I have already applied to", the same fact tomorrow in another session. So it sits in one `applications.json` next to the install (the repository root when running from source), shared across sessions. Empty, `funnel` tells you to record with `apply` instead of hand-editing JSON:

```
Recorded: ByteDance | Agent application development intern | applied (2026-12-16)
1 in total: applied 1
```

Recording the same company and role again updates the row instead of adding one. An application is one thing progressing, and a duplicate counts the conversion twice.

## Evals

Change a prompt or a tool signature and you cannot know what broke without running it. Real models cost money, take time, and blur the line between "the code broke" and "the model had a bad day".

`evals/cases/` holds seven cases with the model's replies recorded. Everything else (loop, argument parsing, tools, budget, writes) runs in seconds at no cost.

```powershell
.\.venv\Scripts\python.exe -m armilgrid eval
```

```
[pass] 01-read-gap.json  read profile -> score -> gaps
       tools: read_docs -> save -> gap
...
7 / 7 passed
```

`--twice` runs each case twice and compares the artifacts byte for byte. The conclusion holds not because the model is stable but because the conclusion comes from tools, and a rephrasing does not move code.

The fake model does not pretend to be smart; it plays back what was recorded. What is tested here is the engineering.

## What a real run looks like

2026-12-16, `deepseek-v4.1-flash` through OpenCode Go, session `20261216-121218`, an 11-line resume in the inbox:

```text
[1] read_docs({})            1 file
[2] read_file("resume.md")   11 lines
[3] save(profile)            six axes + radar, first try
[4] gap({})                  gap of 15
[5] save(report)             the gap report
```

Five steps to converge, no absolute path anywhere. Ask the same thing with an empty inbox and it calls no tools at all; it asks for materials.

Swap in a table-formatted Word resume (`resume.docx`, 36 KB), session `20261216-124313`:

```text
[1] read_docs({})            1 file (Word)
[2] read_file("resume.docx") paragraphs + tables flattened to a | b | c
[3] save(profile)
[4] gap({})
[5] save(report)
[6] radar({})
```

The table row "scraper, 600 lines of Python" became the evidence for R1 and "course project, 85" became the evidence for R6. The tables survived, so the report holds up.

Two versions burned before this one: one spent six steps guessing drive letters, one took twelve steps and saved the wrong shape three times. Same fix both times, moving what the model must know out of its guesswork and into the system prompt or the tool description.

## Self-check

```powershell
.\.venv\Scripts\python.exe -m armilgrid check
```

Two categories, never mixed:

| Category | Content | Now |
|---|---|---|
| Verifiable offline | Tools present, data parses, replay passes, output directory writable | All pass |
| Needs a real model | One real run, two runs agreeing | One real run passed (session `20261216-124313`), agreement pending |

Pending means pending. No tick without a run.

## Limits

Stating what it does not do is more useful than stating what it does:

| Not done | Why |
|---|---|
| OCR | Scanned or image-only resumes cannot be read. Hanging a recognition service off it would turn an offline desktop app into one that needs the network |
| Cloud accounts, sync | Data stays on this machine; copy `runs/` and that is your backup. A server means login, storage and permissions, which fights "install and use" |
| RAG / vector search | 52 questions and 20 companies fit in the context with room to spare. Retrieval is built for thousands; here it is one more layer that can break |
| "Real questions from company X" | All 52 are general. A bank claiming real questions is wrong the next year |
| Judging right from wrong | The tools stop bad structure (invented quotes, out-of-range scores, an unfinished session). They cannot stop a judgement that is simply off. Whether a report is worth trusting is still a human call |

Only Windows x64 is packaged. The source runs as a browser version on macOS and Linux, but nobody has verified it, so it is not claimed as supported.

## Using the skill alone

1. Clone the repository or download and extract it:

   ```bash
   git clone https://github.com/Duckweed-yhb/ArmilGrid.git
   ```

2. Drop the whole `skill/` directory into your assistant's skills folder, or paste the contents of `skill/SKILL.md` into the conversation.

3. Say: "follow ArmilGrid and tell me what to do next".

`skill/SKILL.md` is the Chinese core instruction, `skill/SKILL.en.md` the English twin, nine modules and commands matching one for one.

## License

MIT

---

Chinese is the primary language; every document has an `.en.md` twin. Both change together, and CI compares the structures.
