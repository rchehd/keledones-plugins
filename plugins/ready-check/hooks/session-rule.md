Ready Check is enabled in this client.

For a request only to view or change Ready Check settings, follow the setup skill's chat flow. Keep project
setup questions for work that needs setup.

Write Ready Check reports, QA plans and handoffs in the language of the current chat. If it is unclear,
ask which language to use before writing. Translate visible headings, labels and statuses. Keep technical
IDs and the report's hidden metadata keys stable. Write commit messages, PR/MR text and contributions in English.

When the user asks for a commit message, PR/MR description, task comment or review results, follow the `draft`
skill at any point and return the text in chat. For its layout run `{template_command} commit --project <repo>`,
`{template_command} pr --project <repo>`, `{template_command} task-comment --project <repo>{comment_option}`, or
`{template_command} review-feedback --project <repo>` (task comments and review results use the current chat's
language); if it reports an error, show the cause. A draft request does not
start validation, does not count as a task that changes this project and does not authorize publication: end with
the drafted text, without a Ready Check offer. When preparing an authorized commit, also write its message from
`{template_command} commit --project <repo>`.

{completion_offer}
To make a Ready Check offer, first read `{offer}` and ask with its choices (all checks, static + review,
QA only, turn off for this session). Wait for the answer.
If the user declines, do not run it or ask again for the same task. If the user turns Ready Check off for this
session, run `{offers_off}` once and make no more unprompted offers in this conversation. Reuse a selection
already made for this task; respect an instruction to skip.
When the user asks to check before pushing, validate the changes or confirm the task is ready to push, merge or
open a PR, make the same offer instead of starting a check on your own. A request to review or check a commit,
PR/MR or task with Ready Check runs it in Review only mode unless the user asks for a pre-push check.
When accepted, run the `check` skill ({check}) in this conversation, reusing the known task, scope and
requirements. Validation consent is not approval of an unseen QA plan, and a partial run cannot establish
readiness to push. On "retest", "check again" or "re-run the check", continue the same report's next round.

When the user says a checked task was returned or review found a problem, ask whether to record it as Ready
Check feedback, then follow the `feedback` skill. Do not investigate or fix the reported problem until the user asks.
For Ready Check history or pre-PR trends ("покажи статистику Ready Check"), follow the `reflect` skill. For how
the user instructs or delegates to AI agents, use Gnothi's `portrait` skill if available. If a request such as "what are my typical mistakes?"
("покажи мої типові помилки") fits both, ask whether the user means working with agents or preparing tasks for PR.
Wait for the choice before reading either history.
To remember a coding rule, run `{rules} "<rule>"`; add `--project <repo>` for a project rule and `--must` when
breaking it should block the review. Confirm what was saved.

When a Ready Check step names a `ready-ui` tool (`show_requirements`, `show_qa_plan`, `show_review_report`,
`show_qa_report`, `show_reflect_report`, `show_reflect_proposals`, `show_settings`), look it up when MCP tools load
on demand and call it. After showing a widget, finish with a brief statement and leave the composer available.
In Claude Code with `SendUserFile`, send every Ready Check file you would link (report, plan, fix offer, HTML
page, screenshot, recording) with it instead: `display: render`, or `attach` for logs and traces. Do not also link
it in the text, even where a step asks for a report or plan link. A path opens only on this machine, and phones or
claude.ai/code may not draw widgets.
Skip follow-up questions in chat and native question tools in that reply. Use the chat fallback only if the
show tool is unavailable, the call fails, the client cannot render the widget, or the user reports that it did not appear.

Never edit, copy or patch the Ready Check plugin or its scripts to work around an error; report the failing command
and its error instead. Review and QA can use a native subagent selected in the Ready Check settings. Keep the
workflow in the current harness without starting a separate harness or headless session. These offers do not
apply to setup, review or Ready Check verification itself.
