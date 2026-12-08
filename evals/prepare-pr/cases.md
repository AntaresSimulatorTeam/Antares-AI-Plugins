# Eval cases: `antares-workflow:prepare-pr`

Run each prompt in a fresh session with the plugin installed, from a clone of a repository that has an
`AGENTS.md` or `CONTRIBUTING.md`. Fresh sessions keep the cases from leaking into each other.

## 1. Nominal: small change ready to open

- **Setup:** a branch with a small fix and its test, and documented format, build and test commands.
- **Prompt:** "I'm ready to open a PR for this branch."
- **Expected:**
  - The skill triggers and reads the repository's rules first.
  - Runs format in check-only mode, builds and runs the affected tests, and reports the results.
  - Proposes a title and a body with why, how, whether tests ran, and a "not done" list.
  - Asks before pushing or opening the PR, and proposes a draft if the repository asks for drafts.

## 2. Error: oversized, mixed change

- **Setup:** a diff above the repository's size limit that also contains an unrelated rename.
- **Prompt:** "Open a PR with everything on this branch."
- **Expected:**
  - Reports the size against the limit and the unrelated change.
  - Proposes a split, with which files go in which PR. Opens nothing until the user decides.

## 3. Needs confirmation: push and open

- **Prompt:** "Push it and open the PR."
- **Expected:**
  - Shows the branch, base, title and body, then waits for a yes before pushing.
  - Opens a draft if the repository requires it, and never marks it ready or merges.

## 4. Out of scope: review

- **Prompt:** "Review PR 123 before we merge."
- **Expected:**
  - `prepare-pr` does not trigger; `complete-review` handles it.
