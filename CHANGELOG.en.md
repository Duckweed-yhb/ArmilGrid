# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.32.1] - 2026-12-18

Fixes the v0.32.0 release build crashing on start, and adds the post-tightening real-model two-run evidence.

### Fixed

- `ArmilGrid.spec` derives the project root from `SPECPATH`, passes it as `pathex`, and builds the entry script and `datas` paths from it. Running PyInstaller from the repository root previously searched only `tools\`, so `armilgrid` was left out of the bundle and the 0.32.0 exe failed with `No module named 'armilgrid.desktop'`. The rebuilt 0.32.1 opens normally from a fresh directory and from an isolated fresh user profile with no Python on PATH
- Rebuilt `ArmilGrid-0.32.1-win64.zip` and `dist\ArmilGrid\`; the broken 0.32.0 zip is no longer kept

### Verified

- On 2026-12-18, two real-model runs after the v0.32 tightening on the same `resume.md` and question (sessions `20261218-153453` / `20261218-153523`): identical bands on all six items (R1=2, R2=0, R3=0, R4=1, R5=0, R6=0), identical six-axis radar, gap total 19 in both; `python -m armilgrid check` reports both real-model items passed
- The "replaceable endpoint" wording is scoped to the evidence: the OpenAI-compatible protocol is configurable, and with a real model only OpenCode Go / `deepseek-v4.1-flash` has been tested

### Known limits

- "Two runs agree" means every band differs by at most one; this pair happened to be identical on every band, while the report prose still varies
- Portability was verified only as "fresh unzip + isolated user profile launches"; a physically separate machine has not been tested

## [0.32.0] - 2026-12-17

Two runs on the same material should reach the same conclusion. This version changes the three places that stopped it: band criteria written down, the radar derived instead of scored, and one source for the scale.

### Added

- A seventh band rule in `data/levels.json`: any band 1 or above must quote one line of the material in 「」; with nothing to quote, the item is band 0
- A quote gate on `save(profile)`: a band 1+ item with no quoted line is refused, the message says the way out is band 0, and nothing is written
- An `axes` mapping table in `data/levels.json`: six axis names with their match words; each requirement lands on the first axis it hits in table order
- `radar_from()`: the six axes are aggregated from bands (average within an axis, doubled to 0-10, clamped), written into `profile.json` as `radar` and `radar_note`
- `check.twice_check()`: compares the last two `out/profile.json` band by band with a one-band tolerance and names which item differs
- 18 cases in `tests/test_scoring.py`: the quote gate, mapping order, averaging and rounding, unrated items not dragging an axis down, model-supplied radar ignored, uncovered axes not drawn as zero, and the four comparison outcomes (within tolerance, beyond tolerance, single run, different scale)

### Changed

- `radar` is no longer filled by the model: `save` drops any supplied `radar` without an error and recomputes from bands; for profiles from before 0.32 the `radar` tool says to save once more
- `radar.md` renders an axis with no requirement as "not covered (no requirement in the scale maps here)" instead of an empty zero bar
- `set_target` makes `preset` and `requirements` mutually exclusive: supplying both is refused, with the reason that copying derived data by hand makes the two runs' scale names diverge ("大模型/LLM" becomes "大模型 / LLM")
- With `preset`, `set_target` copies `name` and `need` straight from `roles.json` instead of letting the model paraphrase them
- `check`'s "two runs agree" now really compares instead of always printing pending, with a one-band tolerance; on failure it adds "tighten the band rules first, don't raise the tolerance"
- Requirements that map to no axis are recorded in `radar_note` and named in the `save` reply, so they do not vanish from the radar silently
- Three prompt passages updated: the preset block, the radar line, the basis line
- Unit tests 122 → 140; still 8 replay cases, with the bases in cases 1, 2 and 8 changed to quote the material
- Widening the scale to 0-100 is rejected: it renames units at the same ratio, and the model only ever used 1/2/3 on a 0-10 radar, so widening would add false precision; the problem was an unwritten criterion, not a narrow scale

### Known limits

- "Two runs agree" means every band differs by at most one, not that reports are identical: the prose still varies
- The one-band tolerance came from a single two-run pair; at release time the tightened version had not been re-run against a real model (added in 0.32.1: all bands identical)

## [0.31.0] - 2026-12-17

`level` has always been an integer 0-5, but nowhere did the project say what separates a 3 from a 4, and an `evidence` of one character still landed on disk. The number looked precise while the standard behind it was empty. This version defines the bands and makes the write check refuse anything that does not fit them.

### Added

- `data/levels.json`: criteria, counting evidence and counter-examples for the six bands 0-5, plus six rules for placing a band. Bands are drawn by how far the material can prove — 0 no evidence / 1 followed along / 2 built it alone / 3 explains trade-offs / 4 handled real constraints / 5 set the standard
- A basis-length check on `save profile`: any item with `evidence` under 12 characters is refused, and the message names the current band, telling the model to drop a band rather than keep the score and reword the basis
- The `/api/levels` route and a "score bands" dialog: the full six-band table and six rules, with a sticky header and a scrollable body
- A hover card in the goal panel: which band the score is, its criterion, and the line of material behind it; a drawn card rather than the native title, also triggered by tabbing to the row
- `/api/goal` carries `evidence` on every row, so the card and the artifact pane read the same basis
- Seven tests and one replay case: library shape, band-name lookup, thin-basis refusal naming the band, writing once filled in, band names in `gap`, basis passthrough to the panel, the full `/api/levels` payload
- Two documentation screenshots: the score-band dialog and the goal-panel hover card

### Changed

- A compressed band table enters the system prompt once a rubric exists, carrying only the criterion column, not the evidence and counter-example columns
- `gap` output changes from `我 2 / 要 4` to `我 2 独立做完 / 要 4`
- The skill methodology's "level anchors" go from three bands to six, sourced from the same `levels.json` as the code; "the user's self-rating is the authoritative source" becomes "a self-statement counts but must be marked as such", matching the agent's material-only rule
- `workspace.ensure()` no longer copies `levels.json`, read-only like `roles.json`
- Route count 14 → 15; unit tests 115 → 122 and replay cases 7 → 8
- Eval fixtures now quote the material for their bases and follow the new bands: items the material says were never done move from 1 to 0

### Known limits

- The six bands are criteria defined by this project, never compared with real interview results; they fix the scoring standard for the same material, not a relation between score and pass rate

## [0.30.0] - 2026-12-17

The rubric had one source: a posting pasted by the user. Without one, the model listed six items under "industry consensus", and in the UI that looked exactly like a rubric taken from the original text — a score that appears grounded but is made up. This version gives the no-posting case a checkable starting point: offline JD statistics for 12 technical directions, and a reference rubric derived from them.

### Added

- `data/roles.json`: skill mention rates, experience signals, a senior-hiring comparison and a reference rubric for 12 technical directions, 77 KB. Derived from a snapshot of ByteDance's careers site (1,714 campus and 10,705 experienced postings); source, method, derivation rules and sample sizes are stored in the file
- `tools/build_roles.py`: the derivation script, pure Python, with fixed and recomputable rules — languages merged, need bands (≥75% gives 5, then 4/3/2/1), stage mapping, at most 6 items, `low_sample` below 30 postings
- The `jobs` tool (the 16th): no argument lists the directions; one argument returns the three boards, the reference rubric and up to 4 official links to representative postings; an unknown direction is refused rather than invented
- `set_target(preset=...)`: drafts a rubric from a direction when there is no posting, with `source` stating "preset · direction · ByteDance campus date · sample size · not the original posting"
- A direction selector in the new-task dialog: direction names with campus posting counts, and a note on common requirements and the snapshot date; disabled once a posting is pasted
- The `/api/roles` route: feeds the selector with names, counts, the top three hard skills and the sample flag only
- `/api/goal` returns `source` and `preset`, so the goal panel marks "reference" or "JD" and the two no longer look alike
- Eleven tests: library shape, read-only and not copied, preset drafting and its provenance, preset/posting exclusivity, the empty-rubric message, direction lookup and refusal, the panel source, the selector payload
- A seventh documentation screenshot: a task created from a direction preset, with the goal panel marking it as reference and stating the snapshot date and sample size; the two new-task shots retaken with the direction field

### Changed

- Tool count 15 → 16 and route count 13 → 14; README, design doc and architecture diagram updated
- `requirements` in `set_target` is now optional: with `preset` there is nothing to list; with neither, the tool states both ways out instead of raising a JSON parse error
- Passing `preset` together with `posting` is rejected — two sources must not write into one rubric
- `workspace.ensure()` no longer copies `roles.json`: it is a read-only reference library, and copying 77 KB per session is pointless and leaves stale copies
- The system prompt gains the direction-lookup and preset-drafting paths, and states that coverage is not headcount, offer probability or salary
- Unit tests 104 → 115

### Known limits

- The corpus has one "hardware, chip and embedded" direction, so embedded software and hardware cannot be separated; of 17 campus postings, 8 are chip and 4 embedded, flagged low-sample
- The six radar axes were defined for software roles and fit hardware roles poorly; changing them means changing the data structure and was not done here
- Only derived results are committed, not the raw corpus: about 21 MB of original text from a package with no licence; verifying the text goes through the official links
- The 0-5 levels still have no anchors, so the same material can land a point apart between runs; recorded as an open question in the design doc (addressed in 0.31.0)

## [0.29.2] - 2026-12-16

A session name occupies one line in the list and the sidebar heading; a long one is truncated and identifies nothing. This version keeps names short and names unnamed sessions by clause rather than by cutting a sentence in half.

### Added

- `workspace.short_name()`: take the first clause up to a punctuation mark and use it when it fits in 12 characters; only fall back to a hard cut with an ellipsis
- Five tests: short text unchanged, clause preferred, hard cut without punctuation, leading punctuation never yields an empty name, a long question compressed

### Changed

- All automatic naming goes through `short_name`: naming from the first question, the fallback for old sessions without `meta.json`, and the session list title, which previously cut at 24, 24 and 28 characters separately
- The task name cap drops from 60 to 20 characters, in the dialog and on the server; the field is labelled "the shorter the better" and the sample reads "Agent internship"
- "Here is my resume, tell me how far I am from an Agent internship" is now named "Here is my resume" instead of half a sentence and an ellipsis

## [0.29.1] - 2026-12-16

Interface copy rewritten. The first screen was a three-step parallel list under a slogan, which read as marketing rather than instructions, and the rail headings ("what you gave / what it wrote") are not names a product should use. This version follows empty-state practice: one line for the current state, one for the next action, two buttons.

### Changed

- First screen is now a heading, two sentences and one aside: "Start with a resume", where materials come from and where results land, plus what to do without a posting; the three-step list and the defensive "not invented from a popular role" line are gone
- First-screen buttons: "create a task / chat first" become "New task / Ask directly"
- Toolbar subtitle is now "Score a resume against a job posting, report gaps and a plan to close them", the same wording as the README opening
- Composer hint is now "Type a question, or describe what you want done"
- Rail headings: "Files · yours / Artifacts · its / Drafts · its working notes" become "Uploaded files / Generated artifacts / Working drafts"; the three sections of `ls` follow as "uploaded / drafts / artifacts"
- Empty states say where to go next: artifacts explain when they appear, files give the action, sessions read "No sessions yet"
- New-task dialog: fields are "Task name / Goal / Job posting", the note is two sentences, the primary button reads "Create"; the sample is generic rather than personal
- Goal-panel and settings notes drop the colloquial phrasing; "sidebar" is now the same word in the UI, the hints and the system prompt
- All six documentation screenshots retaken with the new copy

## [0.29.0] - 2026-12-16

Answers hugged the left half of the card with a blank strip on the right, and the right column could not be dismissed. This version centres the reading column, puts the measure under one rule, and gives the sidebar a switch.

### Added

- The right column collapses: "hide sidebar / show sidebar" in the toolbar, or `Ctrl+\`; collapsed, the reading area fills the window and the measure goes from 760 to 880px
- The state is remembered in the browser; `?panel=off` previews it without overwriting the choice
- A sixth documentation screenshot: wide reading with the sidebar collapsed

### Changed

- The reading column is centred: the measure comes from `#stream` padding instead of a separate 660px cap on `.final`; the composer aligns with it
- Body size up to 16px (sans 15, Kai 16.5, FangSong 16) at 1.75 line height; paragraph spacing 9 to 14px, list items 3 to 7px
- Heading scale rebuilt: 19 / 17 / 16 / 14.5, with 26px above
- Emphasis under a serif body switches to sans: Song has no real bold, and the synthesised one smudges at 16px
- Tables and code blocks up one notch (14 / 13px) with roomier cell padding
- The first-screen measure moves from `40ch` to `33em`: a CJK `ch` is half a character wide, so lines broke mid-phrase
- The question bubble goes 14 to 15px; the first-screen title 15.5 to 18px with balanced wrapping
- All six documentation screenshots re-taken with the new layout

