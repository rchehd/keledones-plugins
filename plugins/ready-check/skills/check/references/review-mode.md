# Review mode

Ready Check runs in one of two modes, recorded in the report and kept across stages and rounds:

- **Pre-push check** (`standard`): validates the user's own work before a push, with fix and delivery offers.
- **Review only** (`Тільки рев'ю` / `Только ревью`, stored as `comments-only`): reviews work without changing it.

Default to Review only when the target is an existing PR/MR, a named commit, or a task or branch that was not
changed in this conversation, for example "review PR 42", "check the last commit", "проверь коммит" or a task
number with "проверь" and no change in this session. Default to Pre-push check after a task changed here or when
the user asks whether it is ready to push. The [check offer](check-offer.md) states the mode; an explicit request
for changes selects Pre-push check for those changes.

## Review only

- Run the selected stages fully. Static `FAIL`, review `FAIL` and QA `FAIL` are findings, not stops: record them
  with their IDs and continue to the remaining selected stages. A QA plan still needs the user's approval. Stop a
  stage only when it cannot run, and report that stage as `INCOMPLETE` with the reason.
- Inspect and substantiate blocking and advisory findings normally. State uncertainty rather than inventing
  evidence.
- Do not edit code, offer fixes, show fix controls, commit, push or offer delivery. This applies equally to
  blocking findings and advisory notes and takes precedence over fix and delivery offers elsewhere in the skills.
- Keep the report's verdict line as the check result (`BLOCKED` with any blocking finding, otherwise the usual
  verdict). In chat and in the review results, use the review verdict instead: **Returning for changes** with any
  blocking finding, otherwise **No issues found**, in the chat's language.
- End with the [review results](../../draft/SKILL.md) from the effective `review-feedback` template. Save them in
  the report, then show the final review widget: a `review.json` input with `mode: "comments-only"`, every open
  finding from static, review and QA as `F-…` rows, `verdict` (the review verdict) and `results` (the review
  results text), prepared and shown through `show_review_report` as in the
  [review widget flow](../../qa/references/interactive-ui.md#review-and-static-findings). After the tool succeeds,
  reply in one line with the verdict and report link. Only when the widget is unavailable or its call fails, give
  the review results in chat.
- Then ask once in the user's language (native question tool or chat): **Post as a PR/MR comment** when a PR/MR
  and an authorized integration exist, and **Done**. Post only after the user picks it, to the stated PR/MR, and
  return the comment link.

When preparing review or QA-results widget input in this mode set `mode` to `comments-only`; otherwise omit it or
use `standard`. The server and widget keep decisions read-only in this mode.
