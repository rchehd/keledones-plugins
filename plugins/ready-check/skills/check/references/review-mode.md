# Review mode

Select **Comments only** (`Лише коментарі`) when the user asks to review an existing PR/MR without asking for
changes. The user can explicitly select it for Ready Check or standalone review; an explicit request for changes
selects the normal fix workflow. Record the chosen mode in the report and retain it across stages and rounds.

In Comments only, inspect and substantiate blocking and advisory findings normally. End with the verdict, report
link and the [review feedback](../../draft/SKILL.md) draft: actionable items identifying the current file and line,
trigger, consequence and recommended correction. State uncertainty rather than inventing evidence. Do not edit code, offer fixes, show
fix controls, commit, push or offer delivery. Do not post comments to the PR/MR without separate explicit
authorization. A later explicit request for changes can select the normal workflow for those changes.

When preparing review or QA-results widget input in this mode set `mode` to `comments-only`; otherwise omit it or
use `standard`. The server and widget keep decisions read-only in this mode. This rule applies equally to
blocking findings and advisory notes and takes precedence over fix and delivery offers elsewhere in the skills.