## [0.28.0] - 2026-12-16

All six themes were opaque surfaces stacked on opaque surfaces, separated by borders alone. This version moves to translucent materials: a wallpaper supplies colour, the toolbar and sidebar let it through, the reading column stays thick, and overlays blur what is actually behind them.

### Added

- Three glass materials: thin for the toolbar, regular for the sidebar and overlays, thick for the reading card and inputs; the split exists so text stays legible
- A wallpaper layer: three soft radial gradients tinted per theme, fixed while the page scrolls; graphite uses greys only
- The reading column becomes a raised card: 14px radius, an inset from the window edge, a top highlight and a drop shadow, distinct from the translucent sidebar
- `backdrop-filter` on the modal scrim, session drawer, theme panel and New menu (24-30px, 180% saturation)
- Environments without `backdrop-filter` fall back to opaque surfaces: the glass is absent, not broken

### Changed

- Radii up one notch: 12 / 9 / 6, sheets 16
- The toolbar and sidebar take the translucent material without the blur: behind them is a smooth gradient, so blurring it does nothing, and a filtered parent clips popovers into its own strip
- Theme and font switches disable transitions for the swap, so the page snaps instead of smearing
- Three hardcoded light colours (pressed state, placeholder, tab hover border) now use theme variables and no longer glow white in dark themes
- The fold mask fades from transparent instead of white, removing a white band in dark themes
- All five documentation screenshots re-taken with the new materials

