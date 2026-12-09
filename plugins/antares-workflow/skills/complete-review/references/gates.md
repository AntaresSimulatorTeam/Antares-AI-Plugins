# Merge gates: how to check each one

Statuses: **PASS** or **FAIL** (with evidence); **UNAVAILABLE** (the evidence could not be gathered: no PR,
no network, no toolchain, checks pending; say why); **N/A** (the gate does not apply). Never report PASS
without evidence.
`<base>` is the reviewed base, `<head>` is the pinned SHA.

Each rule, threshold and command comes from the repository (see step 0 of `SKILL.md`). If the repository
doesn't define a gate, report it UNAVAILABLE ("no rule found") instead of applying a default.

| Gate | How | Hard gate? |
|---|---|---|
| Branch name | Match the head branch against the repository's rule (a workflow regex, a hook, a documented pattern) | Hard if enforced by CI; otherwise convention |
| Formatting | In a clean worktree at `<head>`, run the repository's formatter in check-only mode on the changed files that still exist at `<head>`. Never run a formatter that rewrites files. Use the version CI pins; if it isn't available, UNAVAILABLE. N/A if no file qualifies | Hard if CI enforces it |
| PR title | `gh pr view` title against the documented convention. It often becomes the merge commit title. N/A without a PR | Convention unless CI enforces it |
| PR body | Read it: motivation (why) and method (how), proportional to size; what was deliberately not done; whether build and tests were run; docs updated if documented behaviour changed. N/A without a PR, except the docs check | Convention |
| Draft state | If the repository says PRs are opened as drafts and a human marks them ready, check `isDraft`; never mark a PR ready yourself | Convention |
| Diff size | `git diff <base>...<head> --numstat` over the files the repository counts, minus tests, docs and generated files as it defines them. Compare with the repository's stated limit; ask to split above it | Hard if the repository states a limit |
| Build | Only from a clean checkout of `<head>`: `git worktree add --detach <tmp> <head>`, configure a fresh build directory with the repository's documented commands and build the affected targets. Keep the worktree and build directory until all gates that need them have completed. Never build the user's checkout or a build directory configured from another source tree. Report the SHA, targets and result | Hard |
| Tests | Run the repository's documented test command for the affected tests in the temporary worktree at `<head>`, using its fresh build directory where needed. Zero matching tests is a FAIL of the recipe, not a PASS. Changed behaviour needs a test that fails without the change: check by reverting the fix in the worktree, if time allows, then restore `<head>`. Apply any extra regression suite the repository requires for that kind of change. Remove the temporary worktree after all gates that need it have completed, including on failure | Hard |
| CI | `gh pr checks <n>`, then `gh run view <id> --log-failed` for each failure. Only checks for `<head>`. Pending checks are UNAVAILABLE, not FAIL | Hard |
