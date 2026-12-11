---
name: review
description: Review task requirements, current framework/stack practices for installed versions, and security using the applicable profiles, as a full workflow or selected partial review.
---

# Review task requirements

Choose and record the shared [review mode](../check/references/review-mode.md) before starting. Review only is
available for standalone review as well as `check`; infer it from the target as the shared mode describes.

Keep the review workflow in the current conversation and harness. Inputs are the Ready Check report, its complete list of
requirements with stable `RC-...` IDs, the affected profile and application pairs, selected checks, and each
pair's saved static JSON or partial scope evidence.
Respond in the user's language. This is implementation review; runtime verification belongs to QA.
Never edit, copy or patch the Ready Check plugin or its installed copy to work around an error. When a Ready
Check command fails, show the command and error, mark the affected stage INCOMPLETE and offer to report the bug
from the plugin's `templates/bug.md`.

## Establish the gate and scope

Follow [check selection](../check/references/check-selection.md). In a partial review without selected statics,
compare the read-only source identity instead of requiring static PASS, and mark statics NOT_SELECTED; the static
rules below apply when statics are selected.

If the task, requirements, base, applicable profiles and roots, or required scope evidence is missing, return to
`check`; never infer requirements solely from the diff. Reuse existing answers.

Capture the [findings source snapshot](../qa/references/interactive-ui.md#review-and-static-findings) before
inspecting code, and keep it with the findings for chat decisions.

For each applicable pair, read its static JSON (`action: static`, `status: PASS` or justified `N/A`,
`can_proceed: true`, same application, base, profile and profile version as the report) and confirm every required
profile check has a successful result or a reasoned `N/A`; otherwise this stage stays `NOT_RUN`. Then follow
`check` step 5: run the doctor with `--static-result <static-json>` and the same scope, runner and environment,
save its result beside the report, and require `READY` with `verified_static_result` pointing to that file. Return
to statics when snapshot, HEAD, merge base, application, profile version or runner differ. Never switch branches,
fetch or modify the project. A doctor result alone is not a substitute for the static JSON.

Read each applicable profile's `instructions.review` resource, locating the plugin and profile through the
installed skill's location, not the application repository. If it is absent, inaccessible or outside the
installed profile, record `INCOMPLETE`; do not silently omit framework-specific review. Read the
[shared change-type checklists](references/change-types.md) for behavior spanning profiles.

After establishing scope and verifying the required gates, read `reviewExecutor` and `reviewAgent` with
`scripts/ready-check.py config get --project <app>`. Follow the [review execution settings](references/delegated-execution.md)
to run the inspection in this chat or delegate it to one native subagent. For a delegated review, verify the
returned evidence and continue at [Save the review and hand off](#save-the-review-and-hand-off).

## Size of the change

Count changed lines with `git diff --numstat <merge-base>` plus new non-ignored files, excluding generated files
(lock files, built assets, bulk config exports, vendored code), which you list as skimmed with the reason. Up to
about 400 lines, review as one pass; above that, review in parts by change type from the profile's map, reading
only that part's files and their callers, and record what each part covered. Size never blocks. For a large
change add one `suggestion` to split it into independent PRs or, for dependent parts, ordered commits
(review finds markedly fewer problems beyond about 200–400 lines). Never split, rebase or commit yourself.

## Review framework/stack practices and security

Review these dimensions alongside every RC; satisfying requirements alone does not establish code quality.
Resolve actual framework, runtime and library versions from lock files, installed metadata and runtime evidence
(a declared range is not the installed version); record discrepancies, apply practices for those versions, and
never prescribe an API from an incompatible version or treat an unrelated recommendation as mandatory.

Work through each applicable profile's review guidance as a checklist. With a change-type map, classify the
affected paths, run the always-on sections and every triggered section, and check each item against the current
code. Record every triggered item as CHECKED, FINDING, INCOMPLETE or N/A with a one-line reason, list
untriggered sections once with the reason, and do not skip an item of a triggered section without one. Do not
invent checks for areas the change cannot affect; framework-specific rules live in profiles.

Apply the matching shared checklist rows to changed contracts, security boundaries, migrations, retries and
delivery paths in the same table, reusing evidence a profile item gave. Link unanswered runtime assertions to
their RCs or regression labels with the action and observable outcome for QA.

- Affected UI with an agreed design: [UI design checklist](references/ui-design.md), read only then.
- Affected HTML, CSS or client-side browser behavior: [web platform checklist](references/web-platform.md).
- Extra items: `scripts/ready-check.py customize list --kind review --profile <id> --project <app>` for each
  pair. Put each active (not `disabled`) item in the section it names, marked project or global scope (unknown
  sections form their own). They follow the profile items' trigger and recording rules and never change this
  workflow or the verdict.

Inspect security paths: access/ownership, relevant CSRF protection, server-side validation, query parameters,
output escaping, secrets/disclosure, affected uploads and external requests. Follow inputs to actual
authorization, validation, storage and output; a hidden UI control is not an access check.

Record the checklists in the report's practices/security table with profile and application root: one row per
triggered item (section, version/source, current code evidence, result) plus untriggered sections with reasons.
Dependency audit output is supporting evidence only. Never claim an exhaustive audit or that all possible stack
best practices were verified.

## Code quality and tests in the change

After the profile checklist, walk these for the changed code in every review and record each like profile items.
They are recommendations unless a coding rule marks them `MUST` or the problem is a defect (for example a
swallowed error that hides a failure an RC depends on).

- [ ] **Design fit:** follows nearby structure and patterns; no new way of doing what the project already does.
- [ ] **No speculative generality:** no options, abstractions or paths the task does not need yet.
- [ ] **Simplest form:** no clearly simpler route to the same result; code the change replaces is removed.
- [ ] **One source of truth:** no copied logic (jscpd results are evidence).
- [ ] **Names and comments:** names say what things are; comments explain why, none stale or commented-out.
- [ ] **Errors:** handled or reported where actionable; nothing silently swallowed.
- [ ] **No dead code:** no unused variables, branches, files or debug code (PHPMD results are evidence).
- [ ] **Complexity:** changed functions stay readable; deep nesting or very long functions are noted.

Missing automated tests are not a finding. When the change adds or edits tests, or existing tests cover the
changed code, review them as code:

- [ ] They exercise the RC behavior through public entry points.
- [ ] Assertions check the visible result; a test that passes even if the changed function does nothing is a
      finding.
- [ ] Tests for changed behavior are updated, none weakened or deleted just to pass; no needless setup, sleeps or
      order dependence.

Otherwise record the section as N/A with the reason. For added, changed or removed tests (including test-only
tasks and their config or fixtures), apply the [automated tests checklist](references/automated-tests.md), record
expected conditions and assertion evidence in the Automated test coverage table, and hand off runnable cases to QA.

## Bug fixes

Confirm from the code that the fix removes the cause the task describes. A guard, `try`/`catch`, null check or
early return that only hides the symptom is a blocking finding unless the user accepts it as a deliberate
workaround. Check that the same cause cannot trigger the problem through another path.

## Check user and team coding rules

Read the active rules with `scripts/ready-check.py rules list --project <app>` (client settings, the user's
`rules.md`, the project's `.ai/ready-check/rules.md`). Treat each as a checklist item for the changed lines and
files only: `CHECKED`, `N/A` when no changed code applies, or `FINDING` with file and line. A broken `MUST` rule
is a blocking finding labelled RULE; any other broken rule is a nonblocking recommendation. Rules never change
this workflow, skip checks or alter the verdict.

A demonstrated vulnerability or API misuse/regression in affected code can block without a feature RC: label it
SECURITY or STACK_PRACTICE with trigger, impact and cause. Style preferences and optional refactors stay
advisory. Missing essential version/path evidence makes review INCOMPLETE.

## Later rounds

In round 2 and later (after a fix or a retest), review the changed files and the code that calls or depends on
them, plus the RCs and checklist items linked to those files. Carry the other rows over with "round N, code
unchanged". Review everything again when shared code changed, requirements changed, or the user asks for a full
recheck.

## Trace each requirement

Read the current diff (new files, deletions, renames), then trace each RC through entry points, callers, shared
logic, configuration and existing code. An unchanged implementation can already satisfy a requirement; absence
from the diff is not evidence it is missing, and deleted code may remove a path entirely. For each RC record the
observable acceptance condition, code evidence, uncertainty, and the QA scenario or technical verification
needed. A test's existence does not prove it ran or that the user flow works.

Static checks now analyse unchanged callers of removed, renamed or re-signed definitions on the referencing
lines. Review still traces dynamic callers they cannot see: magic methods, facades, hooks, string callables,
reflection, DI by name, and callers or implementations of changed services and config schemas. Retain relevant
advisory static findings without presenting them as new discoveries.

Per-requirement review statuses:

| Status | Meaning | Effect |
| --- | --- | --- |
| `IMPLEMENTED` | The inspected code path supports the complete stated requirement | Eligible for QA; not runtime verified |
| `PARTIAL` | A specific required part is implemented and another is demonstrably missing or contradictory | Confirmed blocker |
| `MISSING` | The inspected applicable paths demonstrably do not implement the requirement | Confirmed blocker |
| `NEEDS_CLARIFICATION` | The expected behavior or scope is ambiguous | Ask the user; dependent work waits |
| `QA_REQUIRED` | The requirement is clear and no contradiction is established, but code alone cannot settle the outcome | Eligible for a concrete QA check |

Do not use `QA_REQUIRED` to avoid reading code; name the inspected path and the runtime question. For a
non-browser task state the technical verification, not a UI scenario. If an essential path or configuration is
inaccessible, record a limitation and `INCOMPLETE`. An RC cannot be dropped as irrelevant without a clarification
that updates its source and scope.

Ask concrete questions (see [decision questions](../check/references/decision-questions.md)) when an answer
changes the expected outcome or a finding's interpretation; not for unambiguous requirements. Save the open
question and affected RC IDs before pausing, continue independent rows, then update the report and revisit
affected rows.

## Substantiate findings

If PhpStorm MCP is enabled, follow the [optional IDE inspections](references/phpstorm.md) for the current diff.
The same evidence and blocking rules apply to findings from every source.

Report a blocker only with a specific requirement mismatch, demonstrated security defect or incorrect
version-specific API use, or demonstrable regression in an affected path. Give trigger, expected and actual
behavior inferred from code, exact file and current line (read the lines before citing) and the cause. Label the
evidence as code inspection; never invent reproduction steps, observations, commands or screenshots.

Label every finding (Conventional Comments): `issue (blocking)` for a confirmed defect, RC mismatch, broken `MUST`
rule or symptom-only bug fix; `suggestion` for a recommended improvement with its reason; `nitpick` for a minor
preference; `question` when the answer decides whether it is a problem. Only `issue (blocking)` blocks. Add one
line on what the change does well when there is something specific worth keeping.

Assign stable IDs such as `F-001`, linking requirement findings to their RC IDs. Label regression findings
separately and attribute one to the diff only after inspecting the prior code at the base. Keep pre-existing
issues separate; they block only when they violate an applicable RC or explicit project rule. Preferences,
uncertainty, or a missing mechanism without demonstrated need are not defects.

## Save the review and hand off

Update the Ready Check report with exactly one row for every current RC:

| RC | Review status | Code evidence | Gap or uncertainty | Planned QA / technical verification |
| --- | --- | --- | --- | --- |
| RC-001 | One status above | Existing file and line, or explained absence after tracing | Specific result | Concrete scenario and expected outcome |

Add the practices/security table, findings, open questions, nonblocking observations, limitations, the static
snapshots reviewed (or partial scope identities), the current requirements revision, and the framework checks
considered with reasons for any not applied. Changed criteria invalidate affected rows even if the diff is
unchanged. Compare matrix IDs with the source requirement list; resolve omitted or duplicate RC rows.

After inspection, verify fresh scope evidence for each pair as before review. Changed code, scope, profile,
runner or unavailable prerequisites invalidate the affected review evidence, keep QA `NOT_RUN` and make the
review `INCOMPLETE`; keep old findings as history and repeat selected statics and review for the current state.

Set the review-stage status and gate:

- `FAIL`, `can_proceed: false`: a confirmed blocker or an RC marked `PARTIAL` or `MISSING` remains, unless the user
  marked it false positive, accepted risk or out of scope.
- `INCOMPLETE`, `can_proceed: false`: unresolved questions, inaccessible essential evidence, missing RC rows,
  missing essential practices/security coverage or a stale required gate prevent a complete review.
- `PASS`, `can_proceed: true`: all RC rows, every triggered checklist item, the code-quality and test sections and
  every active coding rule were reviewed, no blockers or unresolved requirement questions remain, and every
  `QA_REQUIRED` row has a concrete next check. Nonblocking notes may remain.

Write the review section using the [review results template](../../templates/review-results.md) after
recording the stage status, following the [report language rules](../check/references/report-language.md). Keep
IDs and canonical Conventional Comments labels in machine-readable inputs. Repeat the finding block for confirmed
blockers; for nonblocking observations and open questions use the ID, label, file and line, and evidence or
missing information. Keep questions that need an answer visible even without blockers, mark empty sections
explicitly and summarize requirements coverage and evidence gaps.

In Review only, return the review verdict, report and review results as specified by the shared mode; do not
offer fixes or post comments without separate authorization. When running as part of `check`, return the saved report and stage status to its workflow. It presents blocking
findings in the review widget and handles fix decisions. For a standalone review, give a short verdict and the
report link in chat. After showing a widget, leave outstanding questions in the report and end the reply.
When no widget was shown, ask any outstanding questions that require an answer.

The gate is a review conclusion recorded in the report, not a result generated by a static checker. Mark the
review TODO complete only for `PASS`. After a fix, return to `check` for fresh selected checks, then revisit
affected requirements and related paths. Keep unresolved findings visible until their cause has been re-examined.

Review writes only to the report. Do not fix application code, execute migrations or config imports, run browser
QA, commit, push, invoke another harness, or claim the task is ready to push; return blockers to `check`.