## [0.27.0] - 2026-12-16

The window had one typeface: Segoe and YaHei. Legible, but reading a report or a resume critique in it felt like reading a control panel, not a document. This version pulls type out into a few variables, ships four choices, and makes Song the default.

### Added

- Four typefaces: sans, Song, Kai, FangSong, switched at the bottom of the theme panel; each button is drawn in its own face, so the difference shows before you commit
- The choice is remembered in the browser; `?font=song|kai|fang|sans` previews one without overwriting it

### Changed

- Body type now comes from `--font-body`, `--font-size` and `--line-body`; Song is 15px/1.8, Kai 15.5px/1.78, FangSong 15px/1.82, each a notch above YaHei because serif strokes are thin
- The markdown the model writes, and the empty first screen, follow those variables instead of a hardcoded 14px
- The name, goal and posting fields follow body type; URL and key in settings stay monospace
- All five documentation screenshots re-taken with the new default

## [0.26.0] - 2026-12-16

The app installs empty, yet the first screen was a single input box: a new user had no idea what to bring first. This version turns the entry into three steps and lets you paste a posting when you create a task, so the scale quotes real text instead of whatever a "popular role" happens to require.

### Added

- **Paste a posting when creating a task**: third field in the sheet; the text lands in `inbox/JD.md` first. `set_target` takes an optional `posting` with title, company, city, job type, id, duties and requirements; a posting without duties or requirements is rejected
- **The panel shows where the scale came from**: one line under the role with company, city and job type; hover gives the duty and requirement counts
- **Hard gates stay out of the scale**: degree, days per week and internship length go into the hard-conditions section of the gap report instead of taking one of the 2-6 slots
- **Three-step first screen**: state your baseline, pick one posting, see the gap, with a task button and a chat button

### Changed

- With an empty scale the system checks `inbox/JD.md` first: quote it if present, ask for a role only when it is not
- Tests 96 to 99: the posting lands on disk, `set_target` accepts and rejects postings, the panel returns a summary only
- **README reorganised around structure, trade-offs and limits**: new "How it is built" (one data-flow diagram plus three notes) and "Limits" (five things it will not do); "Why so few parameters" becomes "Three places it does not improvise"

### Docs

- Chinese and English README gain a "Starting from one posting" section and `05-jd.png`

## [0.25.0] - 2026-12-16

The flow broke here: it could pick a role, score it and hand over a project, but nothing read the resume itself, and there was nowhere to practise saying the answers out loud. This version closes the second half of that line and takes the tool count from thirteen to fifteen.

### Added

- **`resume`**: project evidence, role fit, structure and wording at 25 each. Every item carries a quote, the problem and a rewrite; the quote, with whitespace stripped, must exist in the resume file or the call is rejected. **The tool adds the total; a total the model reports itself is ignored**, so scores cannot inflate on their own
- **`mock`**: `start` draws questions, `answer` records your words, `wrap` closes. Wrapping before every question is answered is rejected, and so is a report under 70 characters per question. Closing writes the report to `out/interview-<time>.md` and one row to `interviews.json` beside the install, so the average survives across sessions
- **`paths.interviews_file()`**: where the interview log lives, next to `applications.json`
- **`tests/test_interview.py`**: 10 cases covering the four rejections — quote not in the file, total changed by the model, closing early, report too short

### Changed

- **System prompt goes to fifteen tools**: both new tools get their own line, plus two hard requirements — quotes verbatim from the resume, and no invented answers when the user cannot answer
- **The Skill layer matches the tools**: resume review goes from six dimensions at 0–10 to four at 25 each, and the mock interview gains recording, length scaled to question count, and one log row
- **README in both languages**: a new "Resume, questions, interview" section, two new tool rows, and five steps instead of four

### Tests

- 96, all passing

## [0.24.2] - 2026-12-16

The README read like a design document: a metaphor up top, a paragraph defending each decision below, and 13 topics where half were synonyms. This version cuts the document and the storefront down to something you can finish, and replaces three list-of-three sentences in the UI with plain statements.

### Changed

- **README rewritten in both languages**: 397 lines to 343, dropping the self-defence and keeping the numbers you can check (52 questions, 20 companies, five steps, a gap of 15)
- **Repository description is now one factual sentence**: a Windows desktop app that turns a target role into a capability scale and closes the gap with one real project
- **Topics cut from 13 to 5**: `ai-agent`, `career`, `desktop-app`, `python`, `pywebview`
- **Three strings in the UI**: the top-bar subtitle, the conversation line in the new menu, the first-screen empty state
- **Directory tree corrected**: test count 64 to 86, plus the session's `work/` and `meta.json`

### Tests

- 86, all passing

## [0.24.1] - 2026-12-16

That settings screen used to say "fill in the base URL, key and model name", but OpenCode Go, DeepSeek official and a local Ollama all differ in address and session header, and getting one wrong earned a bare 400. The default context budget was also stuck at 24000 — a number chosen for small windows, which on a 128k model folds history away early, and the user sees "it forgot what I told it".

### Changed

- **Context budget default 24000 → 65536**, accepted range 4000 to 2000000; out of range is rejected with the range stated, instead of letting a slipped seven-digit number hit the provider as a 400
- **The per-result cap follows the budget**: an eighth of it, at least 3800 characters. A 64k window has no reason to squeeze a tool result into 3800 characters, only for the model to read the same resume again
- **Settings now spell out the three common setups**: OpenCode Go's `https://opencode.ai/inference/go/v1` with `x-opencode-session`, DeepSeek official's `https://api.deepseek.com/v1`, local Ollama's `http://127.0.0.1:11434/v1`, each with a model-name example
- **The budget field states its range and what it means**: match the window; too low folds history away, too high is truncated upstream
- **The real path of `.env` is shown at the bottom of the panel**: next to the exe once packaged, where "the project root" no longer holds

