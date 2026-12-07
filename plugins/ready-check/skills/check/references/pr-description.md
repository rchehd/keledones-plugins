# Pull request descriptions

Write the title and body in English for the reviewer of this PR. Use the actual PR comparison and the task's
confirmed requirements as evidence. For an unpublished draft, use the diff that will go into the PR.
Use the QA report to verify observations that apply to this change.

- **Summary** uses one bullet per delivered change. Start with the behavior the reviewer will see. Include the
  reason when the task supports it. Keep audit history, unchanged components and inferred product-wide requirements
  out of the summary.
- **How to verify (QA)** uses a numbered list under **Steps** and a separate **Expected result** bullet.
  Assume the project's usual test environment. Include a role, fixture, command or one-time prerequisite in
  the steps only when it is specific to the change and needed to verify it. For example, running a newly added
  update hook can be a verification step. Omit a standalone setup block. Routine installation and deployment
  belong in project documentation.
  A shareable test or plan may replace a long sequence. Label unrun verification as pending.
- **Limitations** covers only gaps or caveats that affect this PR, such as a changed upgrade path that was
  checked only in code. Omit the section when there is no material caveat. Leave unrelated findings in the report.

Apply these content rules with the effective template. Keep Ready Check or other drafting and review tools,
workflow verdicts, unselected check stages and internal report metadata in the chat or internal report. Name a test
tool only when it is needed to reproduce a verification step. Keep private evidence, paths and credentials out
of the PR/MR body.
