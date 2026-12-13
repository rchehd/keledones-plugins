# Decisions during Ready Check

Show the facts and evidence the user needs before asking. Keep the question short, name what it applies to (round,
revision or finding IDs) and use the user's language for both.

After showing any Ready Check widget, finish the reply with a short statement and leave the composer available.
In Claude Code with `SendUserFile`, also send the report or plan file the show tool names with
`display: render` and leave its link out of the text, since the phone app and claude.ai/code may not draw widgets.
Skip follow-up questions in chat and native question tools in that reply. Use the chat fallback only if the show
tool is unavailable, the call fails, the client cannot render the widget, or the user reports that it did not appear.
A widget may put its decision in the composer as a draft for the user to send. That handoff uses the widget flow.

## Show before approval

Open the requirements or QA plan widget with the actual current criteria or scenarios visible and actionable.
When it opens, direct the user to its approval controls and include the report or plan link in the final reply.
In the chat fallback, put the full readable list and explicit approval choices in the same standalone final chat
message and wait. For each RC show
its ID, actual requirement, and acceptance criterion or unresolved condition. For each QA scenario show its ID,
key action or steps, expected result, required or optional status, and recording decision when applicable. Link the saved
report for detail. Prior text, IDs alone, or a link alone do not satisfy this requirement. Reserve native
question forms for other decisions so these approval messages and the composer stay visible.

When clarifying a specific drafted RC, show its exact wording and unresolved condition before the question. Early
independent discovery questions may still be asked before a draft exists.

- QA-plan approval: show the current plan, round, revision, effective scope, recording choices and their scenario
  IDs. Resolve questions that change eligibility, expected behavior or execution before presenting the plan.
- Fix offer: show every covered finding with ID, cause, impact and evidence. For
  static or review findings give file and line; for QA findings the scenario ID, minimal reproduction,
  expected/actual result and the decisive observation or artifact link.
- Prerequisite or scope decision: show the blocked stage, the reason and how each choice affects the run. Defer
  optional questions unrelated to the pending approval.

## Long context

Fix offers whose findings do not fit in a few lines have long context. Clients can hide
text written just before a question form (Claude Code while `AskUserQuestion` is open, Cursor's `AskQuestion`
turns, Codex messages between tool calls), so put it where the form cannot cover it: save it as Markdown in the
task directory (for example `fix-offer-round-<N>.md`), then:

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
other unrelated short decisions. If the tool is unavailable or cannot display the question, ask the
same question with the same options in chat and wait. A skipped or dismissed required decision stays pending until
the user answers explicitly.