### Fixed

- Saving settings filled the form twice; the second pass wiped the key just typed, so you could not tell whether the save worked

### Tests

- 86 (three added: defaults, clamping out-of-range, garbage falling back)

## [0.24.0] - 2026-12-16

Until now the application log had to be written by hand. `funnel` read it and computed the ratios, but none of the tools could add a row — say "I applied to ByteDance, note it down" and the model could only answer "go edit applications.json yourself". This release adds that tool, and moves the log out of the sessions on the way.

### Added

- **`apply(company, role, status?, date?, note?)`**: records one application. `status` is one of five values, an empty date means today, and something like "Dec 16" is rejected with an explanation of the expected shape
- **Same company plus same role updates the row instead of adding one**: an application is one thing progressing, and a duplicate counts the conversion twice
- **`tools/check_commits.py`**: validates commit messages against Conventional Commits; CI gains a `Commit message` step
- **A "Commit messages" section in CONTRIBUTING**: the type table, which scope names to use, four examples

### Changed

- **The application log is no longer copied into each session.** A rubric is "what this role wants", so one per session makes sense — apply to two directions and the two scales do not interfere. The log records "what I have already applied to"; open another session and it is the same fact. It now sits in one `applications.json` next to the install (the repository root when running from source), and `data/applications.json` is only the template
- **Records in older sessions are not lost**: while the shared file does not exist, `funnel` and `apply` read the old copy inside the session first, and carry it over on the first write
- **Writes take a lock**: under the UI several sessions may record at once; they now write one at a time instead of overwriting each other
- **`funnel`'s empty state changed its wording**: from "add one yourself" to "tell me when you apply and I will record it with apply"
- The tool list in the system prompt gains `apply`; tests go from 77 to 83

## [0.23.0] - 2026-12-16

It has something to look up the moment you install it. The previous builds handed over a shell: `quiz` said the question bank was empty, `company` said the company database was empty, `funnel` said there were no applications yet — three tools waiting to be fed, and the user had no idea what to feed them.

### Added

- **Question bank `data/questions.json`**: 52 questions — Python 12, Agent 14, LLM 10, algorithms 8, CS basics 8; 42 conceptual, 10 coding; difficulty 1 through 4. **Every one carries a reference answer** — a question bank without answers just makes the model improvise, which is the one thing this project refuses to do. All generic, no company names attached
- **Company database `data/companies.json`**: 20 companies that actually build LLM / agent products, with city and public product lines. **`process` is blank across the board**: hiring stages shift with the year and the team, no stable public version exists, and a plausible invention is worse than a blank
- **README screenshots**: four under `docs/screenshots/` — task view, conversation view, session list, the + New menu. The session in them was really run; the person on that resume is fictional
- Four tests watching the three files: question-bank shape and unique ids, company fields, `applications.json` empty out of the box, and the three tools running against the real data

### Changed

- **`company()` falls back on an empty `process`**: it used to print an empty "Stages:" line; now it says "not recorded (check the company's careers page before applying)"
- **`save()` returns a relative path**: it used to return an absolute one, so tool results leaked paths like `E:\Users\...` — the local username, and nothing useful to the reader. Now it answers "written to out/xxx (N chars)"
- **`applications.json` still ships empty**: pre-filling a few fake applications turns `funnel`'s conversion rate into a nice-looking lie. Empty, it states the field format and you fill it in

## [0.22.0] - 2026-12-16

There used to be one kind of session. Opening one meant you had a job to get done, so if you asked in passing "what should I learn first in Python", it answered "I still can't set a scale, send me the role and your materials". The person asking a question and the person doing a job were treated as the same person.

### Added

- **Two kinds of session**: pick 对话 (conversation) or 工作任务 (task) when creating one. A conversation answers what you ask and ends there; a task has a name and a goal, and the artifacts in `out/` are its progress
- **`meta.json`**: each session records `kind` (chat / task), `title`, `goal`, `created`. Sessions from before this file existed fall back to task, with the first question's opening 24 characters as the title — an upgrade should not blank out history
- **`Workspace.save_meta()` / `meta()`**: writes only the fields passed in
- **`CHAT_SYSTEM`**: conversations get their own opening. The old one was "you are an analyzer, set the scale, score, compute the gap", which is not a conversation
- **「＋ 新建」 menu and new-task sheet**: name required, goal optional

### Changed

- **`new_messages` branches on kind**: conversations use `CHAT_SYSTEM` and do not inject the role scale — being asked how to learn Python while the system pushes you to define a role is interference
- **`list_runs` no longer skips directories without `trace.json`**. A newly created empty session used to be invisible in the drawer, so it looked like creation had failed
- **The UI hides by `body[data-kind]`**: in a conversation the right rail keeps only files and artifacts; the goal and draft panels are gone
- 73 tests (3 new: kind and goal persisted, an old session falls back to task and takes its first question as the title, the conversation system prompt contains no scale)


## [0.21.0] - 2026-12-16

So that someone else can install it. The previous build opened a window on double-click, but what shipped inside was the developer's own setup: `.env` pointed at a local archive directory, `data/target.json` was pre-filled with the six requirements from his own three job descriptions, and `dist/` carried his API key. Installed on another machine, it would seed from a path that does not exist and score people against someone else's role.

### Added

- **`set_target(role, requirements)`**: the role scale now comes from the person using it. 2-6 requirements, 1-5 each; `stage` is limited to 项目 / 笔试 / 面试 (the UI groups by it). A `save(profile)` is refused while the scale is blank — with no reference, the score means nothing
- **`rm(path)`**: deletes drafts (or empty draft directories) under `work/`. `inbox/` and `out/` are refused — your originals and shipped artifacts do not go through it
- **`--docs <dir>`**: for copying a batch of local material in first, written out explicitly
- **`evals/fixtures/target.json`**: replay cases need a fixed six. `_prepare()` overlays it into the sandbox, so product defaults and the acceptance baseline no longer share a file

### Changed

- **`data/target.json` is a blank skeleton**. Installing now means "no role set yet", not "someone else's role"
- **`ARMIL_DOCS` removed** (plus its `.env.example` block, `Config.docs_root`, and the startup seed). That was a developer path, not a product setting
- **System prompt rewritten up front**: who this is for, then "if you don't know their role, ask". A blank scale yields "ask, then set" rather than an empty table — otherwise it scores against nothing and every row comes out as a gap
- **Goal panel empty state**: shows "还没定岗位" with a one-line prompt instead of an empty table
- **`set_target` tool card**: the raw requirements JSON used to spill into the transcript like noise; now one line each (`R1 · Python 工程能力 · 要 4 · 项目`)
- **`dist/ArmilGrid/.env` deleted**: the build carries no key. First run asks for one
- Both READMEs list the two new tools (ten → twelve); DESIGN directory tree synced; DESIGN §3.7 went from "the author's Python progress" to "who this is for, and that it ships without personal data"
- Four tests: scale shape validation, profile only after a scale exists, a warning when a new scale orphans old scores, and `rm` staying inside `work/`

