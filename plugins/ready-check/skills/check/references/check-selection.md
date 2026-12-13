# Check selection

Record the selected stages before running checks. Use the [scope-specific offer](check-offer.md) and reuse an
explicit choice already in the conversation. An unqualified `check` request or a plain yes to the offer means
`full`. A later instruction to narrow or expand the selection updates the report.

| Choice | Stages |
| --- | --- |
| All / `full` | `static`, `review` (requirements, framework/stack practices and security), `qa` |
| Lints / statics | `static` |
| Code review / security | `review`, including version-aware framework/stack practices and security from the applicable profiles |
| Behavioral QA | `qa` for applicable browser, mobile, desktop, API, CLI and CI outcomes, with an approved scenario plan |

Accept explicit combinations. Every applicable stage with all applicable coverage is full validation; a stage that
does not apply is `N/A` with a reason, not `NOT_SELECTED`. A user naming only a QA kind (such as Playwright QA)
leaves other applicable QA kinds outside the verdict, which makes the result partial. Never silently narrow a
failing full run to obtain success; keep known findings and explain scope changes. Run selected stages in static,
review, QA order; a selected earlier stage's failure or incompleteness blocks later selected stages. Unselected
stages are `NOT_SELECTED`, never PASS or N/A, and are not waived gates. A standalone review or QA does not require
installing or running unselected linters.

The [QA mode](../../qa/SKILL.md#1-check-the-gates-and-the-round) sets the depth of QA, not the verdict: a passed
Smoke QA counts like Full. Scenarios the user skipped in the approved plan and findings the user marked false
positive, accepted risk or out of scope do not make the check partial. If the user later asks for Full QA, keep
the Smoke results and continue with a new Full QA plan.

## Partial scope and freshness

In a partial run without statics, save read-only scope evidence in the reports directory for each applicable pair:
application, profile/version, framework version, HEAD, base, merge base, runner/config, mode (`--base` or
`--commits` with SHAs), changed paths, the complete tracked diff including staged/unstaged changes, and content
hashes of new non-ignored files (Git and standard-library hashing). Record unavailable facts; missing essential
source/runtime correspondence makes that selected stage INCOMPLETE. This identity is not a static pass.

Compare it before and after each selected stage and on resume; code, scope or config changes invalidate dependent
results. With statics selected, use their doctor/snapshot identity instead. Unavailable unselected static tools do
not block standalone QA or review; tools a selected verification needs still do. QA also checks the current
running code, assets, config and data.

## Continue after incomplete statics

When required statics are `INCOMPLETE` and the cause remains after any applicable recovery, show the reason and
evidence and offer, via the [native question flow](decision-questions.md): rerun statics after fixing the
prerequisite, continue the remaining selected stages as a partial check, or stop. Continuing needs the user's
explicit choice and applies to incomplete statics only; a confirmed blocking finding still counts toward
`BLOCKED`.

Keep the initial selection and static attempt (`INCOMPLETE`, JSON, log) in the report with the user's decision and
the new selection. Set statics to `NOT_SELECTED`, prepare the partial scope evidence above and use only those gates
for review and QA. Save the statuses with `summary --static NOT_SELECTED --static-attempt INCOMPLETE` when the
selection changes and as stages finish. Close the decision question, update the TODOs and point the next step to
the first outstanding gate. On resume reuse the decision for the same scope and revalidate source and runtime
identity.

## Result boundaries

`BLOCKED` is a confirmed blocker; `INCOMPLETE` is missing required evidence in the selected scope. When selected
partial stages succeed, use `PARTIAL CHECK COMPLETE`, list what passed, all unselected stages and the remaining
limitations. Never say READY, fully validated or all checks pass for a partial selection. A justified
whole-stage N/A counts only for its stated scope. Only full scope with all current gates, review dimensions,
approved QA coverage (or reasoned whole-stage N/A) and no unresolved required question can produce READY.
Keep the partial verdict and unperformed checks in the task report and chat. After a successful partial run offer the
[remaining checks or delivery](final-result.md#continue-a-successful-partial-run).

When the user selects more checks, update the selection in the same report and run only the chosen stages. Carry
completed results forward only if the diff, requirements, profile, runner and relevant runtime still match. When
newly selected statics precede carried review or QA, verify equivalent scope and require the current static gate to
pass first. If earlier results are stale or lack equivalent evidence, explain why and get a decision before
rerunning. A previously omitted QA scope still needs plan approval. When the selection now covers all applicable
checks, combine all results under the full-workflow gates.
