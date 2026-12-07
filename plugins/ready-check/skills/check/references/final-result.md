# Final verdict and PR/MR delivery

The shared [Review only mode](review-mode.md) ends with the review verdict, report and review results and skips
both blocking and advisory fix offers and all delivery offers in this document.

Use the same report and current scope as `check`. Read the actual diff, including new files, deletions and
renames, to describe the delivered change. A task description, inferred implementation or planned scenario cannot
stand in for completed work or verification.

## Verify readiness

Read [check selection](check-selection.md) first: it owns partial runs, their verdicts and the boundaries of
`PARTIAL CHECK COMPLETE`. The checks below apply only to full validation.

Compare the current requirements revision and scope with the review and QA records. For every applicable profile
and application pair, run a fresh doctor with `--static-result <static-json>` and require `READY` with
`verified_static_result` pointing to that file; compare its snapshot, HEAD, merge base, application,
profile/version and runner with the saved result. The immediately preceding QA-end doctor can be reused when it
verified that same static result and nothing changed afterwards. After a PHPStan bootstrap-conflict recovery, run
doctor again to reanalyse the current diff. Current prerequisites must be available.

Before marking the task ready:

- The task, profiles, roots, base and exclusions are resolved, and every current RC is `DEFINED`.
- Static checks have saved successful gates for all current snapshots, including every mandatory result or
  explained `N/A`; review has a matching complete `PASS` matrix, no requirement gap, applicable framework/stack and
  security coverage from every applicable profile for the installed versions with code evidence, and no
  unresolved blocking finding.
- QA has a matching `PASS` or justified whole-stage `N/A` gate (with the reason and current evidence for every
  condition), environment evidence, and current coverage for every RC acceptance condition across each applicable
  scenario kind (browser, mobile, desktop, API, CLI, CI).
- The user approved the current QA plan when scenarios apply; the report records the approved revision, each
  required result and the QA gate output. General validation consent is insufficient.
- No current blocking finding or unresolved question remains. Proposed regressions are not silently promoted into
  requirements, and an explicit RC violation is not downgraded to a cosmetic advisory.
- Required work in the agreed scope is covered. Changes outside the union of applicable profiles and roots stay
  visible; if they belong to the task and are unverified, they prevent readiness. Never silently shrink scope.

If a gate or environment is stale, return to the earliest affected stage and keep old observations as history
without claiming a current pass. After a fix repeat statics, affected review and failed/related QA. Update TODO
items from actual results rather than ticking them to make the report look finished.

| Verdict | Meaning |
| --- | --- |
| `BLOCKED` | A confirmed current blocking static/review/QA finding remains, even if other coverage is incomplete |
| `INCOMPLETE` | No current confirmed blocker establishes failure, but a required answer, setup, evidence, scope or check is missing/stale |
| `PARTIAL CHECK COMPLETE` | Selected partial checks succeeded; unselected stages remain unverified and readiness is not established |
| `READY TO PUSH` | All required current gates and acceptance conditions are covered with no remaining blocker or required question |

Describe advisory findings and explicit scope limitations even on a ready result; they cannot excuse an
unverified acceptance condition or required check. Readiness applies to the recorded code and runtime state, not
to publication or untested environments.

