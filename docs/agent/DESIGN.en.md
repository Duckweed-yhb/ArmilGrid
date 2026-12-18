# ArmilGrid Agent · Design

> Version: 1.0 (matches 0.32.1, implemented)
> Status: written before the build, corrected against the code afterwards
> One document answers two things: what this agent can do, and how it is put together.
> Related: [README.en.md](../../README.en.md) (front page) · [skill/SKILL.en.md](../../skill/SKILL.en.md) (capability source) · [skill/references/methodology.en.md](../../skill/references/methodology.en.md) (scoring rules and data discipline)

---

## Contents

- [Part I — Capabilities](#part-i--capabilities)
- [Part II — Architecture](#part-ii--architecture)

---

## Part I — Capabilities

> **In one line**: An AI career coach on the Windows desktop — it turns a posting into a rubric, checks a resume against it, runs mock interviews, and writes every artifact to disk.
> **Status legend**: ⚪ to confirm / 🟢 settled / 🔵 in progress

### 1.1 Capability overview

```text
ArmilGrid Agent (three layers)
├── Agent runtime (loop.py)
│   ├── Ask, act, ask   the model says what to call; the result goes back in and it is asked again
│   ├── Tool calls      16 tools dispatched by name; bad arguments get one corrective message
│   ├── Context budget  truncate a single message, fold old turns, keep head and tail intact
│   ├── Trace           every tool, argument and result lands in trace.json, replayable
│   └── Stop            /api/stop is set; the run exits before the next tool call
├── Tool layer (tools.py · 16)
│   ├── Read / write    read_docs · read_file · ls · write_file · save · rm
│   ├── Rubric / gaps   set_target · radar · gap · jobs
│   └── Job search      resume · quiz · mock · company · apply · funnel
└── Data layer (one workspace per session)
    ├── inbox           what you uploaded, read-only
    ├── work            its scratch space, safe to delete
    ├── out             artifacts; only save can write here
    └── data            rubric and bank copies, seeded from data/ per session (direction presets are read-only and not copied)

One external call: any OpenAI-compatible /chat/completions
```

### 1.2 Why it counts as an agent

| Ability | Where it lives | Status |
|---|---|---|
| Tool calls | 16 schemas in `tools.SCHEMAS`, dispatched through `REGISTRY`; a `TypeError` becomes a "wrong arguments, try again as described" message | ✅ |
| Context management | `budget.py`: truncate an over-long message, fold old turns when over budget, keep system and the latest turn | ✅ |
| Traceability | `trace.py` stores `steps` (for humans) and `messages` (for the model) | ✅ |
| Stop mid-run | `/api/stop`; the run exits before the next tool call instead of leaving half a turn in the air | ✅ |
| Goal injection | A rubric block in the system prompt; when the rubric is empty it looks for a posting in `inbox/JD.md` first | ✅ |
| Cross-session continuity | Not done. Every session is independent; the rubric is copied fresh from the template | — |
| Proactive reminders | Not done. It does not reach out, and nothing runs in the background | — |

### 1.3 The 16 tools

**Read and write**

| Tool | Arguments | Does |
|---|---|---|
| `read_docs` | `path?` | Lists uploaded files with line counts; these are the only files it can read |
| `read_file` | `path, offset?, limit?` | Reads the body, first 200 lines by default; reads PDF and Word too when pypdf / python-docx are installed |
| `ls` | `path?` | Three sections: uploaded files, working drafts, delivered artifacts |
| `write_file` | `path, content` | Writes to the scratch area; overwriting the same name is how it revises |
| `save` | `target, content` | Writes a real artifact. `target` is one of `profile` / `report` / `projects` / `course` / `resume` / `portfolio` |
| `rm` | `path` | Deletes drafts only; inbox and out are off limits |

**Rubric and gaps**

| Tool | Arguments | Does |
|---|---|---|
| `set_target` | `role, requirements?, source?, posting?, preset?` | Sets the rubric: 2–6 abilities with weights. A posting, if given, is stored alongside; with no original text, `preset` drafts one, and the two are mutually exclusive |
| `radar` | — | Writes the six-axis radar to `radar.md`. The axis names are fixed |
| `gap` | — | Scores each ability against the rubric and shows the distance |
| `jobs` | `direction?` | Direction market: no argument lists 12 directions with posting counts; one argument returns mention rates, the preset rubric and representative posting links. Offline snapshot data; method and boundaries come with the output |

**Job search**

| Tool | Arguments | Does |
|---|---|---|
| `resume` | `action, path?, role?, review?` | Resume review: four dimensions, 25 points each. `read` returns the text and rules, `save` submits scores whose quotes must match the source verbatim |
| `quiz` | `action, topic?, count?, qid?` | Draws questions and reveals answers; it does not grade |
| `mock` | `action, topic?, count?, qid?, answer?, report?, score?` | Mock interview: `start` → `answer` → `wrap`. It will not wrap while questions are unanswered |
| `company` | `name?` | Looks up hiring process in the company bank; missing means blank |
| `apply` | `company, role, status?, date?, note?` | Records an application. The same company and role updates rather than duplicates |
| `funnel` | — | Counts applications per stage and the conversion between them |

### 1.4 Where the skill's nine methods ended up

The flows in `skill/SKILL.md` are written as prose instructions. Once tooled, they map one to one — but not every block deserves its own tool:

| Method in the skill | Tool | Difference |
|---|---|---|
| Role targeting | `jobs` + `set_target` + `radar` | With no direction yet, check the market first; the rubric lands in `target.json` and the six axes come from `methodology.md` |
| Gap analysis | `gap` | Sorted by impact × urgency |
| Project generator | `save(target="projects")` | No separate tool; goes through save |
| Course generator | `save(target="course")` | Same |
| Portfolio builder | `save(target="portfolio")` | Same |
| Resume generation | — | Only review was built; there is no per-posting draft generator |
| Resume review | `resume` | Four dimensions from `methodology.md`, 25 points each |
| Written test and interview | `quiz` / `mock` | The test only draws and reveals; the interview asks one question at a time and records answers |
| Company intel | `company` | Reads `companies.json` (20 entries); the process column stays blank rather than invented |
| Full hiring funnel | `apply` + `funnel` | Bookkeeping and conversion rates; no network, no simulated verdicts |

Three methods share `save` because all three produce the same thing — a Markdown file a person reads. One tool with format checks beats three thin wrappers, and acceptance is easier too: either the file is in `out/` or it is not.

### 1.5 Boundaries: five things it does not do

| Does not | Why |
|---|---|
| Act as a general assistant | It does job hunting and nothing else; other work it does badly and should not attempt |
| Search the web for companies | Inventing what it cannot find is the classic failure of that kind of tool. The bank stays empty for the user to fill |
| Make up data | Scores, gaps and resume notes need evidence in the source; without it, it says so |
| Run in the background | Closing the window stops the server. No account, no cloud, nothing watching you |
| Sync across devices | One Windows window, data on that machine. Take it with you by copying `runs/` |

### 1.6 The open questions from back then, now settled

| # | Question | Answer |
|---|---|---|
| 1 | Runtime choice | A hand-rolled loop; LangGraph rejected (§2.6) |
| 2 | Memory shape | Markdown and JSON files; no vector store (§2.6) |
| 3 | Delivery shape | Desktop window plus local `http.server`; Electron and React rejected |
| 4 | A web dashboard | No. The right column previews text artifacts; real charts were never built |
| 5 | Relation to Crafts-Island | Unrelated to the 2027 spring internship; shelved |

---

## Part II — Architecture

### 2.1 Positioning

The skill layer is an instruction file a host assistant reads: one `SKILL.md` plus rules, templates and examples. A person reads it and follows it.

The agent layer turns the same content into something that runs on its own: the model decides the flow, every step lands on a tool, the results land on disk. The difference is not the list of capabilities but three things — **it decides what to call next**, **every step is traced**, and **the text you read and the file on disk are the same artifact**.

### 2.2 Architecture at a glance

![Architecture](../architecture.svg)

Four blocks, top to bottom:

- **Window**: pywebview wrapping a single-page HTML (plain JS, no build)
- **Server**: `http.server` on 127.0.0.1 only, one thread per request
- **Loop**: `loop.py`, one question at a time, twelve steps at most
- **Workspace**: one directory per session — `inbox` / `work` / `out` / `data`

The page polls `/api/state` every 500ms. No SSE, no WebSocket: a turn is seven or eight steps, polling is enough, and it removes a whole layer of connection handling.

### 2.3 Layers: where the code lives

| Component | File | Responsibility |
|---|---|---|
| Loop | `loop.py` | Build context → ask the model → run tool_calls → feed results back |
| Budget | `budget.py` | Truncate one message, fold old turns, keep head and tail |
| Tools | `tools.py` | 16 schemas, 16 functions, one `REGISTRY` |
| Workspace | `workspace.py` | Four directories, `safe_in()` bounds check, `meta.json` |
| Server | `server.py` | 14 routes: run, stop, upload, history, settings |
| UI | `web/index.html` | One file, about 2600 lines |
| Model | `llm.py` | One POST, no retry, no swallowed errors |
| Window | `desktop.py` | Finds a free port, starts the server, points the window at it |
| Config | `config.py` | Reads and writes `.env`, without `python-dotenv` |

Everything is standard library except the window layer (pywebview).
### 2.4 One typical data flow

A real turn: the user pastes a posting into the "posting" field and attaches a resume.

```
User: check what I am missing for this role
  ↓ the UI writes the posting to inbox/JD.md, then starts a run
  ↓ read_file JD.md — read the source first, never guess requirements from a job title
  ↓ read_docs — see what else came in this time
  ↓ set_target — break it into 5 rubric rows, each with a why that quotes the posting
  ↓ read_file resume.md — PDF and Word too, when pypdf / python-docx are installed
  ↓ save(profile) — score each row 0-5, ids must match the rubric, evidence cites the resume
  ↓ gap — distance per row, sorted by impact × urgency
  ↓ save(report) — writes out/career-profile.md: current state / target / distance
  ↓ reply — hard gates first (degree, days per week, internship length), then the two to fix
```

The machine reads `out/profile.json` (scores and evidence); the person reads `out/career-profile.md` (the prose). Both sit in `out/`, so one never overwrites the other.

Every step, with arguments and results, lands in `trace.json` — including why the rubric was split that way.

### 2.5 From skill to agent

```
skill layer (today: SKILL.md instruction file)
   │  nine modules = candidates for tools
   │  methodology  = decision rules
   │  profile      = memory prototype
   ▼
ArmilGrid Agent (this project, built)
   │  tool layer: nine method blocks → 16 tools (projects / course / portfolio folded into save; resume drafting never built)
   │  kernel: a loop, a budget, a registry, a trace — no orchestration framework
   ▼
A career coach that can run one turn by itself (not a resident service)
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
| **Stage 1 · Foundation** | Agent skeleton | Loop + first tool + unified schema + artifacts on disk | ✅ |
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
│   ├── tools.py                  sixteen tools + schemas
│   ├── workspace.py              session workspace: inbox / work / out / data + bounds check
│   ├── server.py                 local server: sessions, uploads, runs, history
│   ├── evals.py / check.py       replay evals / self-check
│   ├── trace.py                  process + context into one file
│   └── web/index.html            the single-page UI
├── evals/cases/                  seven replay cases
├── skill/                        capability source: SKILL.md + rules + templates + examples
├── docs/agent/DESIGN.md          this document (capabilities + architecture)
└── data/ · runs/                 blank rubric and empty databases · one directory per session (data lives there)
```

#### 2.8.2 Data boundary: one workspace per session

Before this version the agent read the directory named by `ARMIL_DOCS`. That only works for one person: on another machine, or for another user, it opens to an empty directory and the model starts guessing `/home` and `/Users`. **That is not a missing feature — it is a data boundary set in the wrong place, leaving "what this machine looks like" for the model to guess.**

The structure now:

```text
runs/<timestamp>/
  inbox/      what the user uploaded — the only place the agent reads
  out/        artifacts
  data/       a copy of the rubric (target.json plus the question and company banks; direction presets are read-only and not copied)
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

Two small things follow: the history list shows a session title (the first user message compressed by `short_name`), and clicking one switches to that session.

**Replay renders by message, never by step.** Steps flatten all turns into one timeline, so replaying a multi-turn session shows "one question, two answers". Replay now rebuilds user / assistant / tool messages per turn, with each tool call carrying the arguments it was given. When the assistant talks and calls a tool in the same message, that text renders as a small "thinking out loud" line — otherwise "let me save this first" appears before the tool call and the final answer shows up above it.

**Answers have to be typeset.** The model writes markdown; plain `textContent` spills `**`, `#` and `|` at the reader, and a `save` call's arguments take a second `JSON.stringify` so `\n` prints as two characters and a 3000-character report becomes a wall. The page carries its own renderer of about a hundred lines (headings, lists, tables, code, quotes, inline code, bold), escaping `& < > "` before it builds anything and pulling in no CDN — the page has to open offline, and an external dependency would mean requiring a network.

#### 2.8.4 Direction data: derived results only, provenance travels with the numbers

Before this, the rubric had one source: a posting pasted by the user. Without one, the model listed six items under "industry consensus" — the `source` field allowed that wording, and in the UI it looked exactly like a rubric taken from the original text. **That is a credibility hole: a score that looks grounded is actually made up.**

The fix gives the no-posting case a checkable starting point instead of letting the model keep guessing:

| Decision | How | Why |
|---|---|---|
| Derived data only | `tools/build_roles.py` derives `data/roles.json` (12 technical directions, 77 KB) from a precomputed index of a ByteDance JD snapshot | The raw corpus is about 21 MB and the source package carries no licence; committing it would be both bulky and unclear on rights |
| Rules stored with the output | Language merging, need bands, stage mapping, item cap and sample floor all go into the `rules` field | Scores must be recomputable. Rules that live only in the script cannot be checked by whoever reads the data |
| Original text via links | At most 4 representative postings per direction, as titles and official links, no body text | Verifying the text means going to the source; the repository is not a second-hand reprint |
| Preset and posting are exclusive | Passing `preset` together with `posting` is rejected outright | Two sources writing one rubric makes it impossible to tell which `why` came from where |
| The panel states the source | `/api/goal` returns `source` and `preset`; the UI marks "reference" or "JD" | Reference and original must be distinguishable on screen, otherwise the label is worthless |
| Read-only, not copied | `roles.json` stays out of the per-session data copy | It is a reference library, not user data; copying 77 KB per session is pointless and leaves stale copies behind |

Three boundaries are written into the tool output and travel with every number: this is a ByteDance sample, not extrapolated to the industry; coverage is a mention rate, not headcount, offer probability or salary; the experienced board is what the role wants after 3-5 years, not the graduate bar.

Two known mismatches are recorded here rather than smoothed over: the corpus has a single "hardware, chip and embedded" direction, so embedded software and hardware cannot be separated (17 campus postings, 8 chip and 4 embedded, already flagged `low_sample`); and the six radar axes were defined for software roles, so they fit hardware roles poorly — changing the axes means changing the data structure, and was not done.

#### 2.8.5 Score bands: turning "every score needs a basis" into a check

`level` has always been an integer 0-5, but nowhere did the project say what separates a 3 from a 4. The check only asked whether it was an integer and whether the id matched the scale; an `evidence` of one character still landed on disk. **This is a subtler hole than missing data: the number looks precise while the standard behind it is empty, so the same material can land a point apart between runs.** The skill's methodology did have "level anchors", but only three of them (beginner / junior / intermediate), with no mapping to the six bands, and it said "the user's self-rating is the authoritative source", which contradicts the agent's "material only" rule.

The fix defines the bands first, then makes the code refuse writes that do not fit them:

| Decision | How | Why |
|---|---|---|
| Bands by evidence, not by fluency | The six bands say how far the material can prove: 0 no evidence / 1 followed along / 2 built it alone / 3 explains trade-offs / 4 handled real constraints / 5 set the standard | "Familiar with" and "expert" are self-rating words that cannot be checked; "built it alone in a course project" can |
| Three columns per band | Criterion, evidence that counts, counter-examples that do not, all in `data/levels.json` | Criteria alone still let two runs judge differently. Counter-examples pin the edges: a list of names stops at 2, a toy project does not rise to 4 for line count |
| One source of truth | Code, UI and the skill methodology all read this JSON rather than keeping their own copy | Three copies drift the moment one is edited |
| The check is the enforcement point | `_check_profile` requires at least 12 characters of `evidence` per item, otherwise it refuses and names the current band | A prompt is a convention the model may ignore; a write check simply does not write |
| The refusal offers a way out | It says "if the basis cannot carry this band, drop a band; do not keep the score and reword" | Told only that it failed, the model pads the wording and keeps the score |
| Only the criterion column enters system | Injected after a scale exists, without the evidence and counter-example columns | The full table is thousands of characters; sending it every turn is costly and eats the budget |
| Self-statements count but are marked | Something the user said explicitly can be a basis, marked as his own statement in `evidence` | Resolves the conflict with the skill's "self-rating first": a self-rating is usable, but must not pose as a fact from the material |
| 0 does not mean cannot | 0 means no evidence in the material, different from "not assessed"; a report must not write "cannot do it" | Rendering missing evidence as a verdict on ability misjudges the user |

Two UI changes follow: hovering a row in the goal panel shows the band name, its criterion and the quoted basis (a drawn card, not the native title, which waits a second and cannot be styled), and tabbing to the row triggers the same; a "score bands" button opens the full six-band table and the six rules. Each `gap` line changes from `我 2` to `我 2 独立做完`.

The bands are criteria defined by this project, never compared with real interview results. They fix the scoring standard for the same material, not a relation between score and pass rate; that line is in the README's known limitations.

#### 2.8.6 Open questions

- [x] Agent runtime (in-house lightweight; LangGraph rejected)
- [x] Memory shape (Markdown profile + JSON state first; no vector store yet)
- [x] Tech stack settled (§2.6)
- [x] Project-level acceptance (§2.9)
- [x] Data boundary (§2.8.2)
- [x] Application shape: carry on / configure in the UI / stop (§2.8.3)
- [x] Direction data source and licensing boundary (§2.8.4)
- [x] Anchors for the 0-5 levels (§2.8.5): six criteria plus a basis-length check that refuses before writing
- [ ] Whether to fold this into Crafts-Island as a "career growth islander" (unrelated to the 2027 spring internship; parked)

#### 2.8.7 Next steps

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
| 3 | Artifacts land on disk | `out/profile.json` holds a score and evidence per row; `out/career-profile.md` holds now / target / gap |
| 4 | Conclusions are stable | Same input twice, same number of gap items and the same ids (wording may move, conclusions may not) |
| 5 | Portable | On another machine, the three README commands bring it up |

Item 4 guards against "a different pile of advice every time", item 5 against "only runs on my machine".

Current progress (updated 2026-12-18):

| # | Item | Status | Evidence |
|---|---|:---:|---|
| 1 | Reads real material | ✅ | Session 121218: `read_docs({})` listed 1 file, only `resume.md` was read, no absolute path at all |
| 2 | Process is replayable | ✅ | One `trace.json` per session; "History" in the UI replays it |
| 3 | Artifacts land on disk | ✅ | `save(profile)` writes `out/profile.json`, `save(report)` writes `out/career-profile.md` with now / target / gap |
| 4 | Conclusions are stable | ✅ | The replay layer proves determinism (`eval --twice` compares bytes); on 2026-12-18, two real-model runs on the same input after the v0.32 tightening (sessions `20261218-153453` / `20261218-153523`) gave identical bands on all six items (R1=2, R2=0, R3=0, R4=1, R5=0, R6=0), the same radar and gap total 19; `check` prints "每项档位全同" (every band identical). The 12-17 pre-tightening pair had differed by one band on Team collaboration; the quote gate has not reproduced that difference |
| 5 | Portable | 🟡 | Structurally true (sessions carry their own inbox and data, no hard-coded absolute paths); the 2026-12-18 release build starts from a fresh unzip under an isolated user profile with no Python on PATH, but a physically separate machine has still not been tested |

Item 5 stays 🟡 because it needs another machine to count; an isolated user profile on the same machine rules out local development-state dependencies but is not a substitute. `python -m armilgrid check` now really compares the last two profiles band by band (one-band tolerance), and the 2026-12-18 pair was identical on every item; for "one real run" it looks for a session with artifacts under `runs/` — found, it ticks and names the session; not found, it says pending. It will not turn green just because it ran in CI.

**First real-model run, 2026-12-16**: `deepseek-v4.1-flash` through OpenCode Go, 6 steps and 14 tool calls to converge, `profile.json` passing validation first try, context budget firing 4 times (`17497 → 9784`).

That day exposed three problems, none of them logic bugs — all of them "leaving something the model does not know for it to guess":
it did not know where the profile was (spent six steps guessing paths), did not know the profile shape (saved the wrong shape three times), did not know the names of the six radar axes (invented its own). The fix was always the same — **write down, before it speaks, the things it will inevitably ask about**, in the system prompt or the tool description.

Sixteen tools, 115 unit tests and 7 replay cases all pass; `questions.json` holds 52 questions, `companies.json` has 20 companies with the process column blank, `roles.json` holds derived statistics for 12 directions, and `applications.json` is a template only. Where the data stops, the tool says what is missing instead of inventing it.

**Data boundary rebuilt the same day**: from "a directory named by an environment variable" to "one workspace per session" (§2.8.2).
Two measurements: with an empty inbox and the same question it **called no tools at all**, asking directly for a resume, a problem count and a job description;
given an 11-line resume it converged in four steps with no absolute path anywhere.
Six bounds tests were added (`tests/test_workspace.py`, covering `../..`, `/etc/passwd`, `C:/Windows` and a directory in the upload name), bringing the total to 44.

**PDF and Word added the same day**: `read_file` now reads PDF text (`pypdf`, optional) and Word (`python-docx`, optional), with Word tables flattened to `a | b | c` — resumes use tables heavily, and reading paragraphs alone reads half. The limit moved from "first 30 pages" to "stop at 80000 characters": page count is a bad proxy, a scanned page holds 0 characters while a text page holds tens of thousands, and a resume is one or two pages.
Three real runs (md resume / one-page PDF / table-formatted docx) all converged in 4–5 steps with three artifacts written. In the docx run (session `20261216-124313`) the model turned the table row "scraper, 600 lines of Python" into the evidence for R1 and "course project, 85" into the evidence for R6 — the tables were not lost, so the report held up. The suite grew to 49 tests.
