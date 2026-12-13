# QA action journal and video

Add the evidence choice to the QA plan approval: the browser or mobile scenarios to record under the `qaVideo`
setting, the capture method and what to keep. Ask for recording approval before execution. For approved cases
start capture on the first attempt so a failure is shown as it happened. Keep failure footage unless `qaVideo` is
`marked` and the scenario is not marked; keep successful footage only for marked scenarios whose approved plan calls
for it as evidence, a requested demo or a required result, and never under `failures`. Under `all`, keep the
footage of every approved browser scenario on any outcome. Journal the executed steps for
every scenario.

Start capture after authentication and stop before switching accounts or showing unrelated content. Use test
data and verify the file exists, plays and shows the planned test surface before linking it. Stop a recording on
failure or cancellation too. If capture is unavailable or unsafe, record the reason and use the journal and other
evidence. Optional video alone does not change the verdict.

## Record actions as they happen

After a meaningful action and its observation, run this with the task ID from `reports` and the current round.
Chat in the client language, journal in the report language.

```sh
python3 <plugin>/scripts/ready-check.py qa-record --project <app> --task <task-id> --round 1 \
  --case QA-001 --attempt 1 --actor agent --action "Submit the draft" \
  --expected "The list includes the saved draft" --observed "The draft appears in the list"
```

Use `py -3` on native Windows. Each call appends a timestamped entry to `evidence/round-1/QA-001-steps.md` and
returns its paths and a `step_id` for video timestamps. Number attempts from 1 per case and round, use the same
`--attempt` for every step of an attempt and increment it for a retry. Action, expected and observed text go in
fenced blocks; keep meaningful whitespace in sanitized commands and output.
Use `--actor user` for an action the user performed and `runner` for an observed test-runner step. For API, CLI
and CI cases record the actual request or command and result, redacted. For a project runner record the
invocation, observed case results and emitted artifacts; list internal test steps only when the runner provides
that trace. The intended plan is not evidence that its steps happened.

Add the observed oracle and relevant screenshots, exit status, response excerpts or state checks. Summarize
actions in your own words. Keep credentials, tokens, private URLs, request headers, raw tool transcripts and
sensitive test data out of the journal.

## Prepare a private recording destination

Choose a fresh filename `QA-001-attempt-1.webm` (`.mp4` for MP4) with the journal's case and attempt number; a
retry in the same round gets a new number. `--prepare-video` creates an empty private attempt directory and
verifies that Git ignores all of it, including extra clips. Use the returned `path` or report-relative
`evidence` with the recorder and `video` with `qa-replay`.

```sh
python3 <plugin>/scripts/ready-check.py qa-record --project <app> --task <task-id> --round 1 \
  --case QA-001 --attempt 1 --prepare-video QA-001-attempt-1.webm
```

## Annotate approved web recordings

Use the managed Chromium bundle and record the actual approved actions. Before each meaningful action group add a
short title and expected outcome; keep the pointer, action label and target outline visible during clicks; after
verifying the final state, leave time to read it and add a closing caption with the observed result. Pacing
belongs to the recording: judge behavior with the normal assertions and waits, and keep pacing out of a
latency-sensitive run. Playwright records every tab in the session, so use a session with only approved tabs and
test data.

- **Ready Check Playwright CLI.** Open the named session from the task report directory, start after login in the
  same session used for UI actions, and use the `evidence` path from the preparation command. It works even
  when the application has no Playwright tests.

  ```sh
  playwright-cli -s=<session> video-start evidence/round-1/QA-001-attempt-1.webm.capture/QA-001-attempt-1.webm
  playwright-cli -s=<session> video-show-actions --duration=950 \
    --point-style="width:16px;height:16px;border:2px solid white;border-radius:50%;background:#187580" \
    --highlight-style="outline:3px solid #187580;border-radius:6px"
  playwright-cli -s=<session> video-chapter "Save the draft" --description="The draft should appear in the list" --duration=1800
  ```

  Add later chapters as needed and call `playwright-cli -s=<session> video-stop` before closing the session.
  Verify the output path.
- **Ready Check Playwright MCP.** Call `browser_start_video` in the approved visible session, enable
  `browser_video_show_actions` with the styles above, add `browser_video_chapter` titles and descriptions, stop
  with `browser_stop_video`. Use the prepared destination when the server supports it; otherwise verify it writes
  all clips to a private directory outside the worktree or ignored by Git, then copy the verified clips into the
  prepared directory with the chosen filename and numbered suffixes. If these tools are absent, reload the
  client after updating the plugin.
- **Project Playwright Test, Cypress or other runner.** Reuse the video and trace of the approved invocation.
  Verify that automatic capture excludes authentication and account changes and check recording and upload
  settings; isolate each invocation's output per the [project runner guidance](project-tests.md).

## Capture approved mobile scenarios

