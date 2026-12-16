# ArmilGrid

> An operating system for your career growth. The skill is the recipe; the agent is the cook who can light the stove.

[简体中文](README.md) ｜ English

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Version](https://img.shields.io/badge/version-0.24.1-blue.svg)](CHANGELOG.md)
[![Last Commit](https://img.shields.io/github/last-commit/Duckweed-yhb/ArmilGrid)](https://github.com/Duckweed-yhb/ArmilGrid)

---

## What this is

ArmilGrid gives you a route, not a course list: lock a target role → find the skill gaps against that role → close them with one real project → split the project into Markdown lessons you build through → end up with something you can put on a resume.

The repository holds two layers:

| Layer | What it is | Where | Status |
|---|---|---|---|
| **Skill layer** | One instruction, nine modules; drop it into an AI assistant and it works | `skill/` | Available |
| **Agent layer** | Those modules turned into tools, plus a loop that decides what to call next | `armilgrid/` | Thirteen tools + a UI + replay evals |

<img src="docs/screenshots/01-task.png" alt="Task view: the tool calls on the left, the goal panel, files and artifacts on the right" width="900">

Left is the work, right is the result. The resume was uploaded by the user; that workspace is all it can read.

## Install and run

**[Download the latest release](https://github.com/Duckweed-yhb/ArmilGrid/releases/latest)** (`ArmilGrid-0.24.1-win64.zip`), unzip anywhere, double-click `ArmilGrid.exe`. No Python, no terminal.

The first launch writes a `.env` and a `runs\` next to the exe. Open **Settings** in the top right, fill in the base URL, key and model name, save — it takes effect immediately. It ships pointing at the OpenCode Go gateway; any OpenAI-compatible endpoint works.

How the three common ones are filled in:

| | Base URL | Gateway header | Model name |
|---|---|---|---|
| OpenCode Go | `https://opencode.ai/inference/go/v1` | `x-opencode-session` | Whatever the subscription gives you, e.g. `deepseek-v4.1-flash` |
| DeepSeek official | `https://api.deepseek.com/v1` | leave empty | `deepseek-chat` |
| Local Ollama | `http://127.0.0.1:11434/v1` | leave empty | a local tag such as `qwen2.5:14b` |

On OpenCode Go, missing either of those two fields is a 400: drop `x-opencode-session` and it complains, point a model name at the wrong gateway and it says no such model.

**The context budget** follows the model's window, it is not an arbitrary integer. A 64k window gets 64000, a 128k window 128000; set it lower and early steps get folded away mid-run — the originals stay in the trace, but the model can no longer see them, which shows up as "it forgot what I said earlier". Setting it larger than the window does not error out; the provider truncates and the extra room is wasted. Default is 65536.

Installed somewhere unwritable such as `Program Files`? It falls back to `%APPDATA%\ArmilGrid` on its own.

Prefer to build your own copy:

```powershell
.\.venv\Scripts\pip install pywebview pyinstaller
.\.venv\Scripts\pyinstaller ArmilGrid.spec
```

Output lands in `dist\ArmilGrid\`; the whole folder can be copied to a machine with no Python installed.

Just want to run the source: double-click `start.bat`; the browser opens `http://127.0.0.1:8770` by itself. The only difference is the address bar.

The top of the right pane is this session's name — the one you typed for a task, or just 对话 (conversation) — followed by file and artifact counts.
For a task, below that is the **goal** — which abilities the role wants, how much of each, what you were rated, what to fix next, collapsible.
Expanded, it groups by layer: a projects row and a written-test row, each showing the remaining gap.

**Files** — drag your resume, notes and job descriptions anywhere onto the chat, or use the paperclip left of the input box. That is all it can see. Uploaded the wrong thing? The × at the end of the row takes it back.
The bottom of the right pane is **artifacts** — `career-profile.md`, `profile.json`, `radar.md`; click a tab to switch.
On the left is the work itself: every tool call, the arguments it passed, what came back, one line at a time.

**There are two kinds of session**, under **+ New** in the top left — mixing them up feels wrong, so they stay apart:

| | Conversation | Task |
|---|---|---|
| What it has | One input box | A name, a one-line goal, a role rubric, an artifact list |
| How it answers | Answer, done | Every step lands a piece in the artifacts |
| Right pane | Files and artifacts only | Goal panel + files + artifacts + drafts |

<img src="docs/screenshots/04-new.png" alt="The + New menu: conversation and task, one line each" width="900">

<img src="docs/screenshots/02-chat.png" alt="A conversation: ask, answer; the right pane holds files and artifacts only" width="900">

A conversation carries no rubric. Ask "which part of Python should I fix first" and it will not reply "give me a role and materials so I can set the rubric" — that belongs in a task.

No Electron, no React, no npm. A standard-library `http.server` plus a single HTML file.

The **theme** menu at the top right carries six palettes: paper, ink, dusk, moss, clay, graphite — two of them dark, the rest shifting warm or cool. Your pick is remembered in the browser; `?theme=ink` previews one without overwriting it.

After cloning, the command line works too:

```powershell
.\.venv\Scripts\python.exe -m armilgrid app          # open the desktop window
.\.venv\Scripts\python.exe -m armilgrid serve        # start the UI for a browser
.\.venv\Scripts\python.exe -m armilgrid "what am I missing"  # one run, text only
```

Append `?session=xxx` to the URL to return to that workspace. The id lives in the browser, so a refresh keeps it; "new workspace" starts clean, "workspaces" lists the old ones.

<img src="docs/screenshots/03-sessions.png" alt="Session list: each row marked as conversation or task, with title, goal and step count" width="900">

The model writes markdown, and the UI lays it out — headings, lists, tables and code blocks look the way they should instead of leaving you to read `#` and `|`. Long text inside tool arguments gets its own card, folded when it runs past a screenful. The renderer is written into the page with no external library, because this page has to open offline.

### Carrying on the conversation

Inside one session you can keep asking. From the second turn on it carries the full previous context — what you asked, which tools it called, what came back. Measured: the first turn read a resume and found a gap of 15; asked only "so what do I fix first", it did not re-read the resume and went straight to projects for that gap.

Refreshing the page returns you to the session with the earlier turns laid out by round, parked on the last question, ready to continue. Clicking any entry under "History" switches to that session, and you can carry on there too.

### Settings and stopping

Top right, "settings" edits the endpoint, key, model, gateway session header, step limit and budget. It writes `.env` and takes effect immediately — no restart. The key is shown as its first six and last four characters; fill it in only to change it.

While a turn runs, "send" becomes "stop". Pressing it ends the turn before the next step starts — the steps already taken stay in the trace and the context stays, so the next question picks up. A request already in flight cannot be interrupted; expect up to one model call of delay.

### History and replay

"History" in the top right lists every run under `runs/`. Pick one and it replays: which step, which tool, what came back.

One run is one JSON file with two things in it:

- `steps` — for humans: the process;
- `messages` — for the model: the full context.

Steps alone let you review but not continue; context alone shows the words but not why. Store both and a single path is enough to replay.

To continue the conversation from the command line:

```powershell
.\.venv\Scripts\python.exe -m armilgrid --resume runs\20261216-121218\trace.json "keep going on my gaps"
```

### Context budget

The model's window is finite; tool output is not. `armilgrid/budget.py` applies three rules, in order:

1. A single result over the cap (an eighth of the budget, at least 3800 characters) keeps its head and tail, with the elided middle counted;
2. If the total still exceeds the budget, tool results are folded into one-line placeholders **oldest first**;
3. `system` and the first user message are never folded — that is "who I am" and "what to do".

Folding is not deletion: the originals stay in the trace under `runs/`. The UI shows a grey line when it fires:

```
[2] context budget · truncated 1 long result · 3261 → 2195
```

The budget defaults to 65536 and is changed in Settings or with the `MAX_TOKENS` environment variable, between 4000 and 2000000. Match it to the model's window: set it too low and early steps get folded away mid-run, and the model can no longer see what they said — which looks like "it forgot what I told it".

## The agent layer: thirteen tools

Thirteen tools, one loop.

| Tool | Arguments | What it does |
|---|---|---|
| `set_target` | `role, requirements, source?` | Sets the role scale: 2-6 requirements, 1-5 each. Empty on install, so this is the first thing it does |
| `read_docs` | `path?` (relative, optional) | Lists everything in the inbox; with `path`, just that file |
| `read_file` | `path, offset, limit` | Reads a file, paginated; PDF and Word come out as text; its own drafts read back too |
| `ls` | `path?` | Shows all three areas: what you gave, its own drafts, shipped artifacts |
| `write_file` | `path, content` | Writes into the draft area, creating parent dirs; overwrite is how it revises |
| `rm` | `path` | Deletes a draft (or an empty draft directory); your files and artifacts are off limits |
| `gap` | none | Scores the profile against the role scale |
| `radar` | none | Six-axis capability bars, written to `radar.md` |
| `quiz` | `action, topic, count, qid` | Draws questions, reveals answers |
| `company` | `name` | Interview process from the company database |
| `apply` | `company, role, status?, date?, note?` | Records an application. Same company plus same role updates the row instead of adding one |
| `funnel` | none | Counts and ratios at each application stage |
| `save` | `target, content` | Six targets: profile / report / projects / course / resume / portfolio |

The workspace is deliberately split three ways: `inbox/` is yours, read-only, and the only source of fact; `work/` is its draft area, free to create directories and revise; only `save` writes to `out/`, which is the "artifacts" column in the UI. Half-finished work stays in `work` — otherwise the artifact list is half drafts.

```powershell
python -m armilgrid "what am I missing"
```

```
[step 1] read_docs({})
[step 2] read_file({'path': 'resume.docx'})
[step 3] save({'target': 'profile', 'content': '{"skills": [...], "radar": {...}}'})
[step 4] gap({})
[step 5] save({'target': 'report', 'content': '# Now · Target · Gap...'})
[trace] runs\20261216-124313\trace.json

The largest gap is R2 (agent loop and tool calls): 0 out of 4...
```

Those `[step N]` lines are the model deciding what to call and with which arguments. It is not a hard-coded pipeline — it may read the resume first, or the job description, or pick wrong and try again. That is the difference between this and a script, and it is what an interview will ask about.

### The three bundled libraries

Three JSON files under `data/`, all populated out of the box:

| File | What is in it | Now |
|---|---|---|
| `questions.json` | Interview and written-test questions, each with a reference answer | 52: Python 12, Agent 14, LLM 10, algorithms 8, CS basics 8 |
| `companies.json` | Companies that build LLM / agent products, by city and role area | 20, public product lines only — **no interview reports or stages** |
| `applications.json` | The template for your application log | Empty. The real log is not here — see below |

The questions are generic, not anyone's leaked originals — most "company X's real question" lists circulating online are invented. Every `process` field in the company library is left blank: hiring stages change with the year and the team, no stable public version exists, and a plausible-looking guess does more harm than a blank. Ask it and it answers:

```
Stages: not recorded (check the company's own careers page before applying)
```

**The application log does not live in a session.** A rubric is "what this role wants", so one per session makes sense: apply to two directions and the two scales do not interfere. The log records "what I have already applied to" — open another session tomorrow and it is the same fact. So it sits in one `applications.json` next to the install (the repository root when running from source), shared across sessions. Empty, `funnel` tells you to record with `apply` rather than hand-editing JSON:

```
Recorded: ByteDance | Agent application development intern | applied (2026-12-16)
1 in total: applied 1
```

Recording the same company and role again **updates** the row rather than adding one: an application is one thing progressing, and a duplicate counts the conversion twice.

The old behaviour is still there for empty files — the worst thing an agent can do is not "fail to answer", it is filling the hole with a template so you believe there is content.

### Why so few parameters

`gap` and `save` take no path argument on purpose; paths are fixed in `tools.py`. The model has no room to get them wrong, so calls succeed.

This is the most counter-intuitive rule in agent engineering: **the more flexible a tool looks, the more often the model misuses it.** Add another tool before adding five parameters to this one.

### How to add a tool

Write a function in `armilgrid/tools.py`, add a schema, register it in `REGISTRY`. The loop does not change.

## Evals: verifiable without a key

Change a prompt or a tool signature and you cannot know what broke without running it. Real models cost money, take time, and blur the line between "the code broke" and "the model had a bad day".

`evals/cases/` holds five cases with the model's replies recorded. Everything else — loop, argument parsing, tools, budget, writes — runs in seconds at no cost.

```powershell
.\.venv\Scripts\python.exe -m armilgrid eval
```

```
[pass] 01-read-gap.json  read profile → score → gaps
       tools: read_docs → save → gap
...
5 / 5 passed
```

`--twice` runs each case twice and compares the artifacts byte for byte: **the conclusion is stable not because the model is stable, but because the conclusion comes from tools.** That line is for humans — a real model drifts with a rephrasing; judgement in code does not.

The fake model is not "pretending to be smart"; it plays back what was recorded. What is tested here is the engineering, not the model.

## Where the materials come from

It used to read a directory named by an environment variable — the agent read your disk directly. That only works for one person: open it on another machine and the directory is empty, so the model starts guessing `/home` and `/Users`.

Now it is one workspace per session:

```text
runs/20261216-121218/
  inbox/       what you uploaded. the only place the agent reads
  work/        its draft area: intermediate notes, samples, multi-file plans
  out/         what it wrote
  data/        the role rubric, copied from data/
  trace.json   the whole run
```

Drag your resume, notes and job description into the right pane. It cannot reach anything else — not because it is well behaved, but because `Workspace.safe()` returns `None` for `../..`, `/etc/passwd` and `C:/Windows`, and `read_file` says "not in the upload directory" when it gets `None`.

With nothing uploaded it does not improvise; it asks for three things: a resume or project history, courses taken and problems solved, and the target role. That rule is in the system prompt and a test holds it (`test_empty_inbox_makes_agent_ask`).

## What a real run looks like

2026-12-16, `deepseek-v4.1-flash` through OpenCode Go, session `20261216-121218`, an 11-line resume in the inbox:

```text
[1] read_docs({})            1 file
[2] read_file("resume.md")   11 lines
[3] save(profile)            six axes + radar, first try
[4] gap({})                  gap of 15
[5] save(report)             the gap report
```

Five steps to converge, with no absolute path anywhere.

The other side of the same coin: ask the same question with an empty inbox and it calls no tools at all — it asks for materials.

Swap in a table-formatted Word resume (`resume.docx`, 36 KB), session `20261216-124313`:

```text
[1] read_docs({})            1 file (Word)
[2] read_file("resume.docx") paragraphs + tables flattened to a | b | c
[3] save(profile)
[4] gap({})
[5] save(report)
[6] radar({})
```

Five steps, three artifacts. The table row "scraper, 600 lines of Python" became the evidence for R1 and "course project, 85" became the evidence for R6 — the tables were not lost, so the report holds up.

Two runs burned before this version: the first spent six steps guessing drive letters, the second took twelve steps and saved the wrong shape three times. Both were the same bug — leaving something the model must know for it to guess, instead of putting it in the system prompt or the tool description.

## Self-check: where this project actually stands

```powershell
.\.venv\Scripts\python.exe -m armilgrid check
```

Two categories, never mixed:

| Category | Content | Now |
|---|---|---|
| Verifiable offline | Tools present, data parses, replay passes, output directory writable | All pass |
| Needs a real model | One real run, two runs agreeing | One real run passed (session `20261216-124313`); agreement pending |

Painting "pending" as a tick is the easiest fake move in a project like this. Here, empty means empty.

### Getting it running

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

Two things are optional: **PDF resumes** (`pip install pypdf`) and **Word resumes** (`pip install python-docx`). Install them and `read_file` reads the text directly; skip them and the whole project still runs, with the matching format saying "this machine has no pypdf / python-docx, cannot read it" instead of guessing. Word tables are flattened to `a | b | c` — resumes use tables heavily, and reading only paragraphs means reading half. Scanned PDFs (no text layer) and image-only docx files are out of scope: that needs OCR.

### Layout

```
armilgrid/
  __main__.py   CLI entry: one run / --resume / serve / eval / check
  loop.py       the while loop: ask the model → run tools → feed results back → ask again
  budget.py     context budget: truncate one, fold oldest first, keep both ends
  tools.py      thirteen tools, functions plus schemas
  workspace.py  one workspace per session: inbox / out / data, and the bounds check
  server.py     local server: sessions, uploads, runs, settings, stop, history
  llm.py        one HTTP call. no retry, no swallowed errors
  trace.py      one run, one JSON: process plus context
  check.py      self-check: offline items tick, real-model items judged on evidence in runs/, "pending" otherwise
  evals.py      replay cases, compare tool sequence, artifacts, determinism
  config.py     environment variables
  paths.py      where things live: next to the exe once packaged, the repo root otherwise
  desktop.py    desktop window: find a free port, start the server, point the window at it
  web/
    index.html  the UI. plain JS, no build step
start.bat       double-click: start the server, open the browser
ArmilGrid.spec  PyInstaller config; output goes to dist/ArmilGrid/
evals/cases/    five fixed tasks, each with a recorded reply and assertions
data/                default rubric and databases, copied into every new session
  target.json        the role rubric (six axes, 0-5 each)
  questions.json     question bank: 52, each with a reference answer
  companies.json     company database: 20, stages and interview reports left blank
  applications.json  template for the log; the live log sits next to the install
runs/                sessions, one directory each:
  <timestamp>/inbox/      what the user uploaded
  <timestamp>/out/        artifacts from this session
  <timestamp>/data/       this session's copy of the rubric
  <timestamp>/trace.json  process + context
skill/               the recipe: nine modules, docs and examples
  SKILL.md
  references/        scoring rules and data discipline
  templates/         starting skeletons for projects and courses
  examples/          full conversation walkthroughs
docs/agent/          design doc (§2.6 tech stack, §2.9 acceptance) and roadmap
tests/               64 tests, end-to-end flow, bounds and server event collection
```

### Acceptance

`docs/agent/DESIGN.md` §2.9, five items; missing one means not done. Every row in the tech stack records who was rejected and why — see §2.6.

## Skill layer: install and use

1. Clone the repository (or download and extract it):

   ```bash
   git clone https://github.com/Duckweed-yhb/ArmilGrid.git
   ```

2. Drop the whole `skill/` directory into your assistant's skills folder, or paste the contents of `skill/SKILL.md` into the conversation.

3. Say: "follow ArmilGrid and tell me what to do next".

`skill/SKILL.md` is the Chinese core instruction; `skill/SKILL.en.md` is the English twin with the same nine modules and commands.

## How the two layers divide the work

The skill layer settles the methodology, module boundaries and data discipline; the agent layer grows orchestration on top of that foundation, moving from "you type a command, it answers once" to "it knows what the next step is".

## License

MIT

---

> Chinese is the primary language; every document has an `.en.md` twin. Both change together, and CI compares the pairs.
