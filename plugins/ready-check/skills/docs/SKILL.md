---
name: docs
description: Write or update technical documentation from project evidence and check it with Vale. Use for requests like "write a README", "update the setup guide", "напиши технічну документацію", or "онови README".
---

# Write technical documentation

## Find the reader's goal

Identify what the reader came to find out or do, what they already know, and what they need to get started. Put the
answer or outcome near the top. Use the requested language and the project's terminology.

Find the existing page readers would look for. Extend it when it covers the same subject and the request allows it.
For a new page, follow the repository's naming, structure, and navigation. Link to shared prerequisites or setup
instructions where they already exist. For edits, preserve the author's meaning and stay within the requested
scope. Use [review-text](../review-text/SKILL.md) when the user wants to approve individual proposals.

## Write from project evidence

Read the implementation and tests for the target version. Use schemas, command help, and configuration to verify
flags, option names, defaults, UI labels, and examples. Surface gaps that affect what the reader can do.

- For a procedure, give the prerequisites before the first step. Number actions in execution order, say where to
  perform them when it matters, and include the final action and an observable sign of success.
- For an interface, put the inputs, defaults, and results where readers can scan them. Include a short example with
  the context needed to use it.
- For troubleshooting, use the symptom the reader encounters. Give a diagnostic that distinguishes likely causes
  and a way to confirm that the fix worked.

Use whichever of these patterns serves the page. Put the document at the requested or project-appropriate path,
or return a copyable draft when requested.

## Verify the result

Check changed links and anchors. Run relevant project documentation checks and safe examples when available.
Review steps in order from the reader's starting point. Report each verification method and any remaining gaps.

Resolve the plugin root using `../..` from this skill's directory. Follow the [Vale workflow](../draft/references/prose.md)
for the affected files or unsaved draft. Report the delivered files and the checks that ran.

## Sources

- [Google Technical Writing on document structure](https://developers.google.com/tech-writing/one/documents)
- [Microsoft Writing Style Guide on procedures](https://learn.microsoft.com/en-us/style-guide/procedures-instructions/writing-step-by-step-instructions)
- [GitLab Documentation Style Guide](https://docs.gitlab.com/development/documentation/styleguide/)
