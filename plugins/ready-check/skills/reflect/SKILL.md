---
name: reflect
description: >-
  Show recent Ready Check task outcomes, recurring review or QA gaps, and returns after human review.
  On request propose improvements to pre-PR review and QA checklists, rules or the plugin.
  Trigger on "show my Ready Check stats", "what should I improve before PRs?",
  "покажи статистику Ready Check", or "що покращити в підготовці задач до PR?".
---

# Reflect on recent tasks

Follow the [report language rules](../check/references/report-language.md). Counting is done by the script; you group free text and write proposals.
Resolve the plugin root two directories above this file's directory; Python is `python3` (`py -3` on Windows).

For an ambiguous request such as "what are my typical mistakes?" or "покажи мої типові помилки", ask whether the user means preparing
tasks for PR or working with AI agents. Use `reflect` for the former and offer Gnothi's `portrait` for the latter
if available. Wait for the choice before reading data. An explicit request for `reflect` selects the PR scope.

## 1. Overview (no proposals)

1. Use the requested task count or the last 10 tasks by default.
2. Run `ready-check.py reflect-collect --project <app> --tasks <N> --html --locale <language-tag>`.
   Use the chosen report language. Built in: `en`, `uk`, `ru`. For any other language, copy the
   `en` object from [the Reflect labels](../../ui/reflect-labels.json) and translate every value.
   Save it as a JSON file in private report storage and pass `--labels <file>`; the widget uses the translation
   saved with the snapshot.
3. Keep the collector's `--html` run: it saves the snapshot. Call the `ready-ui` tool
   `show_reflect_report` with `project`, the collector's `snapshot_id` and `locale`; when MCP tools load on demand,
   look it up in the tool list first. For an overview request, finish with one line containing the task count and
   period and the collector's offline HTML path, since some clients accept the widget but never display it. If the
   widget cannot be shown, also give a short summary in chat.
   For a localized local browser overview when requested, run `ready-check.py ui serve
   --project <app> --view reflect --snapshot <snapshot_id> --locale <language-tag>` in the background and give its URL.
   Use this format for the summary:

   ```text
   Overview: <N> tasks, <first date>–<last date>

   Tasks
   - <task_id> (<date>) — <rounds> rounds, <verdict>, returned: <no | yes: reason>

   Totals
   - Passed in round 1: <x> of <tasks with summaries>
   - Confirmed defects: <tasks> (findings: <issue> issue, <suggestion> suggestion, …)
   - Returned after human review: <x>, missed by Ready Check: <y>
   - QA cases that failed because of the test: <z>

   Typical errors
   - <area> — <count> (in <tasks> tasks)
   ```

   Group feedback reasons by meaning into the typical errors; never change the script's counts. Say which values are
   `unknown` (older tasks without round summaries) instead of guessing.
   When present, report false-positive and risk-acceptance counts from `view_dispositions`, including saved
   chat decisions and decisions carried over from older reports. Each ID in a round contributes its latest decision.
   Use each task's `view_feedback` source and reason to identify noisy checks separately from task returns.

## 2. Improvements

When the user requests improvements, continue to proposals. After an overview widget, wait for that request.
For an overview-only request where the widget could not be shown, ask whether to propose improvements after
the chat summary.

## 3. Proposals

Read report excerpts, evidence or the harness transcript only where the digest is not enough. Each numbered proposal
states: the case or pattern with evidence links, the type (implementation defect the review should catch, QA
scenario problem, Ready Check bug, process note), the exact item text, and the target (a `review` or `qa` checklist
section, a rule, or plugin code). Propose only with a clear cause or at least two occurrences. Write checklist items
and rules in English and in the checklist's style.

## 4. Decide

1. Save `proposals.json` in the reflect directory (next to the snapshot): `{"locale": "<language-tag>", "title": "…",
   "snapshot": "<id>", "proposals": [{"id": "P-001", "title": "…", "type": "review-item|qa-item|rule|process|ready-check-bug",
   "case": "…", "evidence": "…", "text": "<exact English item>", "target": "…"}]}`.
   Built in: `en`, `uk`, `ru`. For another language add `labels`: copy the `en` object from
   [the proposals labels](../../ui/proposals-labels.json) and translate every value, keeping keys.
2. Run `ready-check.py ui prepare --project <app> --view reflect-proposals --snapshot <id> --input proposals.json`
   (the path is relative to the reflect directory).
3. Call the `ready-ui` tool `show_reflect_proposals` (`project`, `snapshot`), looking it up in the tool list first
   when MCP tools load on demand. After showing it, direct the user to the widget controls and end the turn.
4. On the follow-up with `Snapshot` and `View revision`, run `ui decision --view reflect-proposals --snapshot <id>`;
   save a pending one first ([decisions handed to chat](../qa/references/interactive-ui.md#decisions-handed-to-chat)).
   Match the revision and rows, then apply (step 5). "PR" means prepare only; publishing still needs explicit chat
   approval per the `contribute` skill.

If the proposals widget cannot be shown, ask in one message. The user may pick several options per item:

```text
1. <short title>   [ ] project   [ ] global   [ ] PR to Ready Check   [ ] skip
2. …
```

A Ready Check bug offers only "PR / bug report" or "skip". Example answers: "1: project + PR, 2: global, 3: skip",
"all: project".

## 5. Apply

- project or global: follow the `customize` skill for each item (kind, section, scope from the decision).
- PR to Ready Check: follow the `contribute` skill with the proposal.

Finish with what changed and where, and remind the user to commit shared project files
(`git add -f .ai/ready-check/rules.md .ai/ready-check/extensions`).