See [mobile QA](mobile-qa.md#capture-approved-mobile-scenarios) (Maestro, Android, iOS Simulator).

## Desktop, CLI, API and CI

Use the journal plus screenshots from the desktop UI tool, redacted command output and exit status, HTTP
checks, or links to the CI job or step. A user-supplied desktop recording can be attached when it covers the
same case and contains approved data. For user-guided cases say which actions and results the agent observed
and which the user reported.

## Create a replay and hand off from QA

Decide per attempt, once its outcome is known, what to keep and what to show. Keep the journal, expected and
observed result and relevant evidence in the report. Show decisive evidence through the QA widget.

| What the case checks | Evidence to show beside the scenario ID |
| --- | --- |
| Stable layout, visible message or saved form state | A screenshot of the decisive element or region, not the whole viewport (full page only when the layout is the claim); two labeled screenshots when the comparison matters (before/after, orientations). |
| Timing, focus movement, animation, drag or intermittent behavior | The approved and verified video when playback is supported; for a long one, the replay link and relevant steps or timestamps. |
| A sequence and a final visual state | Both if each establishes something different, labeled by moment and state. |
| Console error, failed request, crash or app error | The decisive lines in the scenario's `log` and the filtered log for the case's time window as `evidence/round-<N>/<ID>-console.txt`; quote the key line in the actual result. |
| API, persistence, accessibility scan or CI result | The decisive value or short excerpt, with a link to the trace, journal or raw result; a screenshot or clip when a visual claim needs it. |

Use the [Markdown QA template](interactive-ui.md#qa-results) to link decisive screenshots, recordings and replays
beside the scenario result in the report. Never present a planned action, placeholder or inaccessible file as
evidence. If no video was approved or the clip is unavailable, state the limitation when it affects what can be
shown and link what was collected.

Report failures as soon as observed; a retry is unnecessary to get a picture or clip of an observed failure. On
a passing retry report both outcomes and keep the failed attempt's evidence. Show a planned demo or required
video even on `PASS`, using the passing attempt's clip. Discard temporary passing footage when the approved plan
retained failures only.

Delete only temporary files Ready Check created for the current passing attempt. Keep other artifacts,
user-supplied recordings, and any runner video that also contains a failed or unknown attempt; when a runner
mixes outcomes in one video, cite the failed test or timestamp.

Store every retained clip in the prepared attempt directory. Copy verified runner clips there before another
invocation, cleaning its output or sharing a link, and build replays and links from that directory.

For required video, after journaling the attempt and storing the clip, record the outcome when capture finishes
and use the resulting `evidence` and `attempt` in the [QA gate input](gate.md). A failed attempt's video can be
shared after a passing retry, but required proof for the retry must come from the retry itself.

```sh
python3 <plugin>/scripts/ready-check.py qa-record --project <app> --task <task-id> --round 1 \
  --case QA-001 --attempt 1 --finish-video QA-001-attempt-1.webm.capture/QA-001-attempt-1.webm --outcome PASS
```

Pass verified times as repeatable `--at <step_id>=<seconds>` arguments to `qa-replay` for a retained clip, as
offsets from the clip's start including chapter timing. The player shows only steps of that attempt; each time is
tied to the file's SHA-256, and steps without a timestamp for that file stay visible as text. For extra clips of
the same attempt use each clip's actual relative path, such as `QA-001-attempt-1.webm.capture/QA-001-attempt-1-1.webm`,
and link them separately.

```sh
python3 <plugin>/scripts/ready-check.py qa-replay --project <app> --task <task-id> --round 1 \
  --case QA-001 --video QA-001-attempt-1.webm.capture/QA-001-attempt-1.webm --at <step-id>=7.25
```

Put the evidence under the matching scenario ID and verdict in the user's language, followed by links to the
journal or replay, delivered as in [Share files with the user](#share-files-with-the-user).

## Share files with the user

Use the richest delivery the client offers; give regular links only where it cannot send files:

- **Claude Code with `SendUserFile`** (desktop app, Remote Control): send each file the user should open instead of
  linking it, since a path opens only on this machine and phones or claude.ai/code may not draw widgets.
  `display: render` for `report.html` (or `report.md` before it exists), the QA plan, fix offer, Reflect overview
  pages and decisive screenshots; `attach` for logs, traces and JSON. `report.html` embeds screenshots and log
  excerpts, and recordings up to 4 MB each while the page's 12 MB media budget lasts. Send a recording itself only
  when it is larger, or when a replay page needs its video beside it. Send each file once per round and do not
  repeat it as a link in the text.
- **Codex Desktop:** `![Saved state]` immediately followed by `(/absolute/path/QA-001.png)` for an inline image;
  the same for WebM or MP4 when inline playback is supported, plus a regular link. Behind WSL with a Windows app
  inline images can fail; give the regular link and the report path.
- **Cursor:** link `report.html` and `report.md` with absolute paths inside the open workspace. When sharing an individual
  image, use `![Saved state]` immediately followed by its absolute workspace path in parentheses.
- **Claude Code without `SendUserFile`** (terminal): regular links.

In remote and mobile sessions use links or attachments the client can access, and give the persistent report path
when the report host and client do not share files. Keep evidence on the machine that ran QA unless the user
approves another destination.