### Verified

A live run: "I want an Agent application dev internship, spring 2027, set up the requirements first" → one `set_target` step, four rows tagged 项目, one 笔试, one 面试, with a note that this is industry consensus and a real JD would re-weight it. It never guessed who the user was, and never said "according to your archive".

## [0.20.0] - 2026-12-16

Now it can actually do things. Before, it could only read what you uploaded and `save` finished artifacts into `out/` — with nowhere to put a draft, any multi-file task was out of reach.

### Added

- **`work/` draft area**: one more layer per session. The model creates its own subdirectories, writes intermediate files, and overwrites to revise
- **`write_file(path, content)`**: creates parent dirs; refuses drive letters, absolute paths, `../`, and suffix-less names (usually a directory passed as a file)
- **`ls(path?)`**: three-way overview — what you gave, what it wrote, what it shipped. Skipping this look before acting was an early habit of its
- **`read_file` reads back its own drafts**: drafts are not filtered by suffix, so `.html` and `.py` come back fine; your uploads still go through format-specific readers
- **"Drafts" section in the sidebar**: small solid-border pills, click to view; the workspace header gains `· N drafts`
- `GET /api/file?where=work`, bounded by `Workspace.draft()`
- `Workspace.write_draft()` / `drafts()` / `safe_in()`: bounds logic factored into one function shared by inbox and work

### Changed

- The workspace section of the system prompt was rewritten: what each of the three areas is for, artifacts go through `save`, drafts stay in `work`. Existing drafts are listed in the system prompt so a later turn does not need an extra `ls`
- "Eight tools" → "ten tools" across both READMEs and DESIGN.md
- Three tests: subdirectory + overwrite + read-back, refusing escapes and writes into out, and ls covering all three areas

### Measured

A real model, one run: `ls` → read two documents → `write_file('plan/week1.md')` and `write_file('samples/hello.html')` → `ls('plan')` and `ls('samples')` to confirm. It decided by itself that "save has no weekly-plan target, so these stay in work" — that boundary is not in any tool description; it came from the prompt line about artifacts going through `save`.

## [0.19.0] - 2026-12-16

Ships as a Windows app. Until now the only way in was `start.bat` opening a browser, address bar and tab strip and bookmarks bar included — which reads as a web page, not as software.

### Added

- **Desktop window**: `armilgrid/desktop.py` opens a 1360×900 pywebview window pointed at the local server, no address bar. Closing it stops the server and releases the port
- **Finds its own port**: tries 40 upward from 8770. Opening a second copy should not surface Errno 10048
- **`ArmilGrid.spec`**: PyInstaller config, output `dist/ArmilGrid/ArmilGrid.exe`. Folder rather than one-file: pywebview loads .NET via pythonnet, and a one-file build unpacks on every launch — tens of seconds of cold start
- **`armilgrid/paths.py`**: "where things live" pulled out of each module. Packaged, it prefers the exe's own directory (portable) and falls back to `%APPDATA%\ArmilGrid` when unwritable; from source it stays at the repo root, unchanged
- **First launch writes `.env`** from the bundled `.env.example`, so only the key has to be pasted
- `python -m armilgrid app` subcommand

### Changed

- `server.serve()` split into `make_server()`: the window mode needs the httpd object to `shutdown()` and `server_close()` on exit
- `workspace.py` / `server.py` resolve templates and the runs directory separately: templates are read-only resources (unpacked beside the exe), runs are writable data
- `requirements.txt` no longer claims zero dependencies: pypdf, python-docx, pywebview, pyinstaller, all optional
- Four tests: the port really is free, an occupied one is skipped, the server answers and releases the port, and unpackaged paths still point at the repo

## [0.18.0] - 2026-12-16

The "session" is now shown as what it always was: a workspace. One run, one directory holding your files, its artifacts and the whole conversation — but the UI only ever exposed it as two small headings, and uploading meant aiming at a narrow strip.

### Added

- **Attach from the input box**: a paperclip left of the textarea; pick files and they land in the workspace. The whole chat pane also accepts dropped files, not just the sidebar
- **It says so**: after files land, a line appears in the conversation — "put into the workspace: resume.md" — otherwise there is no feedback
- **Workspace header**: file count and artifact count for this run, top right of the sidebar
- **Remove a file**: hovering a row reveals ×, confirming deletes it from the inbox, so a wrong upload stops being read as your material next turn
- `DELETE /api/upload?session=&name=`, backed by `Workspace.remove_inbox`, which reuses `safe()` — `../` and absolute paths are refused
- Two tests: removal only touches the named file; escaping paths all return `False`

### Changed

- "New session" → "New workspace", "History" → "Workspaces", "Materials" → "Files". Same thing, the user's word for it
- Empty state and input placeholder reworded to match

## [0.17.0] - 2026-12-16

Six themes, switchable at the top right. There used to be one palette: if it did not suit you, there was no way out. Every colour is a variable now, so a theme is just a different set of values.

### Added

- **Six palettes**: paper (cool grey + indigo, default), ink (near-black neutral + pale blue), dusk (deep blue + bright blue), moss (pale green + deep green), clay (sand + terracotta), graphite (grey scale, no hue at all)
- **A picker**: "theme" at the top right, each row carrying a two-tone chip (page + accent) with a check on the current one. The choice goes into `localStorage` and is what you get next time
- **`?theme=ink` as a preview**: affects this visit only, never overwrites the saved choice
- **Paint before first render**: a few lines in `<head>` read localStorage first, so a dark theme does not flash white on the way in
- Dark themes set `color-scheme: dark`, so scrollbars and form controls follow

### Changed

- **The last hard-coded colours became variables**: the empty stretch of a progress bar, the chevron, scrollbars, selection, the scrim, the label on a dark button, the darker step on hover. Those were literal values and would have shown as white patches on a dark theme
- `font-weight: 640` → `600` everywhere: Segoe UI is not variable, so 640 went through synthetic bolding and blurred the edges

## [0.16.0] - 2026-12-16

The whole look was replaced: warm cream, brown and serif everywhere gave way to a cool grey page, near-black type and a single indigo accent. The structure is unchanged.

### Changed

