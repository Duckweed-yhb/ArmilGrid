# Contributing to ArmilGrid

First off, thanks for taking the time to contribute! 🎉

## What you can contribute

- **Skill prompt improvements** — make the `/armil` commands smarter, add new sub-commands, or refine the decision logic.
- **Project recommendation rules** — new templates for target roles, tech stacks, difficulty calibration, or acceptance criteria.
- **Examples** — real conversation walkthroughs under `examples/`. A good example shows the full flow from `init` to a project recommendation.
- **Documentation** — fix typos, clarify wording, or improve the README.
- **Translations** — maintain or add localized docs (currently English and Simplified Chinese).

## Getting started

1. **Fork** the repository and clone it locally.
2. **Create a branch** with a descriptive name:

   ```bash
   git checkout -b feat/your-feature
   ```

3. **Make your changes.** Keep them focused on one topic per pull request.
4. **Commit** following the format in "Commit messages" below.
5. **Push** and open a **Pull Request** against `main`.

## Commit messages

Follow Conventional Commits:

```
<type>(<scope>): <subject>
```

`type` is one of:

| type | When to use it |
|---|---|
| `feat` | A new capability the user can notice |
| `fix` | A bug fix |
| `docs` | Documentation only |
| `refactor` | Restructuring without changing behaviour |
| `perf` | Speed only |
| `test` | Tests only |
| `build` | Packaging, dependencies, build config |
| `ci` | CI configuration |
| `style` | Spaces, line breaks, quotes — nothing logical |
| `chore` | Everything else |
| `revert` | Rolling a commit back |

`scope` is the module you touched, using the names already in the repository: `armilgrid`, `tools`, `tests`, `data`, `docs`, `web`, `skill`. Omit it when the change spans several.

Rules:

- The subject says what this commit changes. "fixed some stuff" is not a subject.
- If one line is not enough, leave a blank line and write a body: why, and what you ruled out.
- Breaking changes get a `!` after the type, and the body opens with "BREAKING CHANGE: …".
- One commit, one thing. Formatting, renaming and behaviour go in separate commits.

```
feat(tools): add apply so applications are written by a tool
fix(server): stop overwriting an existing draft when a file is re-uploaded
docs(readme): add install screenshots and the three bundled libraries
refactor(workspace): stop copying the application log into each session
```

Run `python tools/check_commits.py --n 1` before pushing; CI runs the same command.

A batch of older commits was written conversationally (`0.22.0 两种会话：对话与工作任务` and the like) and is not being rewritten: that would mean rewriting history, and two release tags point into it. The rule applies from the day it landed in this file.

## Conventions

- **One language per file.** English and Simplified Chinese content must not be mixed in the same file. Use `README.md` (Simplified Chinese) / `README.en.md` (English) as the reference pattern.
- **Keep examples reproducible.** Example conversations must match the current command set documented in the README.
- **Update the CHANGELOG.** Add an entry under `[Unreleased]` → `Added` / `Changed` / `Fixed` for every user-visible change.

## Adding a domain template

`templates/` holds one file per domain, used as the starting skeleton when generating projects or courses (currently `web-fullstack.md`).

1. Create `<domain>.md`, e.g. `ai-data.md` or `devops.md`.
2. Each template covers five parts: domain and typical roles, the canonical stack (with common alternatives), 3–5 project archetypes, the usual M1/M2/M3 milestones, and how the course is split.
3. Keep it lean — a template is a skeleton, not a full course.
4. When no template matches, the skill falls back to its general rules, so templates are always optional and a missing one never blocks generation.

## Verify locally

Run these before pushing; CI runs the same set:

```bash
python -m ruff check armilgrid tests
python -m unittest discover -s tests
python -m armilgrid eval
python -m armilgrid check
python tools/check_docs.py
python tools/check_commits.py --n 1
```

The second to last compares the section structure of every Chinese/English pair: if one side gained a section and the other did not, it says exactly where. The last one checks the commit message format.

## Pull request checklist

- [ ] The change addresses a single clear purpose.
- [ ] Language is consistent within each touched file.
- [ ] CHANGELOG.md is updated if the change is user-visible.
- [ ] The PR description explains *what* changed and *why*.

## Getting help

If you have questions or an idea you are unsure about, open an issue first — discussion before code saves everyone time.
