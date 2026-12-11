# Ready Check report template

Follow the [report language rules](report-language.md), keeping the HTML comment's keys and values as is. Replace
bracketed fields with known facts or an explicit unknown and maintain the same report as answers arrive.

```markdown
# Ready Check

<!--
task_id: [Task ID from the reports command]
Round: [1 for the first run, increment after each fix or retest]
Verdict: [INCOMPLETE, BLOCKED, PARTIAL CHECK COMPLETE, or READY]
Requirements revision: [Positive integer, increment when criteria or exclusions change]
QA plan revision: [Positive integer once planned, increment for a material plan change]
QA mode: [smoke or full after selection]
-->

**Result** [Translated verdict and round]
Reason: [Open questions, findings, missing prerequisites or verified coverage]
Report: [Absolute report path]

## Task

[Requested outcome and source, or unknown]
- **Requirements revision** [Show this label in the report language]

## Scope

- Check selection: [full, or selected stages and source of the choice]
- Scope change: [If narrowed: initial selection, decision, current selection]
- Unselected stages: [NOT_SELECTED stage names]
- Repository root: [Path or unresolved]
- HEAD: [Commit or unavailable]
- Mode: [`--base <ref>` or `--commits` with the task SHAs]
- Base ref: [Ref, or n/a in commits mode]
- Merge base: [Commit or unavailable]
- Changed files: [Paths, including new files, deletions and renames]
- Outside scope: [Uncovered changes, `uncommitted_outside_task`, exclusions]

| Profile / version | Application root | Runner | Detection or config evidence | Affected paths / exclusion reason |
| --- | --- | --- | --- | --- |
| [ID and version] | [Repository-relative path] | [Configured and effective if different] | [Markers or config] | [Paths, or exclusion reason] |

## Static checks

Stage status: [NOT_SELECTED, NOT_RUN, PASS, FAIL, INCOMPLETE, or N/A]
Prior static attempt: [If narrowed after incomplete statics: status, reason, JSON, log]

| Profile / application | Status | Snapshot or partial source identity | Doctor / static JSON | Checks, findings and prerequisites |
| --- | --- | --- | --- | --- |
| [One row per applicable pair] | [Status and reason] | [Snapshot or Git/diff/untracked and config identity] | [Evidence paths] | [Results, finding IDs, missing tools] |

## Task requirements

| ID | Requirement | Source | Actor / condition / action | Acceptance condition | Verification method | Clarity |
| --- | --- | --- | --- | --- | --- | --- |
| RC-001 | [Requested behavior] | [Task text or human answer] | [Concrete context and trigger] | [Observable outcome] | [Planned check] | DRAFT or DEFINED |

## Proposed regression checks

[Suggested by the diff; separate from requirements]

## Requirements review

Stage status: [NOT_SELECTED, NOT_RUN, PASS, FAIL, or INCOMPLETE]
Can proceed to selected QA: [false until preceding selected gates are current and successful]
Reviewed static snapshots: [Identity by profile/application or not yet reviewed]
Reviewed requirements revision: [Revision or not yet reviewed]
Current scope evidence: [Fresh doctor JSON, or partial source evidence]

| RC | Review status | Code evidence | Gap or uncertainty | Planned QA / technical verification |
| --- | --- | --- | --- | --- |
| RC-001 | IMPLEMENTED / PARTIAL / MISSING / NEEDS_CLARIFICATION / QA_REQUIRED | [Current file and line or explained absence] | [Specific result] | [Concrete scenario and expected outcome] |

### Framework/stack practices and security

Versions: [Framework, runtime and component versions; sources and discrepancies]

Size: [Changed lines, generated files skimmed, parts reviewed when above ~400 lines]
Change types: [Types and the paths that triggered them]

| Profile / application | Section / item | Version / official reference | Code evidence | Result | Finding / reason |
| --- | --- | --- | --- | --- | --- |
| [Profile ID and root, or shared guidance and affected roots] | [Checklist item] | [Applicable version/source] | [File and line] | CHECKED / FINDING / INCOMPLETE / N/A | [Specific result or N/A reason] |

Not triggered: [Section — reason, for example "I. Render and cache — no render output or templates changed"]

Code quality and tests: [Each item of the code-quality checklist and, when applicable, the tests checklist, with
evidence and CHECKED / FINDING / N/A; or "Tests: N/A — no tests in the change or project for this code"]

| Coding rule (source) | MUST | Code evidence | Result |
| --- | --- | --- | --- |
| [Rule text (client settings / user / team)] | yes / no | [File and line] | CHECKED / FINDING / N/A |

### Automated test coverage

[For changes to automated tests, their discovery or shared setup; execution evidence goes under QA.]

| Requirement or regression | Technique and test condition | Expected outcome | Test and assertion evidence | Coverage | Gap or question |
| --- | --- | --- | --- | --- | --- |
| RC-001 | [Relevant ISTQB technique and condition] | [Observable result] | [File and line of the case and assertion, or explained absence] | COVERED / PARTIAL / MISSING / UNRESOLVED | [Specific gap, linked finding or question] |

### Findings

[Label: issue (blocking) / suggestion / nitpick / question. Per finding: ID, RC or regression label, trigger,
expected and code-inferred actual behavior, file and line, cause, regression/pre-existing/unknown]

Done well: [One specific line, or omit]

### Review notes and limitations

[Nonblocking observations, inaccessible evidence, uncovered changes, reasons checks did not apply]

## QA

Stage status: [NOT_SELECTED, NOT_RUN, PASS, FAIL, INCOMPLETE, or justified whole-stage N/A]
Can proceed to final result: [false until QA coverage is current and complete with no blockers]
Checked static snapshots and requirements revision: [Identity by profile/application or not yet checked]
- **QA plan revision** [Show this label in the report language]
Plan approval: [PENDING / APPROVED / REJECTED; response, approved revisions and scenario IDs; not needed for whole-stage N/A or NOT_SELECTED]
Task type and source: [Feature acceptance, or bug trigger, corrected expectation and regressions]
Time: [Execution start/end or not run]
Environment: [Target URL, runner, fixture or CI run; data and revision identity]
Browser execution: [If applicable: runner and specs or interactive mode, browser/version, viewport, approved fallback]
Mobile target: [If applicable: app ID, build, platform, device and OS, tool]
Desktop target: [If applicable: build, platform, window, interaction method]
Recording approval: [Scenario IDs, method, footage kind, user's approval, or no video]
Design reference: [If applicable: Figma node or export, version, viewport, variant, state]
Risk map: [Changed areas with likelihood × impact (H/M/L)]
Role sessions: [Test roles and isolation; no credentials or login links]
Browser readiness: [Launch/navigation evidence, missing dependency, or reasoned N/A]
Scope evidence: [Before/after doctor JSON paths and runtime correspondence checks]
QA gate evidence: [qa-gate output path for the approved plan, or why no scenario applies]

| Scenario | Kind | RC / regression | Required, risk | Technique | Oracle | Depends on | Role and preconditions | Steps | Expected | Actual | Status (round) | Evidence / time |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| QA-001 | Browser / Mobile / Desktop / API / CLI / CI | RC-001 | [Required/optional, H/M/L and why] | [Boundary values, state transition…] | [RC expected result or HICCUPPS item] | [Profile/root pairs and files/components] | [Context] | [UI actions, request, command or job] | [Observable outcome] | [Observed outcome, failed attempts and retry, or not run] | PASS (round 1) / FAIL / INCOMPLETE / NOT_RUN / N/A | [State evidence, action journal, video by attempt or limitation, time] |

### QA evidence

[Per scenario ID, embed each decisive screenshot as a Markdown image and link each recording, replay or journal,
with paths relative to this report under evidence/, never as code spans; or None]

### Exploratory session

Charter: [Explore <area> with <roles/data> to discover <risk>; action budget]
Covered: [What was varied, along SFDPOT where relevant]
Bugs / issues / questions: [F IDs, observations, open questions, or None]

### Accessibility

axe: [Pages/components scanned, rule set, violations with impact and whether the element is part of the change]
Manual: [Keyboard access, focus order and visibility, labels, readable errors]
Limits: [Automated rules cover only part of WCAG; what was not checked]

### RC verification coverage

| RC | Acceptance conditions | Scenario / technical evidence | Result / remaining gap |
| --- | --- | --- | --- |
| RC-001 | [All conditions] | [Executed scenario IDs or current technical check evidence] | [Verified, failure, or incomplete condition] |

### QA findings

[Continue report-wide F IDs: RC or regression, oracle, severity, blocking status and reason, actor and
preconditions, safe reproduction steps, expected/observed, evidence, limits, attribution, code cause only if
inspected. Keep questions, pre-existing issues and suggestions distinct.]

### QA limitations and test data

[Untested roles/flows/environments, technical replacements for browser-inapplicable criteria, created or
modified data IDs, remaining cleanup and its scope, or None.]

## TODO

- [ ] Establish the task and resolve requirement ambiguities.
- [ ] Resolve the application roots, diff scope, and applicable profiles.
- [ ] Run static checks.
- [ ] Review RC implementation, version-aware framework/stack practices and security using the applicable profiles.
- [ ] Show QA requirements/scenarios and obtain explicit approval of the current plan.
- [ ] Run applicable QA scenarios.
- [ ] Produce the verdict and complete the selected delivery action if applicable.

[Persisted copy of the harness task list; keep in sync. Unselected stages stay NOT_SELECTED, not ticked.]

## Open questions

[Question, affected criteria or step, and what the answer changes; or None]

## Decisions

[Human answers and what they clarify; fix offers with the chosen side, finding IDs and files changed]

## Verification

- Doctor: [NOT_RUN, or status and JSON path; not proof that code passed]
- Static checks: [NOT_RUN, or status, JSON path, per-check findings, logs]
- Requirements review: [NOT_RUN, or stage status, findings and matrix coverage]
- QA: [NOT_RUN, or result, coverage, evidence; reason if N/A]
- Delivery: [NOT_REQUESTED, DECLINED, DRAFTED, CREATED, ALREADY_EXISTS or FAILED; record any commit/push performed]
- Destination repository, source and target branches, PR/MR URL: [if applicable]

## Commit and PR/MR (English)

Commit message: [Proposed or used message from the effective commit template, or NOT_RUN]

PR/MR title: [Supported concise title, or NOT_RUN]

[English body from the effective PR template (default: Summary, How to verify (QA), optional Limitations), or NOT_RUN]

## Next step

[Resolve a question, fix and rerun affected stages, perform QA, or review delivery]
```
