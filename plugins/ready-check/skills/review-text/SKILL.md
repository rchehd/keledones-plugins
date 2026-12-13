---
name: review-text
description: Review existing docs or prose, show proposed edits for individual approval, and apply accepted edits. Use for requests like "review this doc and suggest edits", "перевір цей текст і запропонуй правки", or "дай погодити кожну правку в документі".
---

# Review existing text

Identify the requested document or excerpt and its audience. Use the existing text as the source, preserving its
language, meaning and established terminology. Check factual claims against available project evidence.
Flag gaps that prevent the intended reader from understanding or acting on the text.

In a Git project, use a separate Ready Check report for this review. Resolve the plugin root two directories above
this skill and run its `scripts/ready-check.py` commands with Python:

```text
reports --project <repo> --task <text review title>
ui snapshot --project <repo> --view review
```

Capture the snapshot before inspecting the current source for proposals. Run the
[Vale workflow](../draft/references/prose.md) on the selected files or unsaved text. Keep useful alerts and check
each suggestion against the source before proposing it.

Write `report.md` in the task directory with `Round: 1` for the first round and a concise list of the proposed edits.
Save `text-review.json` beside it with `mode: "text-review"`, `round`, `locale`, `reviewed_source` from the snapshot,
and `findings`. Each finding has an `F-001`-style `id`, a short `title`, a `description` explaining the reason,
the exact `before` and `after` text, and `file` and `line` for file edits. An empty `after` means removal. Make
proposals independent and nonoverlapping. Show a short summary if there are no edits to propose.

Prepare the review with `ui prepare --project <repo> --task <task-id> --view review --input text-review.json`.
Call `ready-ui` tool `show_review_report` for that task. When it opens, link `report.html` and the report (in Claude Code with `SendUserFile`, send `report.html` with
`display: render` instead), direct
the user to the widget selections and end the turn. If the widget is unavailable or the text has no Git project, show the
original and proposed text with IDs in chat and wait for the user to select edits.

On the next turn, match the task and revision using `ui decision --view review --project <repo> --task <task-id>`.
For a widget message containing a `View revision` and a JSON decision, use `ui submit --view review` with the same
project and task, the revision and the exact `--decision` JSON, then read the saved decision. Require
`mode: "text-review"` and match the accepted and rejected IDs to the user's message. For an explicit chat selection,
match the IDs to the currently shown proposals and recheck the same source snapshot before applying them.

Apply only `accept` rows. Verify every selected original excerpt at its reported location before making any file
edits. Apply the accepted changes in one checked patch against that source. If the source changed or excerpts
overlap, show a refreshed proposal for approval. For text supplied in chat, return a copy with only the accepted
replacements. Check the final diff or text and summarize the applied IDs with the report link.
