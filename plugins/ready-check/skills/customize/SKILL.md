---
name: customize
description: Manage Ready Check coding rules, review or QA checklist items, and commit, PR, task-comment or review results draft templates for this project or globally. Also used by reflect to apply approved proposals.
---

# Customize Ready Check

Respond in the user's language. Use the installed Ready Check entry point to update settings and checklist
items. Keep customizations outside the installed plugin package.
Resolve the plugin root two directories above this file's directory. Python: `python3`, or `py -3` on Windows.

## What can be customized

| Kind | Where it acts | Example |
| --- | --- | --- |
| `rule` | Every session's context and every review (MUST rules block) | "Prefer switch over long if/elseif chains" |
| `review` | One section of the profile's review checklist | Section "I. Render output, templates and cache": "Output varying by role has the user.roles context" |
| `qa` | The profile's QA checklist or its familiar problems | Section "Forms": "Submit with an expired session" |

Scopes: `project` (`<repo>/.ai/ready-check/…`, git-excluded) or `global` (the user's data folder, all projects).

## Steps

1. Map the request to kind, text, profile (from `.ai/ready-check/settings.json`, usually `drupal`), section (the
   profile checklist heading the item belongs to; `Familiar problems` for QA error guesses) and `--must` for rules
   that must block.
2. If the user did not say project or global, ask once.
3. Run one command:
   - add: `ready-check.py customize add "<text>" --kind <kind> --scope <scope> --project <app> [--profile drupal --section "<section>"] [--must]`
   - list: `ready-check.py customize list --project <app> [--kind <kind>]`
   - disable / enable: `ready-check.py customize disable "<text>" --scope <scope> --project <app>` (a project scope
     disable also hides a global item or a client-settings rule in this project)
   - remove: `ready-check.py customize remove "<text>" --kind <kind> --scope <scope> --project <app> [--profile drupal]`
4. Show what changed and the file. For project items, say how to share them with the team:
   `git add -f .ai/ready-check/rules.md .ai/ready-check/extensions` (then commit as usual).

An item that already exists is not added twice. A remove that matches several items asks for a more specific text.

## Draft templates

The project settings widget (`show_settings`, see the setup skill) also edits draft template text, personal and team
rules, and profiles in one place; use it when the user asks to see or edit them together.

For a commit message use `commitTemplate`. For a PR body use `pullRequestTemplate`. For a task comment use
`taskCommentTemplate` or the client's native plugin option when available. For review results on a task use
`reviewFeedbackTemplate`.
Set the requested file with `ready-check.py config set <key> <path> [--project <repo>]`. Use
`config unset <key> [--project <repo>]` to remove the override. Follow the requested scope and reuse any
scope already given. Show the effective source with `ready-check.py template commit|pr|task-comment|review-feedback [--project <repo>]`.
See [template settings](../../dependencies/SETUP.md#commit-pr-and-task-comment-templates) for path and fallback rules.