Use the [QA widget and report](../../qa/references/interactive-ui.md#open-the-report) for scenario outcomes and
evidence. Below the widget, give the verdict and the native report link. Finish the reply without a question.
If the user needs to choose a next step that the widget does not handle, state the available options and wait
for a request. Keep repeat attempts and their evidence in the report.

## Continue a successful partial run

After reporting `PARTIAL CHECK COMPLETE`, give the verdict, coverage, limitations and the absolute report link.
Present the available options in the user's language: **Run remaining checks**,
**Continue to commit and PR/MR**, **Stop**, plus **Fix open notes** when [open notes](#offer-fixes-for-open-notes)
remain. When no widget was shown, ask the user to pick an option using a native choice tool or chat.
Name the outstanding stages; when there is room, list them as individual choices. Otherwise, if the user
chooses remaining checks, show each unselected applicable stage and accept any subset, all, or stop. With one
stage remaining, selecting remaining checks selects it. Resume in the same report using
[check selection](check-selection.md).

Selecting delivery keeps the partial verdict and goes to the delivery choices below; it does not authorize a
commit, push or PR/MR. Stopping ends the handoff at the current report.

## Offer fixes for open notes

When a `READY TO PUSH` or `PARTIAL CHECK COMPLETE` result leaves open nonblocking notes of this task
(`suggestion`, `nitpick`, `question`, advisory checker findings on task lines), include **Fix open notes** in the
options that follow the verdict and name their IDs, for example "Fix F-010, F-011". A `question` note needs the
user's answer before any edit. On this choice make the [fix offer](../SKILL.md#fix-offer) for the selected notes;
the fix starts the next round.

## Discover delivery options

For `READY TO PUSH`, or delivery chosen after a successful partial run, give the verdict, coverage, material
findings or limitations and the absolute report link, then run `scripts/ready-check.py publication --project <repo>`
(project data) and verify the CLI or connector, target branch and comparison as described in
[delivery details](delivery.md#discover-delivery-options).

When creation is available, offer **Create PR/MR into `<target>`** and **Show commit message and PR/MR title and
description in chat**, plus **Fix open notes** when notes remain. When the task's changes are uncommitted, also
offer **Commit**, whether or not creation is available, with the commit message and the task files to commit.
Show the destination repository, source branch, target branch and proposed title, and put the proposed English
text in the report before asking. If a commit or
push is needed, show the commit message, the task files to commit and the source branch and remote, and include
them in the creation choice. An explicit earlier instruction covering the same repository, branches and writes can
be reused. If no suitable integration, branch or verified comparison exists, offer the chat drafts, say briefly
what prevents creation and keep skip available. Partial checks put the verdict and unfinished checks in both the
published PR/MR and the draft; incomplete or blocked results get drafts only on explicit request, with the same.

## Prepare the English text

Resolve the templates with `scripts/ready-check.py template commit --project <repo>` and
`scripts/ready-check.py template pr --project <repo>`, using each `content` as layout guidance; on a configuration
error show the cause. Write the English commit message in the commit template's layout, and a concise English
PR/MR title and body describing what changed and why, using only claims supported by the current diff and report.

In the [default template](../../../templates/pull-request.md), `How to verify (QA)` gives the environment, role or
test data, concise actions and the expected observable result; link a shareable QA plan when it already has the
steps. For a technical change give the command or observable behavior; if no QA scenario applies give the reason.
Mark planned steps as pending when verification is still pending.

Include meaningful uncovered areas, advisory failures and relevant scope exclusions. `Limitations` uses `None`
only when there is nothing to disclose. Keep tokens, private login URLs, absolute local artifact paths and test
credentials out of the shareable text. An incomplete/blocked draft must retain that verdict and list unfinished
checks.

## Deliver the selected result

Chat: show the English commit message, PR/MR title and body and save them in the report; the surrounding response
stays in the user's language. Creation requires the user's selection of the stated destination and operations;
follow [delivery details](delivery.md#create-the-pr-mr). If creation fails or its outcome is unclear, look up the
same source and target before retrying, report any commit or push that succeeded, and give the drafts if creation
stays unavailable. Never merge.

Commit: stage only the listed task files and commit them with the shown message; do not push. If task and unrelated
changes cannot be separated safely, show the message and explain. Report the commit SHA, then offer **Create
PR/MR** when creation is available.

If the user requests a handoff for human QA, use [the QA handoff template](qa-handoff.md) with the same current
findings and coverage, as an additional local draft.

## Offer the task comment

If the reply shows commit or PR/MR drafts or a created or reused PR/MR link and has no Ready Check widget,
ask once whether to draft a task comment and wait. On acceptance or a direct request, follow the
[draft skill](../../draft/SKILL.md).