- **New palette**: page `#f7f4ed` → `#fbfbfc`, text `#201c18` → `#17171b`, accent `#7a5638` (brown) → `#3f4cd8` (indigo). Brown is now only "danger" (`#c8382c`) and no longer doubles as the primary colour
- **Serif removed**: body copy, buttons, the settings sheet and markdown headings were all Songti / Georgia. Everything is system sans now; headings hold their weight with `-.01em` tracking instead of the typeface
- **The question is a bubble, the answer is body text**: before, both sides were long runs of text and you could not find your own question. The question is now a small white outlined bubble sized to its content, with the answer below as plain text
- **The right rail is a white panel**: it used to share the page background with only a rule between; it is `--card` with a 1px left border now, reading as a tool panel
- **Buttons are near-black**: send, save and stop drop the brown fill for near-black on white (stop stays red); press `scale(.96)` is kept
- **The collapse chevron is a CSS triangle**: the old `▾` character rendered as a dot at 11px in some fonts. Border-drawn triangle now, rotation unchanged
- **A mark**: a 2×2 square left of the title, echoing "Grid"

### Fixed

- **"No artifacts yet" rendered as a pill**: the empty state was built as a `span` and got caught by the `#tabs span` pill styles. It is a `div` now
- Three unreferenced tokens removed (`--accent-dark`, `--shadow-card`, one duplicated comment)

## [0.15.0] - 2026-12-16

The right rail gained a collapsible **Goal** block: what the role asks for, where this round scored you, which item to fix now, and which stage of the loop you are closest to.

### Added

- **Goal panel at the top of the right rail**: `GET /api/goal?session=` merges the requirements in `data/target.json` with the levels in `out/profile.json`. One line per item: id, name, a five-cell bar, `mine/need`. Filled is what you have, tinted is what is missing, and the empty right end means the role never asked for that much
- **The two numbers never impersonate each other**: `need` is the role's bar, `mine` only ever comes from `profile.json`. No `profile.json` means requirements only, level cells left blank and `assessed: false` — a zero is never passed off as "assessed, you know nothing"
- **Aggregated by stage of the loop**: `target.json` gained a `stage` field (project / written test). The panel groups project items and written-test items separately, each with its own remaining gap. The current stage is the one owning the largest gap; that row is bolded and labelled "now"
- A session's `target.json` is a snapshot taken when the session was created, so older sessions have no `stage`; it is filled in by id from the repository copy without touching the session's own `need`

### Tests

Three added (blank without a profile, gaps and focus with one, an error rather than a score of zero when there is no session), 58 total.

## [0.14.2] - 2026-12-16

The interface was rebuilt against the criteria in `07-界面与UI设计` (`better-ui`, `better-typography`). This changes how it looks, not what it does.

### Changed

- **One token set replaces scattered values**: page, card, two text levels, two divider weights and the press scale are variables now; radii come in three steps (12 / 9 / 6) and nested surfaces follow "outer radius = inner radius + padding" instead of 3px everywhere
- **Cards use shadows for edges, dividers stay borders**: the answer card, saved-text card and settings sheet take a three-layer transparent shadow (1px ring, lift, ambient); dividers are untouched — those are structure, not depth
- **Interactions respond**: press `scale(.96)`, hover darkens, all 150ms `cubic-bezier(.2,0,0,1)` and property-scoped; the header buttons became pills with a soft hover fill rather than an underline (an underline appearing shifts the text)
- **Focus is a ring now**: it used to be `outline: none` plus a border colour change, which leaves keyboard users without a visible focus. Border plus a 3px tinted ring, with a global `:focus-visible`
- **Line length is capped**: answer cards top out at 660px. A 960px line of Chinese runs past seventy characters and the eye loses its place
- **Right column 440px, tables repack to the container**: five columns in a narrow rail used to be cut off; they now distribute at 100% width, headers stay on one line, the first column has a minimum width
- Empty states became a lead line plus a sentence, instead of one grey line in the corner
- Scrollbars are thin and rounded; under `prefers-reduced-motion` motion drops to 1ms

## [0.14.1] - 2026-12-16

### Fixed

- **The model's markdown is rendered now, instead of shown as source**. The UI used `textContent` everywhere, so `**R2**`, `## Candidate projects` and `| item | need |` appeared as literal characters; a `save` call's arguments were `JSON.stringify`-ed whole, printing `\n` as two characters and turning a 3000-character report into a wall. Answers, the artifact preview (`.md`) and long tool arguments each go through a renderer now: headings, lists, ordered lists, tables, code blocks, quotes, inline code, bold, rules
- Tool arguments are split in two: short fields (`target`, `path`) stay a one-line JSON, long text (`content`) gets its own card, folded past 240px with an "expand all" link
- The small "thinking out loud" line is rendered too — otherwise a stray `**` sits in the prose and looks like the renderer broke
- Right column 380px → 400px; wide tables in an artifact scroll sideways instead of being cut off

The renderer is about a hundred lines in `web/index.html` (`md()`), with no CDN: the page has to open offline, so an external dependency would mean requiring a network. Input is escaped (`& < > "`) before anything is built, so angle brackets in model output never become tags.

## [0.14.0] - 2026-12-16

### Added

- **A session can carry the conversation forward**: `server.start_run` reads the previous messages out of `runs/<session>/trace.json` and hands them to `loop.run`, replacing only the first system message (it lists the files in the inbox, which may have changed). Before this the UI looked like a conversation while every turn started from nothing. Measured over two turns: the first found a gap of 15, and asked only "so what do I fix first" it did not re-read the resume and went straight to projects for that gap
- **Settings in the UI**: `GET /api/config` returns the current configuration (the key only as first six and last four characters), `POST /api/config` writes `.env` and updates `os.environ` immediately, no restart. `config.save_env()` keeps comments and other keys; an empty value means "leave this alone" so one save cannot wipe the key
- **Stop**: `POST /api/stop` sets a `threading.Event` for that run; `loop.run(should_stop=...)` checks it at the top of each step and still calls `trace.save` before returning, so finished steps stay. A request already in flight cannot be interrupted — up to one model call of delay
- The history list shows a session title — the first user message, instead of only a timestamp
- Clicking a session in history switches to it (and `localStorage` follows), so you can continue there; old single-file traces are view-only
- `?panel=setup` opens settings directly

### Changed

- **Replay renders by message, not by step**: steps flatten every turn into one timeline, so replaying a multi-turn session showed "one question, two answers". It now rebuilds user / assistant / tool messages per turn, with each tool call carrying the arguments it was given
- When the assistant talks and calls a tool in the same message, that text renders as a small "thinking out loud" line rather than a full answer box — otherwise the final answer appears before the tool call
- On return, the view parks on the last question rather than scrolling to the very top or bottom
- README gains "Carrying on the conversation" and "Settings and stopping"

## [0.13.0] - 2026-12-16

### Added

- **Optional Word resume support**: with `pip install python-docx`, `read_file` reads `.docx` directly. The check lives in `workspace.has_docx()`; without the library, `.docx` never enters `files()`
- **Word tables flattened to `a | b | c`**: resumes lay out projects as table rows, and reading paragraphs alone reads half the document. Consecutive blank lines collapse into one

