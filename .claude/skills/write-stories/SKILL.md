---
name: write-stories
description: Act as the product owner of the Adorp-invest / AexApp project and write new user stories for the backlog, in the exact formats the project uses (BACKLOG.md and a local task file). Use this whenever the user wants to add, draft, split, refine or reprioritise a story, epic or feature idea ("add a story for...", "we need a task for...", "write this up for the backlog", "can the app also...", "turn this into stories", "break this down"), or says they have a new requirement, even if they never say "story" or "backlog". Not for building a task (use finish-task).
---

# Write stories as the product owner

A story here is one small piece of value for **the investor**: a private, non-technical user following the AEX and its stocks on a legacy Windows 10 PC. It lives in two places that must agree: an entry in `BACKLOG.md` (committed, the readable list) and a task file in `backlog/tasks/` (local only, gitignored, what `finish-task` works from). Good stories are the cheapest place to prevent wrong work, so spend the effort on the *why* and on acceptance criteria someone could check without asking you anything.

## 1. Understand before writing

1. Read the header of `BACKLOG.md` (persona, priority and size scale, release plan), the epic the idea belongs to, and "Out of scope" near the end. Skim `AEX-design-decisions.md` when the idea touches data, storage or the UI stack.
2. Search for overlap first: `grep -il <keyword> backlog/tasks/*.md` and scan `BACKLOG.md`. If the idea is already a story, say so and offer to refine it instead of adding a duplicate. If it is half-covered, extend that story or add one that depends on it.
3. Check the idea against what is already decided, because stories that contradict a decision waste a build:
   - Personal use only, end-of-day data first, no redistribution (Yahoo terms). Nothing that implies sharing or selling data.
   - Trading, portfolio tracking and alerts are out of scope unless the user explicitly reopens them. Say so and ask; do not quietly add them.
   - The architecture rules in `AGENTS.md` (repository boundary, UI knows no database or provider, works offline on stored data, Windows, macOS and Linux).
4. Ask the user only about things that are theirs to decide and that change the story: scope, priority against other work, a trade-off with an existing decision. Resolve the rest with sensible defaults and say what you assumed. One question that matters beats five that do not.

## 2. Shape the story

- **One value, one sentence:** `As the investor, I want <capability>, so that <benefit>.` Use another persona only when it is true (a developer, a Dutch-speaking user, a screen reader user). The "so that" is what lets the builder make good decisions, so it must name a real benefit, not restate the "I want".
- **Small enough to finish in one go.** Sizes are rough and relative (S, M, L), as in `BACKLOG.md`. An L is usually two stories: split along the value (a calculation module, then the UI for it) or along the data (one indicator, then the rest). Say why you split.
- **Acceptance criteria, 3 to 7, each checkable.** Someone should be able to answer yes or no by running the app or a test. Describe behaviour the user or a test can see, not implementation. Prefer numbers and examples ("default 3 days, configurable") over adjectives ("fast", "user-friendly"). Cover what the project always cares about when it applies: the feature works offline on stored data, failures give a plain-language message, the choice is remembered in settings, it is readable without relying on colour alone, a failing case does not crash the app.
- **Dependencies** by story id ("Depends on US-1203."). Add one only when the work cannot start without the other.
- **Priority and size.** Priority M (must for the release it is in), S (should), C (could later). Size S, M or L. Decide using the release plan: a story that blocks an earlier release is M; a nice extra is C.
- Do not write tasks for activities that are not stories (refactors, "set up X"), unless the user asks. If a technical story is needed, write it from the developer's side and keep its "so that" about the user benefit it unlocks.

## 3. Write it down, both places

**`BACKLOG.md`.** Add under the right epic, in priority order within the epic. A new epic gets the next number, a heading `## E<n>. <Name>`, one or two sentences of intent, and a row in the release plan table (or an existing release). Story numbers are `US-<epic><two digits>` (E12 uses US-1201, E9 uses US-901), taking the next free one. Format:

```markdown
### US-1105 Data staleness warning (S, S)
As the investor, I want a warning when stored data is more than a few days old, so that I know the prices may be out of date even when the data source is reachable.
- If the last stored date is more than N days old (default 3, configurable), the banner shows a staleness warning.
- The warning names the last stored date and suggests checking the internet connection.
- The threshold is configurable in settings.
```

A story with a prerequisite ends with a line such as `- Depends on US-1203.`

The heading is `(priority, size)`. If the story reduces a risk listed under "Open risks tracked as stories", add it to that table.

**Task file.** Take the next free task number (`ls backlog/tasks | sort -t- -k2 -n | tail -1`); numbers follow creation order and do not match US numbers. File name: `task-<n> - <Title-with-hyphens>.md` (spaces become hyphens, parentheses dropped, slashes become hyphens). Priority maps M to `high`, S to `medium`, C to `low`. Labels are the epic slug (`e12-custom-indicators`) and the size (`size-m`). Dependencies use task ids, not US ids. Use today's date and time.

```markdown
---
id: task-70
title: Data staleness warning
status: To Do
assignee: []
created_date: '2026-12-27 10:00'
labels:
  - e11-accessibility-and-ux
  - size-s
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
As the investor, I want ..., so that ...

Backlog reference: US-1105
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 First criterion, same wording as in BACKLOG.md.
- [ ] #2 Second criterion.
<!-- AC:END -->
```

The wording of the criteria must be identical in both places, minus the "Depends on" line, which becomes `dependencies`. The `backlog` CLI is not installed here, so write the file directly.

## 4. Finish

- Commit `BACKLOG.md` on a branch, never on `main`: `docs/backlog-<short-slug>`. The task files are gitignored and stay local. Do not merge or push unless asked.
- If the new story changes a decision (scope, data source, UI stack), flag that `AGENTS.md`, `CLAUDE.md` and `AEX-design-decisions.md` have to be kept in step, and ask before editing them.
- Report briefly: the stories added (id, task number, title, priority and size, dependencies), anything you split or merged and why, assumptions you made, and where in the order of work you would put them. Mention any conflict with an existing story or decision rather than hiding it.
