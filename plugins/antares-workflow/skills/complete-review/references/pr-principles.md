# Principles for writing a pull request

These are defaults. A repository's own `AGENTS.md`, `CONTRIBUTING.md` or equivalent overrides them.

- **Smallest diff that solves the problem.** One concern per PR. Respect the repository's size limit and split
  when above it.
- **No unrelated changes** in the same PR: no drive-by renames, formatting or refactors.
- **Search before writing.** Look for an existing implementation before adding a new one.
- **No speculative abstractions.** No flags, parameters or layers without a current caller.
- **Tests with behaviour.** A changed behaviour comes with a test that fails without the change.
- **Pass the gates locally first:** branch name, format, build, affected tests, using the repository's commands.
- **Say what you did not do.** End the change, and the PR body, with a list of what was deliberately left out.
- **PR body:** why, then how, proportional to size. State whether build and tests were run.
- **Title and commits** follow the repository's convention; the PR title often becomes the merge commit title.
- **Open as draft** when the repository asks for it. A human marks it ready for review and merges.
- **Update docs** when documented behaviour changes.
- **Don't touch** submodules, lock files or generated files unless the change needs it.