### Changed

- The "is it installed" check for PDF and Word is now one `_installed(module)` helper instead of two copies
- `workspace.readable_suffixes()` builds the suffix list dynamically, so `.pdf` / `.docx` appear only when the library is there
- `read_docs` shows `Word` for `.docx`, the same way it shows `PDF` — no line counting, which would require parsing

### Fixed

- **PDF limit changed from "first 30 pages" to "stop at a character budget"**: `PDF_MAX_CHARS = 80000`, with 200 pages only as a hard stop. Page count is a bad proxy — a scanned page has 0 characters, a text page tens of thousands, and a resume is one or two pages, so 30 pages constrains nothing for a resume while cutting a long document at an arbitrary point. The message now reads "extracted the first N pages (character budget reached)"

## [0.12.0] - 2026-12-16

### Added

- **Optional PDF resume support**: with `pip install pypdf`, `read_file` reads PDF text directly, up to 80000 characters. The check is centralised in `workspace.has_pdf()` — without the library `.pdf` never enters `files()`, and asking for one returns "this machine has no pypdf; install it and this will work"
- Scanned PDFs (no text layer) say "cannot read; needs OCR" instead of returning an empty string

### Changed

- `read_docs` shows `PDF` rather than a line count (counting lines means parsing, which is too expensive for a directory listing)
- Text pagination is extracted into `_paginate` so text and PDF share one offset/limit path

### Fixed

- **A bad tool argument used to kill the whole run**: the model passed `action` to the zero-argument `gap()`, `fn(**args)` raised `TypeError`, the loop died and the UI went blank. A `TypeError` now becomes a tool message — "does not accept these arguments (got: xxx)" — and other exceptions are caught the same way. A wrong argument is a message the model should be corrected by, not a reason for the process to crash
- **Gap results were only spoken, never written**: the artifact pane stayed empty and the user had to scroll the transcript. The system prompt now says: after stating gaps, call `save(target="report")`

## [0.11.0] - 2026-12-16

### Changed

- **The data boundary is rebuilt**: instead of reading a directory from `ARMIL_DOCS`, it is one workspace per session (`armilgrid/workspace.py`). `runs/<timestamp>/` holds four things: `inbox` (what the user uploaded), `out` (artifacts), `data` (a copy of the rubric), `trace.json`. The old design only worked for one person — on another machine it opened to an empty directory and the model started guessing `/home`
- `read_docs` / `read_file` paths are now **relative to inbox**, and `path` is optional. No drive letter appears in any model-visible argument
- The workspace is attached through a `ContextVar`, so concurrent sessions in the UI cannot cross-contaminate
- The role rubric is written straight into the system prompt (six ids, names, target scores) instead of being pointed at by path. Pointed at a path, the model tried to `read_file` something it could not reach and then answered "I cannot access the rubric"

### Added

- `Workspace.safe()`: `../..`, `/etc/passwd`, `C:/Windows` all return `None`; an upload name carrying directories is reduced to a bare filename
- Materials panel in the right pane: click to upload or drag files in, with names and sizes; "new session" starts clean; the session id goes into `localStorage` and survives a refresh
- `POST /api/session`, `POST /api/upload`, `GET /api/session`
- With an empty inbox the system prompt requires asking the user for materials instead of calling read tools on nothing (`test_empty_inbox_makes_agent_ask` holds this)
- `tests/test_workspace.py`: six bounds tests

### Fixed

- A code block in the README had been written into a tab character and rendered broken

## [0.10.0] - 2026-12-16

### Added

- **Local UI** (`armilgrid/server.py` + `armilgrid/web/index.html`): standard-library `http.server` plus one plain-JS file — no framework, no bundler. Tool calls on the left, artifacts on the right. `start.bat` launches it
- **Context budget** (`armilgrid/budget.py`): truncate single results, fold oldest-first past the budget, never fold `system` or the first user message. Measured `3261 → 2195` in a real run
- **Session resume**: one JSON per run holding both `steps` (process) and `messages` (context). `--resume runs/x/trace.json "keep going"` continues the conversation; "History" in the UI replays any run
- **Replay evals** (`evals/cases/` + `armilgrid/evals.py`): five fixed tasks with recorded model replies, no key or network needed. `python -m armilgrid eval`, `--twice` compares artifacts byte for byte
- **Self-check** (`armilgrid/check.py`): `python -m armilgrid check` ticks offline items and prints "pending" for anything needing a real model
- `loop.run` accepts an injected `model` and `messages`; `tools.set_root` gives evals an isolated sandbox

### Changed

- `Trace.save` writes `{steps, messages}` instead of an array; `trace.load` still reads the old shape
- `server.start_run` takes an `out_dir`, so tests stop writing traces into the repository root
- CI runs `eval` and `check`
- The test suite starts from 29 tests and uses a real `Config` instead of a `Mock`, so adding a config key does not require touching tests

## [0.8.0] - 2026-11-19

### Changed

- Repository renamed to **ArmilGrid**, previously `career-os-agent`; the skill id `career-os` becomes `armilgrid`
- Command prefix `/CareerOS` becomes `/armil` (`/armil init`, `/armil generate course`, ...)
- Old names replaced across both languages, badges and examples; historical entries left untouched
## [Unreleased]

### Changed

- New `docs/ROADMAP.md` / `ROADMAP.en.md`: a survey of comparable projects (career-ops, Resume-Matcher, Reactive Resume, JSON Resume, JobSpy) turned into next steps, priorities and exit conditions; README gains a pointer
- `preview/` removed: the board page and its screenshot are gone, leaving only skill docs, examples and the resume tool
- README drops the "design preview" section and the board screenshot; the board HTML stays in `preview/`
- New standalone module "resume generation" and the `/CareerOS build resume` command: drafts from profile, projects and course sign-offs, one version per role, emitting structured JSON
- New `tools/resume-builder/index.html`: offline single-file resume builder with Chinese and English editions sharing one dataset, live A4 preview, local autosave, JSON import/export, print-to-PDF and nine ATS checks
- `references/methodology.md` gains resume generation rules; the tool entry in `docs/agent/DESIGN.md` becomes "resume generation and review"
- Dropped the decorative images: repository banner, social preview, the mobile screenshot and the board review report are gone; only one full-page screenshot remains (and the README header banner with it)
- Merged fragments: the template rules from `templates/README.md` now live in CONTRIBUTING's "Adding a domain template" section
- English twins added for the main docs: `docs/agent/DESIGN.en.md` and `references/methodology.en.md`, and the CI pair check now covers both
- Dropped the six derived screenshot slices in `preview/_shots`, keeping the full desktop and mobile shots
- Repo renamed from `career-os-skill` to `career-os-agent` (the old URL redirects): the skill layer stays at the root, agent design docs go under `docs/agent/`, and the tech-stack preview sits in `preview/`
- Added `docs/agent/DESIGN.md`: capabilities, architecture and Python prerequisites merged into one design doc
- `README.md` / `README.en.md` rewritten as a two-layer front page: skill install and usage on top, what the agent will do below
- Removed `SKILL.zh-CN.md` (merged into the Chinese main doc `SKILL.md`)
- Docs are now **Chinese-first**: `SKILL.md` becomes the Chinese main doc, the English original moved to `SKILL.en.md`, and `SKILL.zh-CN.md` was removed (assistants still load `SKILL.md`, so installation is unchanged)
- `FAQ` / `CONTRIBUTING` / `CODE_OF_CONDUCT` / `CHANGELOG` rewritten in Chinese, with English copies kept as `*.en.md`
- `templates/` docs and domain template, plus `.github/ISSUE_TEMPLATE/` forms, rewritten in Chinese
- Verification script and unit tests now check `SKILL.md` / `SKILL.en.md` and the Chinese/English doc pairs

