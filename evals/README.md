# Evals

Test cases for the skills in this repository, run by hand.

## What they are not

Claude doesn't use these files when it runs a skill. When you invoke `complete-review`, it loads the skill's
files from `plugins/`. Nothing under `evals/` is part of a plugin, and nothing here is installed or read at
run time.

## What they are

A checklist for whoever writes or changes a skill. Each `evals/<skill-name>/cases.md` lists 3 or 4 prompts,
each with the behaviour the skill should show:

- **Nominal:** the normal request.
- **Error:** bad input or a broken setup.
- **Needs confirmation:** the skill must ask before it writes, pushes or posts.
- **Out of scope:** the skill must not trigger, or must hand over to another skill.

A case has a **Prompt**, sometimes a **Setup** (the fixture to create first), and an **Expected** list.

## How to run them

1. Change the skill under `plugins/<plugin>/skills/<skill-name>/`.
2. Install your local copy (see [CONTRIBUTING.md](../CONTRIBUTING.md#check-before-opening-a-pr)):
   `claude plugin marketplace add ./` then `claude plugin install <plugin>@antares`.
3. For each case, build its **Setup** if it has one, open a **fresh** Claude session, and send the **Prompt**.
   A fresh session tests the skill from a cold start and stops one case from affecting the next.
4. Compare what Claude did with each **Expected** item. If any item fails, fix the skill and run the case
   again.
5. Mention the results in your PR.

## Adding a skill

Add `evals/<skill-name>/cases.md` with the four kinds of case above. Name the skill in the heading as
`plugin:skill`, as in the existing files.
