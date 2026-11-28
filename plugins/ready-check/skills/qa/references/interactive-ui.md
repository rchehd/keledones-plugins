# Ready Check QA results and evidence

## QA results

Record the current `Round: <number>` in the task report. Post the result with the packaged
[Markdown QA template](../../../templates/qa-results.md): replace placeholders with verified results and
artifact links, keep section order and IDs, translate displayed status labels and captions to the chat language,
and repeat the scenario block by ID, failed cases first. Count every case once by recorded status. A failed case
gets its finding ID, impact, brief steps and decisive evidence; a case that did not run says why in the actual
result. Report RC coverage gaps, plan deviations, unresolved defects and remaining risks; mark empty sections
explicitly.

Use the [client's supported preview format](evidence.md#share-files-with-the-user) for selected screenshots, a
regular file or replay link beside each selected recording, an inline player when supported, and keep the task
report link in the message. Prepare the local HTML report from the same results when the round has screenshots
or recordings.

### Local HTML report

Write a UTF-8 JSON input beside the existing report with `locale` set to the report language tag. The viewer has
labels for English, Ukrainian and Russian; for another language copy the `en` object from
[the QA labels](../../../ui/qa-labels.json) into the input's `labels` and translate every value, keeping keys.
Write every displayed title, expected and actual result, caption, video chapter, coverage note and limitation in
the report language; keep scenario IDs, status codes and file paths as recorded. Copy each scenario's `kind` and
[`category`](test-design.md#coverage-categories) from its approved plan by ID (omit a field the plan lacks); the
viewer shows them beside the title, for example `[Browser; User flow]`. When reopening a round, refresh the
input if its text mixes languages or differs from the viewer locale.

This example uses English:

```json
{
  "locale": "en",
  "round": 1,
  "scenarios": [{
    "id": "QA-001",
    "title": "Save the display name",
    "kind": "browser",
    "category": "user-flow",
    "status": "PASS",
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

List only approved evidence files under `evidence/`, with distinct paths per round and attempt; chapter
positions are seconds from the start of the retained clip. Redact sensitive data. Link trace files, replay HTML
and logs from the local task report.

For a before/after comparison list both screenshots, clips or pairs under the same scenario, labeled `Before` or
`After` in the user's language (add the original round or attempt if it differs). For a retest, select the
original failed evidence explicitly in the current round and pair it with the fresh evidence; keep the originals
in their attempt directories.

Prepare the HTML report and start the loopback server in a background command:

```text
<python> <plugin>/scripts/ready-check.py ui prepare --project <repo> --task <task-id> --view qa-results --input <report-relative.json>
<python> <plugin>/scripts/ready-check.py ui serve --project <repo> --task <task-id> --view qa-results
```

Add the printed URL as a regular Markdown link and [share the report](evidence.md#share-files-with-the-user)
where the client supports it. The URL is local and time limited, so include the task report path; for a user on
another machine or a remote client, say where the report is stored. When asked to open the report and the
client's visible browser can reach it, open the URL there (this does not rerun QA). Prepare the latest round
before creating a new link and report any preparation or server error in chat.

Handle retest, false-positive investigation and comment drafts in chat. Retest starts a new QA round under the
existing recheck rules; investigate the original round before reclassifying a result; prepare a comment through
the draft skill with its separate publication authorization.

## Review and static findings

Capture the source before inspecting code or running the static analysis that supplies the findings:

```text
<python> <plugin>/scripts/ready-check.py ui snapshot --project <repo> --view review
```

Record the returned `reviewed_source` and the reviewed requirements revision with the findings in the
report. Collect decisions in chat by finding ID. Before a fix, recapture the source and compare the branch
and fingerprint with the reviewed snapshot. Compare the current requirements revision too. If either
changed, refresh the findings and ask for a new decision.

## Saved decisions from earlier versions

Earlier plan, review and gallery decisions stay in their reports. Use `ui decision --project <repo> --task
<task-id> --view <qa-plan|review|qa-results>` to read decisions when resuming an older run. For QA results,
check `previous_decisions` too. Match the original round, revision and action ID with the report's Decisions
before applying a pending choice. Recheck the current scope and required approvals before any new action.
