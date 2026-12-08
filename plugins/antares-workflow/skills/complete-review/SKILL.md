---
name: complete-review
description: Use when the user asks for a "complete review", "full review" or "pre-merge review" of a branch or pull request, or wants to know whether a PR is ready to merge or to be marked ready for review. Checks the merge gates, reviews the diff, verifies each finding and reports readiness. Works in any repository. Not for a quick look at a diff or a single question about the code.
---

# Complete review

Input: a PR number or a branch (default: the current branch). Read-only: never push, post, edit, switch
branches or modify the user's checkout unless asked.

## 0. Learn the repository's rules

The skill carries the method; the repository carries the rules and commands. Before anything else, read what the
repository says about contributing, first match first: `AGENTS.md`, `CLAUDE.md`,
`.github/copilot-instructions.md`, `CONTRIBUTING.md`, the PR template, `.github/workflows/`. Note the
base branch, size limit, branch and title conventions, format, build and test commands, and any review
checklist. If a rule or command is not written anywhere, don't invent it: mark that gate UNAVAILABLE and say
what is missing. Rules already read in this session can be reused, unless the PR changes those files: then
read them again at `<head>`.

## 1. Pin the target

- PR: `gh pr view <n> --json title,body,headRefName,headRefOid,baseRefName,isDraft`, then
  `git fetch origin <baseRefName> pull/<n>/head:refs/remotes/origin/pr/<n>`. `<base>` = `origin/<baseRefName>`,
  `<head>` = `git rev-parse origin/pr/<n>` (must equal `headRefOid`). Don't read `FETCH_HEAD`: it lists the
  base first. If `gh` is unreachable, fetch the base branch named by the repository's rules and the PR ref
  the same way, say the base is assumed, and mark the PR gates and CI UNAVAILABLE.
- Branch: fetch the base branch; `<base>` = `origin/<base branch>`, `<head>` = `git rev-parse <branch>`.
- Take the diff from the SHA, never from the PR number: `git diff <base>...<head>`. Reuse it. Every claim in
  the report is about `<head>`.
- After gathering PR evidence (body, checks), re-run `gh pr view <n> --json headRefOid`. If it moved, say so
  and keep reporting on `<head>`.

## 2. Merge gates

Read [references/gates.md](references/gates.md) and check each gate against the rules found in step 0. Report
PASS / FAIL / UNAVAILABLE / N/A with evidence. Missing evidence is UNAVAILABLE, never PASS and never FAIL.

## 3. Review the diff

Review inline. Read the files around each hunk, not only the hunk. Apply, in this order:
1. The repository's own review checklist and architecture notes, if any (found in step 0).
2. Correctness: wrong results, undefined behaviour, lifetime issues, missing resets, edge cases of new
   branches.
3. Scope: unrelated changes, unused abstractions, new code that duplicates an existing implementation (grep
   for it).
4. Tests: every new branch and error path covered; values asserted; nothing weakened.

Delegate only a bounded, independent question (for example "does anything else already store X?") to a
single subagent, with the diff excerpt and the question. Don't split the whole review into parallel passes.

## 4. Verify before reporting

For each finding, re-read the cited line at `<head>` (`git show <head>:<path>`) and quote what the code
actually does. Before keeping a style NIT, grep sibling files and drop it if they do the same. Drop what you
cannot confirm, or mark it "unverified".
Severity: **HIGH** (wrong results, undefined behaviour, weakened test, failing hard gate), **MED**, **NIT**.

## 5. Report

1. Verdict, plus one sentence. Failures take precedence:
   - any hard gate FAIL or HIGH finding: *not ready*; other findings to fix: *ready after fixes*;
   - otherwise, if a hard gate is UNAVAILABLE: *readiness unverified (<gates>)*;
   - *ready* only when every hard gate is PASS or N/A.
2. Gate table at `<head>`.
3. Findings, most severe first: `file:line — [severity] claim — suggested fix`.
4. Open questions for the author.

If asked to post: one GitHub review (`gh api repos/<o>/<r>/pulls/<n>/reviews`, `event: COMMENT`,
`commit_id: <head>`), with inline comments only on lines inside the diff hunks.

## Writing a PR (not only reviewing one)

When the user is preparing a change instead of asking for a review, read
[references/pr-principles.md](references/pr-principles.md) and apply it.
