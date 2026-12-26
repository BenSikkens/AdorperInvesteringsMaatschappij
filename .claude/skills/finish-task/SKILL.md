---
name: finish-task
description: Build and finish one backlog task of the Adorp-invest / AexApp project on a feature branch, from "start task N" to a committed, demonstrated result. Use this whenever the user says "start task N", "start the next task", "work on task N", "continue with the next task", or asks to finish, wrap up or commit a backlog task, even if they do not name the steps. Covers the branch, tests and lint, English and Dutch docs, the runnable example, the demo in the final message, marking the task Done and the commit. Does not merge or push unless the user asks.
---

# Finish a backlog task

The rules live in `AGENTS.md` ("Git workflow", "Finishing a task", "Documentation", "Docstrings"). Read the sections you need there instead of trusting this summary: it can be out of date, `AGENTS.md` is the source. This skill is the order of work and the things that are easy to forget.

## 1. Start

1. Read the task file in `backlog/tasks/task-<n> - *.md` (local only, gitignored) for the acceptance criteria. If the task needs the target PC or a decision from the user, say so and ask instead of guessing.
2. `git status` must be clean and you must be on `main`. Then `git checkout -b feature/task-<n>-<short-slug> main`. Never commit on `main`: the user merges only when asked.
3. Read the code you will touch before designing. Look for the module that already does something similar (for example how `MainWindow` is given callables) and follow its pattern. The architecture rules decide where code may go: SQL only in `PriceRepository`, the UI never imports the database or the provider, user files via `aexapp.paths`, nothing OS-specific outside `aexapp.paths`, tests never use the network.

## 2. Build

- Put logic in a Qt-free module with plain inputs, and let the window take callables. That is what makes the feature testable headless.
- Every module, class, function and test gets a PEP 257 docstring with `:param:` and `:returns:` fields and no type repeats.
- Write tests as you go in `tests/`. Windows runs the same tests in CI with wider fonts and with file locking, so: do not hold files open, dispose engines on failure, keep widget hosts referenced, and give layouts room for a 1.5x font.
- Run `.venv/bin/ruff check .` and `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q` until both are clean.

## 3. Finish (all of it, before reporting done)

1. **Docs, both languages, same commit.** English first in `docs/en/`, then `docs/nl/` with the same files, headings, tables, code blocks and link targets; translate prose and code comments only. Touch what applies: `README.md` (what exists), `getting-started.md`, `trying-it-out.md` (a numbered hands-on check; take the next number), `architecture.md` (module table row, a section for anything with its own design), `building.md` if packaging changed. Fix any statement your change made untrue everywhere it appears. UI strings stay in English inside Dutch text. `tests/test_docs.py` enforces structure and links.
2. **Example.** Add or update a runnable script in `scripts/examples/` and list it in `scripts/examples/README.md` (table row with the task number, and the run list). It must work offline with made-up data and a temporary database or settings file, never touching the user's own data. A picture argument is a good way to show UI.
3. **Run it, and the earlier examples the change could affect** (`first_run_demo`, `offline_demo`, `watchlist_demo`, `update_demo` are cheap and cover the window and refresh). Delete stray output such as `watchlist.png`. Look at any picture you made.
4. **Mark the task Done** in its local file: `status: Done` and tick the acceptance criteria. If a criterion cannot be met here (it needs the target PC), leave the task In Progress and say which one.
5. **Commit on the branch** with a message that says what and why, ending with the attribution line given in the session reminder. Check `git status` is clean afterwards.

## 4. Report

The user reads only the final message, so put everything in it:

- One line on what the app now does, from the user's side, then what changed in the code and docs in a few bullets.
- The demo: the commands run and a short summary of their output.
- What you did not verify. Say so plainly: for example that Windows CI has not run, or that nothing was opened in a real spreadsheet.
- End by asking whether to merge and push, and name the next task. Do not merge or push without being asked. When asked: `git checkout main && git merge --no-ff <branch> -m "Merge task <n>: <title>"`, then delete the branch; push only when the user says push, and check `git log` first for commits you did not make.

Keep the report plain: no tables of every file, no restating the acceptance criteria word for word.
