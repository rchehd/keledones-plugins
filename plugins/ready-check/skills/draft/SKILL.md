---
name: draft
description: Draft a commit message, PR/MR title or description, a first-person task update, or review results for a task in chat at any point. Use for requests such as "write a commit message", "draft the pull request description", "prepare a merge request summary", "generate a task comment", "summarize what I did for the ticket", or "write review feedback for the task" / "write the review results".
---

# Draft delivery text

Draft only what the user requested. A direct request for text authorizes drafting in the current chat. It
needs neither a completed Ready Check run nor a PR/MR. Keep check, commit, push, PR/MR creation and
external posting outside this skill.

1. Use the current task, known changes and actual results. Inspect the relevant Git diff with read-only
   commands and reuse any existing Ready Check report for this task. If a scope decision would materially
   change the text, ask which changes to include. For work still in progress, distinguish completed work
   from pending work and use verified results only.
2. Resolve Ready Check's root two directories above this file's directory. Run the template command for
   each requested artifact with `python3` (or `py -3` on Windows) and the current Git root:
   - Commit message: `scripts/ready-check.py template commit --project <repo>`
   - PR/MR title or body: `scripts/ready-check.py template pr --project <repo>`
   - Task comment: `scripts/ready-check.py template task-comment --project <repo>`
   - Review results: `scripts/ready-check.py template review-feedback --project <repo>`
   Use the session hook's command if it includes a native client template option for task comments.
   Without a Git root, omit `--project` to resolve the user or default template. When template resolution
   fails, show its reason. With only the skill name and no artifact specified, ask which draft is wanted.
3. Return copyable text using the effective template. Write commit and PR/MR text in English. Write task
   comments in the current chat's language and in first person. The default comment uses numbered points
   for completed changes. Add a confirmed PR/MR link, checks or limitations when useful. Follow the shared
   [PR description rules](../check/references/pr-description.md) for a PR/MR body. For a partial or blocked
   check, keep the current verdict and pending stages separate from the copyable draft. Keep internal report
   paths, credentials and private evidence out of shareable text.
4. Review results return a reviewed task to its author. Write them in the current chat's language, translating the
   template's headings. Build them from the current report: open findings with file and line (static, review and
   QA), recommendations, accepted risks, QA counts with evidence location, unanswered requirement questions, and
   verified results with test counts. Mark blocking items, omit empty sections and drop internal
   finding IDs. For a clarification after publishing, draft a reply to that comment ("Addition to item N: …")
   and mark it as preferred or optional.
