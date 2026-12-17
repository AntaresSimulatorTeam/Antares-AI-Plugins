---
name: prepare-pr
description: Use when the user is about to commit, push or open a pull request, or asks to split a change, write a PR description or check that a change is ready to open. Keeps the change small and runs the repository's own checks first. Works in any repository. Not for reviewing someone else's PR.
---

# Prepare a pull request

Defaults for the method. The repository's own rules override them: read `AGENTS.md`, `CLAUDE.md`,
`.github/copilot-instructions.md`, `CONTRIBUTING.md`, the PR template and `.github/workflows/` first. Take
the size limit, branch and title conventions, and the format, build and test commands from there. If one is
not written anywhere, don't invent it: say it is missing and ask.

## Shape of the change

- Smallest diff that solves the problem. One concern per PR. If the diff is above the repository's size limit,
  propose a split before opening.
- No unrelated changes: no drive-by renames, formatting or refactors.
- Search for an existing implementation before adding a new one.
- No flags, parameters or abstractions without a current caller.
- A changed behaviour comes with a test that fails without the change.
- Don't touch submodules, lock files or generated files unless the change needs it.

## Before opening

1. Branch name and commit messages follow the repository's convention.
2. Run the repository's format check (check-only, not a rewrite), build and affected tests. Report what you
   ran and what you did not.
3. Update the docs if documented behaviour changed.

## Description

- Title in the repository's convention; it often becomes the merge commit title.
- Body: why, then how, proportional to size. Say whether build and tests were run.
- End with a list of what was deliberately not done.

## Opening

Open as a draft if the repository asks for it. Never mark it ready, merge or push to a protected branch.
Pushing and opening the PR need the user's confirmation.
