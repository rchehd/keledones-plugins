# Decisions during Ready Check

Show the facts and evidence the user needs before asking. Keep the question short, name what it applies to (round,
revision or finding IDs) and use the user's language for both.

For QA plan approval and review fix offers, use the [widget flow](../../qa/references/interactive-ui.md)
when the corresponding MCP App is available. The widget shows the context and collects the decision.
Use the question and chat flows below for decisions outside the widget and when a widget cannot be opened.

- QA-plan approval: show the current plan, round, revision, effective scope, recording choices and their scenario
  IDs. Resolve questions that change eligibility, expected behavior or execution before presenting the plan.
- Fix offer: show every covered finding with ID, cause, impact and evidence. For
  static or review findings give file and line; for QA findings the scenario ID, minimal reproduction,
  expected/actual result and the decisive observation or artifact link.
- Prerequisite or scope decision: show the blocked stage, the reason and how each choice affects the run. Defer
  optional questions unrelated to the pending approval.

## Long context

QA-plan approval, and a fix offer whose findings do not fit in a few lines, have long context. Clients can hide
text written just before a question form (Claude Code while `AskUserQuestion` is open, Cursor's `AskQuestion`
turns, Codex messages between tool calls), so put it where the form cannot cover it: save it as Markdown in the
task directory (for example `qa-plan-round-<N>-rev-<R>.md` or `fix-offer-round-<N>.md`), then:

| Client | Show the context | Ask |
| --- | --- | --- |
| Claude Code with `SendUserFile` (desktop app, Remote Control) | Send the file with `display: render`; two-line summary in the message | `AskUserQuestion` |
| Claude Code without `SendUserFile`, Codex, Cursor | Post the full context as the turn's final message | In the same message as a short numbered list; end the turn and wait for the reply |

Link the saved file under the context.

## Short decisions

Post the context, then call the client's native question tool: Cursor `AskQuestion`, Claude Code
`AskUserQuestion`, Codex `request_user_input` or `request_user_input_async`. Codex exposes `request_user_input` only
in Plan mode unless `default_mode_request_user_input` is enabled, and the async variant only for models that
support it; Cursor's Auto can route to a model without `AskQuestion`.

Ask one decision at a time; use several fields in one form only for independent choices of the same step, such as
plan approval and optional recording consent. If the tool is unavailable or cannot display the question, ask the
same question with the same options in chat and wait. A skipped or dismissed required decision stays pending until
the user answers explicitly.
