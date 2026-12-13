# Ready Check interactive reports

## QA plan and approval

Save `qa-plan-round-<N>-rev-<R>.md` as specified in the QA skill. Prepare a JSON view of the same plan beside
it, for example `qa-plan.json`, with `locale`, `title`, `round`, `qa_plan_revision`, `requirements_revision`,
`qa_mode` (`smoke` or `full`), and `scenarios` in plan order. The widget shows `qa_mode` as a separate field. Include the tested scope and
omissions in `coverage` and `limitations`. Copy the scenario IDs, titles, required flags and reasons, steps, expected
results, `purpose` (why the scenario matters), evidence and proposed recordings from that plan. Separate exact
commands, environments and linked requirements from the expected behavior. When video is proposed, include its
description as `recording`, the relevant `recording_scope`, and `recording_required: true` only for mandatory proof.
The widget has labels for English, Ukrainian and Russian (`en`, `uk`, `ru`); for another language copy the `en`
object from [the QA plan labels](../../../ui/qa-plan-labels.json) into the input's `labels` and translate every
value, keeping keys.

```text
<python> <plugin>/scripts/ready-check.py ui prepare --project <repo> --task <task-id> --view qa-plan --input qa-plan.json
```

Call `ready-ui` tool `show_qa_plan` with `project` and `task`, looking it up first when MCP tools load on demand.
On success, finish the turn with the Markdown plan link and one short sentence inviting approval or changes
in the widget. Keep the scenarios, environment, test data and recording details in the widget and the file.
Leave the composer available for widget handoffs. Some clients put the decision in the composer for the user
to send. Use the full chat fallback only if the widget cannot be shown. [Show-before-ask contract](../../check/references/decision-questions.md#show-before-approval).
The widget lets the user skip optional scenarios with an optional reason, decide on proposed recordings,
approve the selection, or request a revision. Use the existing approval flow when the widget is unavailable.

For a widget follow-up from the user, read `ui decision --project <repo> --task <task-id> --view qa-plan`.
Match its task, round, plan revision, decision revision and action to the user message, and compare the scenario
and recording IDs when included. Confirm the requirements revision, QA mode and current scope before executing.
On approval, record the decision in the task report and use the saved decision revision in the
[QA gate](gate.md). Run only the saved selected IDs and record only the explicitly approved recording IDs.
Preserve skipped optional cases as `NOT_RUN`, with the reason when provided. An approval with no selected
scenarios runs no tests. If the user requests changes, use the saved feedback and the per-scenario `edits`
(the user's rewrite of each listed scenario) to write the next plan revision and repeat approval. A saved decision without a corresponding user message stays pending. The widget shows a
message to send manually when the host cannot send it.

If the widget hands off a user message with `View revision` and an approval or change request, read
`ui decision --view qa-plan` for the same project and task, saving a pending one first
([decisions handed to chat](#decisions-handed-to-chat)). Compare its current revision and the report's
round and scope with the message. Handle a matching submission as a chat decision, keeping the selected
and skipped IDs, skip reasons, and recording choices. For the gate, use the exact user reply as
`approval.answer`. If a decision is already saved, compare it with the message before using it.

## QA results

Record the current `Round: <number>` in the task report and prepare one `report.json` for that round. Write the
results in `report.md` using the packaged [Markdown QA template](../../../templates/qa-results.md): use the scenario data from
the Markdown export, replace remaining placeholders with verified results and
artifact links, keep section order and IDs, translate displayed status labels and captions to the chat language,
and repeat the scenario block by ID, failed cases first. Count every case once by recorded status. A failed case
gets its finding ID, impact, brief steps and decisive evidence; a case that did not run says why in the actual
result. Report RC coverage gaps, plan deviations, unresolved defects and remaining risks; mark empty sections
explicitly.

In `report.md`, include links to the selected screenshots, recordings and replays. The widget and local HTML
report use the same prepared results as the Markdown export.

### Prepare the results

Write a UTF-8 JSON input beside the existing report with `locale` set to the report language chosen from the
[conversation](../../check/references/report-language.md), for example `en`, `uk` or `ru`. The viewer has
labels for English, Ukrainian and Russian; for another language copy the `en` object from
[the QA labels](../../../ui/qa-labels.json) into the input's `labels` and translate every value, keeping keys.
Write every displayed title, expected and actual result, caption, video chapter, coverage note and limitation in
the report language. Include the QA mode in the title and use the gate's recorded `status`, coverage and remaining
risks. Follow the [report writing rules](../../check/references/report-language.md#write-for-the-person-making-the-decision)
for expected and actual behavior. Use `impact` for the consequence of a failure when known and `log` for the
raw output that supports a result. Keep scenario IDs, status codes and file paths as recorded. Copy each scenario's `kind` and
[`category`](test-design.md#coverage-categories) from its approved plan by ID (omit a field the plan lacks); the
viewer shows them under Technical details. When reopening a round, refresh the input if its text mixes languages
or puts raw output into the expected or actual result. Rewrite from the saved evidence and preserve the verdict.

This example uses English:

```json
{
  "locale": "en",
  "round": 1,
  "environment": "Test tenant · Chromium",
  "duration_seconds": 21.8,
  "scenarios": [{
    "id": "QA-001",
    "title": "Save the display name",
    "kind": "browser",
    "category": "user-flow",
    "status": "PASS",
    "elapsed": 3.1,
    "expected": "The saved name remains after reloading.",
    "actual": "The name remained after reloading.",
    "artifacts": [
      {"path": "evidence/round-1-saved.png", "title": "Saved state"},
      {"path": "evidence/round-1-save.webm", "title": "Save and reload",
       "chapters": [{"title": "Reload", "start": 2.5}]}
    ]
  }]
}
```

Include the measured wall-clock `duration_seconds` when available. Use seconds for a scenario's `elapsed`.
For failures include observed `steps` and the test's `location` when known. In `log` include up to about 20 decisive
lines of output (4,000 characters at most).

List only approved evidence files under `evidence/`, with distinct paths per round and attempt; chapter
positions are seconds from the start of the retained clip. Redact sensitive data. Link trace files, replay HTML
and logs from the local task report.

To show a regression or retest comparison, list both artifacts under the same scenario. Give them the same
`comparison.id` and mark their `comparison.side` as `before` or `after`. Use separate comparison IDs for
screenshot and recording pairs. Include two distinct files of the same media kind per pair. Leave other evidence
untagged. Use descriptive titles in the user's language and name the original round or attempt when relevant.
For a retest, pair the original failed evidence with the fresh evidence and keep both in their attempt directories.

```json
[
  {"path": "evidence/round-1/save.png", "title": "Save failed in round 1",
   "comparison": {"id": "save-screen", "side": "before"}},
  {"path": "evidence/round-2/save.png", "title": "Save succeeded in round 2",
   "comparison": {"id": "save-screen", "side": "after"}}
]
```

Save `report.json` beside the task report and prepare it once:

```text
<python> <plugin>/scripts/ready-check.py ui prepare --project <repo> --task <task-id> --view qa-results --input report.json
<python> <plugin>/scripts/ready-check.py ui markdown --project <repo> --task <task-id> --view qa-results
```

The Markdown export uses links relative to the task report directory. Resolve them for chat using the client's
file delivery format. Keep the existing task report as the record of the round, gate and decisions.

Preparing `qa-results` or `review` also saves `report.html` beside the task report and returns its path as `html`.
It is one page with the latest review and QA results, screenshots, logs and recordings, opened from disk without a
server. Screenshots and log excerpts are embedded, so the page also works when sent alone; recordings stay links. Some clients accept the widget but never display it, so always link this page too. Its decisions are copied
into the chat by hand, like a widget that cannot send messages.

### Open the report

Call the `ready-ui` MCP tool `show_qa_report` with the repository path as `project` and the
current task ID as `task`, looking it up first when MCP tools load on demand. The widget opens inline in MCP Apps clients.
Short supported recordings load when clicked and use the browser's media controls. Open a screenshot or a
comparison to enlarge it. On narrow views, switch between Before and After in the comparison preview. Use
the download icon beside each artifact to save its original file.

For failed scenarios the widget collects triage: fix, retest, false positive or accept risk. After showing it,
finish the reply without a question and wait for the user's decisions.

Below the widget, give the verdict in one short line and deliver the saved `report.html` and `report.md` as the full
report. In Claude Code with `SendUserFile`, send `report.html` with `display: render` instead of the links.
Use the harness's native workspace file link or [file-sharing tool](evidence.md#share-files-with-the-user).
Keep scenario tables, findings details, screenshots and recording links in the widget and file. If the widget
cannot be shown, include a brief summary of the decisive outcome with both report links and ask about any
outstanding fix decision. If the file cannot be saved, show the results in chat.

For SSH tool sessions, the widget carries small listed screenshots and recordings with the original result.
Open larger evidence through `report.md` using the harness's workspace file support.
When the user requests an HTML report and the harness browser can reach it, start the loopback server:

```text
<python> <plugin>/scripts/ready-check.py ui serve --project <repo> --task <task-id> --view qa-results
```

Open the printed URL in the harness's browser. The URL is local and time limited. Opening it does not rerun QA.
Prepare the latest round before creating a new link and report any preparation or server error in chat.

On a user message with `Task`, `Round`, `View revision` and QA rows, run
`ui decision --project <repo> --task <task-id> --view qa-results` (save a pending one first, as
[handed to chat](#decisions-handed-to-chat)) and match the task, round, revision and rows.
`fix`: hand those QA finding IDs to the `check` fix offer as approved; a new QA round then reruns them and
related cases. `retest`: start a new QA round for those cases without code changes. `false-positive` and
`accept-risk`: record each with `summary --disposition "QA-00X:<action>:QA:<reason>"`, then run the QA gate again. Investigate the original
round before reclassifying a result; prepare a comment through the draft skill with its separate publication
authorization.

## Review and static findings

Capture the source before inspecting code or running the static analysis that supplies the findings:

```text
<python> <plugin>/scripts/ready-check.py ui snapshot --project <repo> --view review
```

Record the returned `reviewed_source` and the reviewed requirements revision with the findings in the
report. To show a review fix offer inline, save an input such as `review.json` beside `report.md` and run:

In [Review only](../../check/references/review-mode.md), include `mode: "comments-only"` in review and QA
results inputs and do not offer fixes; the widgets remain read-only. The final review input also carries
`verdict` and `results` (the review results text), which the widget shows with a copy button.

```text
<python> <plugin>/scripts/ready-check.py ui prepare --project <repo> --task <task-id> --view review --input review.json
```

Use the actual `round`, `requirements_revision`, `reviewed_source`, localized `title` and `locale` (`en`,
`uk` or `ru`), review `status`, and `findings`. Each finding needs its `id`, `title`, `description` and
recorded `source`, `file` and `line` where available. Copy the `trigger`, `impact` and `expected` behavior
from the review report when known. Set `blocking` to match the review conclusion. Include `severity` (`critical`, `high`, `medium`,
`low`) only if substantiated. A `snippet` can show the relevant lines or a proposed diff as plain text.
Keep unified diff hunk headers when available so the widget can show the actual line numbers.
Set `fixable: false` on findings that the current fix offer does not authorize. Optionally include `checks`
as `{name, status}` rows for completed stages and `stats` with measured `files_reviewed`, `additions` and
`deletions`. Omit unmeasured values.
The widget has labels for English, Ukrainian and Russian; for another language copy the `en` object from
[the review labels](../../../ui/review-labels.json) into the input's `labels` and translate every value, keeping keys.

Call `ready-ui` tool `show_review_report` with `project` and `task` before asking for a fix decision,
looking it up first when MCP tools load on demand. After a
successful call, end the turn with one line containing the localized review verdict and the `report.html` and
`report.md` links, or in Claude Code with `SendUserFile` with `report.html` sent with `display: render`.
Keep the findings, diffs and rationale in the widget and the file. Wait for the user to select and submit decisions
in the widget. If it cannot be shown, deliver `report.html` and use the [native question or chat fallback](../../check/references/decision-questions.md).

On the user's follow-up with `Task`, `Round`, `Review revision` and `Fix`, run `ui decision --project <repo>
--task <task-id> --view review`. Match its task, round, revision and fix IDs to the user message. Apply only
the saved `fix` items in the current scope and persist the other confirmed decisions with their reasons.
Recapture the source before editing and compare the branch and fingerprint with the reviewed snapshot.
Compare the requirements revision too. If either changed, refresh the findings and request a fresh decision.
A saved selection without a user follow-up is pending. If the host cannot send the follow-up, the widget
shows a message for the user to send in the same chat.

If the widget hands off a user message with `View revision` and triage rows, read
`ui decision --view review` for the same project and task, saving a pending one first
([decisions handed to chat](#decisions-handed-to-chat)). Match the current revision and report round and
compare any saved decision. Use the rows as the user's chat decisions and perform the same current source
and requirements checks before applying the selected fixes.

## Decisions handed to chat

When the host cannot call server tools, the widget hands the choice to the chat or shows a message to copy.
A remote client may also send a widget's save to another server. In either case the user's message can include
`View revision` and a JSON decision line while `ui decision` reports `PENDING`. Save it before acting, then
read `ui decision` again:

```text
<python> <plugin>/scripts/ready-check.py ui submit --project <repo> --view <view> [--task <task-id> | --snapshot <id>] --revision <View revision> --decision '<JSON line>'
```

It applies the widget's validation; a changed revision fails, so refresh the view and ask again.

## Saved decisions from earlier versions

Earlier plan, review and gallery decisions stay in their reports. Use `ui decision --project <repo> --task
<task-id> --view <qa-plan|review|qa-results>` to read decisions when resuming an older run. For QA results,
check `previous_decisions` too. Match the original round, revision and action ID with the report's Decisions
before applying a pending choice. Recheck the current scope and required approvals before any new action.
