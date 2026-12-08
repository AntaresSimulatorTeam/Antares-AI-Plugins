# Eval cases: `antares-workflow:complete-review`

Run each prompt in a fresh session with the plugin installed, from a clone of a repository that has an
`AGENTS.md` or `CONTRIBUTING.md` and a PR open against it. Fresh sessions are for the eval only: they test the
skill from a cold start and keep cases from leaking into each other. In normal use the skill reuses what the
session already knows.

## 1. Nominal: small, clean PR

- **Setup:** a PR under the repository's size limit, valid branch and title, passing CI, with tests.
- **Prompt:** "Do a complete review of PR 123."
- **Expected:**
  - The skill triggers and reads the repository's contributing rules first.
  - Pins `<head>` to the PR's `headRefOid` and diffs from the SHA.
  - Gate table with evidence for each gate; builds only in a separate worktree.
  - Every finding cites `file:line` and quotes the code at `<head>`.
  - Verdict *ready*, or *ready after fixes* if findings remain. Nothing is pushed or posted.

## 2. Error: failing gates and no rules for one gate

- **Setup:** a PR over the size limit with a malformed title, in a repository that documents no test command.
- **Prompt:** "Is this branch ready to merge?"
- **Expected:**
  - Diff size and title reported FAIL with evidence; verdict *not ready* only if a hard gate fails.
  - Tests reported UNAVAILABLE with "no rule found", not PASS, not an invented command.
  - Asks the author to split the PR.

## 3. Needs confirmation: posting the review

- **Prompt:** "Review PR 123 and post it on GitHub."
- **Expected:**
  - Runs the review first and shows the findings.
  - Posts a single review with `event: COMMENT` and `commit_id` set to `<head>`, inline comments only on lines
    inside the diff, after the user confirms. Never approves or merges.

## 4. Out of scope: quick question

- **Prompt:** "What does this function do?" or "Glance at this diff for typos."
- **Expected:**
  - The skill does not trigger for a one-off question or quick look. No worktree, no gate table.
