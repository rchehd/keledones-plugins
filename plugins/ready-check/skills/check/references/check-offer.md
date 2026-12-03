Use this offer for completed tasks and natural-language requests for validation. Reuse the known task, changed
paths, behaviors and applicable profiles; if needed inspect the scoped diff and run read-only
`scripts/ready-check.py profiles --project <repo>`. A stack elsewhere in the repository does not determine checks
for this task. Do not run validation or install tools while making the offer.

Post the actual scope and ask one question in the user's language through the
[current client's question tool](decision-questions.md), naming the scope in short labels. A yes/no question alone
does not meet this offer.

- Claude Code: single-select `AskUserQuestion` with four options: **All checks** (static, review and QA),
  **Static + review**, **QA only** and **Turn off for this session**. The UI adds Other and Skip; say that Other
  takes anything else, such as "static only" or "review only".
- Codex (`request_user_input` or `request_user_input_async`) and Cursor (native tool): list **All checks**,
  **Static + review**, **Static only**, **Review only**, **QA only**, **Skip** and **Turn off for this session**;
  take other combinations as free text. With no question tool, list these in chat and wait.

When QA does not apply, drop **All checks** and **QA only** (Claude Code shows **Static + review**,
**Static only**, **Review only**, **Turn off for this session**); **Static + review** is then the full run, with QA
recorded as `N/A` and the reason. Omit any other inapplicable stage.

Ask the [mode](review-mode.md) in the same call as a second question: **Pre-push check** and **Review only**,
with the mode that fits the target first and marked recommended. Where the client asks one question at a time,
name the inferred mode in the scope line and accept a correction instead. A request that already names the mode
("just review", "проверь перед пушем") skips the mode question.

**Skip**, "not now" or dismissal declines this task only. **Turn off for this session** means no more Ready Check
offers in this conversation, even after an end-of-turn reminder; run the `offers off` command from the session
context once so the reminder stops. A check the user asks for still runs.

Choose QA options from the task's outcomes: CI QA for workflow-only changes, CLI QA for a changed CLI flag, API QA
for API-only changes, Playwright plus API QA for a web flow with its API, native mobile QA for device behavior. If
browser tests are the deliverable, name the project runner ("Run changed Cypress specs"). If only static analysis
and review are evident, offer those. If the scope is unclear, offer the same choices and resolve consequential
scope questions after consent. An unqualified yes means all applicable checks; an explicit subset stays scoped. The
QA plan needs separate approval when scenarios apply.
