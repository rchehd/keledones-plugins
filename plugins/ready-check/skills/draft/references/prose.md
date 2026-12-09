# Check prose with Vale

Use the repository's Ready Check prose preferences and the language of the actual text. Resolve the installed
plugin root as described by the calling skill. Check files with:

```text
ready-check.py prose --project <repo> --kind docs --locale <language> --path <relative-file>
```

Check a chat draft by adding `--stdin` and passing its UTF-8 bytes as standard input. Supply its intended
project-relative Markdown path so path-specific project rules can apply. Use `--kind draft` for PR/MR descriptions,
task comments, review feedback and other delivery text. Pass arbitrary drafts as subprocess input or through a
quoted here-document with a delimiter absent from the draft.

Read the JSON. `FINDINGS` contains advisory alerts. Keep only changes that improve the text without changing its
meaning or required format. In text review, turn useful alerts into proposals for the user to select. When writing,
fix the relevant alerts and check the revised text again. Review exact facts against project evidence.

With `install=auto`, the prose command installs or updates Vale automatically at first use, then checks the input.
Allow time for the download. On `SETUP_REQUIRED` with `ask`, continue the requested writing and mention the optional
setup when the user requested Vale or when reviewing documentation. With `never`, continue with editorial judgment.
An explicit request to install Vale authorizes `ready-check.py setup --project <repo> --component vale`. For an incomplete
run report the actionable diagnostic if linting was requested. Respect `SKIPPED` for disabled or out-of-scope checks.