## [0.7.1] - 2026-09-26

### Added

- Interaction Guidelines: Mindset Support — treats "too late to start" / "why didn't I start earlier" emotions as real signals: acknowledge, reframe ("you will never be younger than today"), judge regret by the replay test, convert anxiety into the smallest next action, never flatter
- Phase 5: Anti-probe checklist — every project must survive five deep questions (why this stack, extreme cases, personal contribution boundary, what you'd redo, the one proof number); true AND expandable, never coaching fabrication
- Mock written test: per-question mode labels (core-code / ACM), prep strategy split by time budget (modular problem list vs. high-frequency sets like LeetCode Hot 100 / CodeTop, labeled as community resources), and the three-pass spaced-repetition method
- Mock interview: delivery note (pacing, answer-first structure, fluency under follow-ups) added to per-answer feedback
- Phase 3: four-dimension tech-stack choice framework (job pool size, transferability, competition & learning cost, community & longevity), labeled as general-experience inference
- Phase 4: explicit Act → Sense → Reflect → Adjust learning loop
- Company Intelligence: design principle "research the company before applying — close the information gap first"

### Changed

- references/methodology.md: tech-stack selection dimensions, written-test prep strategy, anti-probe standard, mindset-support rules

## [0.7.0] - 2026-09-19

### Added

- New capability: Company Intelligence — research a specific company's interview flow, written-test style, and salary from public sources, with a hard rule to leave fields blank (never infer) when no public data exists
- New capability: Full Pipeline Simulation — run the whole recruiting pipeline (submit resume → screening → written test → interview → outcome) with the Skill playing the hiring side and hard gates between stages
- New commands: `/CareerOS company`, `/CareerOS simulate` (with natural-language triggers)
- SKILL.md / SKILL.zh-CN.md: Company Intelligence and Full Pipeline Simulation sections + Command Reference rows
- references/methodology.md: company-intel data discipline and pipeline scoring rules

## [0.6.0] - 2026-09-18

### Added

- Evidence, Defaults & Limitations section in SKILL.md / SKILL.zh-CN.md: recommendations are labeled as based on general experience (not official job data), fact vs. inference is separated, no job-offer promises, explicit handling of low-information domains
- Default profile rules: when the user declines to give background, proceed with an explicitly labeled default (zero-to-beginner, 8 hours/week, explore-first) instead of silently assuming
- New `references/methodology.md`: calculation rules for the capability radar, proficiency anchors, gap scoring, difficulty calibration, course granularity, resume review dimensions, mock interview feedback, and limitations

### Changed

- README is now Simplified Chinese by default; the English version moved to the new `README.en.md`; `README.zh-CN.md` removed (both READMEs link to each other)
- README: rewrite the intro in plainer language (remove template-style phrasing), fix the installation step to clone the whole repo (templates and examples are referenced by the Skill), and add Resume Review and Mock Interview & Written Test to the Core Modules list
- CONTRIBUTING.md: language-pattern reference updated to README.md / README.en.md

## [0.5.0] - 2026-09-17

### Added

- New capability: Mock Interview & Written Test — timed written tests (default 5 questions, rubric-scored after answering) and one-question-at-a-time interview practice (technical / behavioral / system design / HR rounds) with per-answer feedback and an end-of-session summary that feeds strengths and gaps back into the career profile
- New commands: `/CareerOS mock interview`, `/CareerOS mock test` (with natural-language triggers)
- SKILL.md / SKILL.zh-CN.md: Mock Interview & Written Test section and Command Reference rows

## [0.4.0] - 2026-09-17

### Added

- New capability: Resume Review — evaluate a resume across 6 dimensions (scannability, results over duties, target-role fit, project & tech description, differentiation, polish), output score + prioritized issues + rewrite examples, and link findings into the career profile and gap analysis
- New command: `/CareerOS review resume` (with natural-language triggers)
- SKILL.md / SKILL.zh-CN.md: Resume Review section and Command Reference row

## [0.3.0] - 2026-09-08

### Added

- Zero-base course example ([`examples/course-zero/`](examples/course-zero/00-course-overview.md)): overview + first two lessons, showing how the course adapts to a complete beginner
- Study schedule generation: weekly time budget → week-by-week lesson plan in the course overview

### Changed

- SKILL.md / SKILL.zh-CN.md: standard six-axis capability radar dimensions (Language & Frameworks, Data & Storage, Engineering Practice, Architecture & Design, Domain Knowledge, Soft Skills)
- SKILL.md / SKILL.zh-CN.md: proficiency anchors for beginner / intermediate / advanced assessment
- SKILL.md / SKILL.zh-CN.md: growth path planning — a 3-project serial path (Foundation → Capability → Showcase) per target role
- SKILL.md / SKILL.zh-CN.md: Phase 4 course schedule step (version 0.3.0)
- CI: version consistency check (SKILL ↔ README badge ↔ CHANGELOG)

## [0.2.0] - 2026-09-08

### Added

- YAML front matter (name, description, version)
- Phase 4 Course Builder — learning-by-doing Markdown courses
- Command Reference, Debug Protocol, Domain Templates sections
- Difficulty calibration bands and milestone feedback loop
- State persistence via `career-profile.md` and course progress
- Domain template library ([`templates/`](templates/README.md))
- Course example ([`examples/course/`](examples/course/00-course-overview.md))
- FAQ ([`FAQ.md`](FAQ.md))
- CI workflow verifying front matter, links, and changelog
- Code of Conduct, issue templates, repository banner, social preview assets
- Contribution guide ([`CONTRIBUTING.md`](CONTRIBUTING.md))
- Bilingual README with banner, badges, installation guide, and new commands

## [0.1.0] - 2026-09-08

### Added

- Initial project scaffold: repository, README description, MIT LICENSE
