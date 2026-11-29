# Check details for rare branches

Read only the section the branch in `check` points to.

## Commits mode

When the user names the task's commits (or confirms a list proposed from `git log`), static and doctor take
`--commits <sha> [<sha> ...]`; the SHAs may be non-contiguous and other people's commits between them are ignored.
Base mode (`--base <ref>`) and commits mode are mutually exclusive. Commits mode checks only the named commits plus
uncommitted changes inside their files; other uncommitted changes are reported as `uncommitted_outside_task`.
Record the mode and commits in the report.

## Interpreters

Use the available Python 3 interpreter (`python3` on Unix, `py -3` or `python` on native Windows). For shell
syntax, use the profile's result. For extra project checks, use the interpreter declared by the script's shebang
or the one the project actually uses to invoke it; a `.sh` extension alone is insufficient to choose `sh`. Compare
any interpreter mismatch with the saved profile result and project command before deciding which check failed.
Follow the current harness's normal command permissions.

## Managed dependencies

For doctor `MISSING`, or no usable managed browser for a selected interactive browser scenario that needs one, read
the install decision with `scripts/ready-check.py config get install`.

- `auto`: install now in the foreground without asking:
  `scripts/ready-check.py setup --project <app> --profile <id> --component profile` (or `--component browser`),
  show the result, then rerun doctor/static.
- `ask` or `never`: the user started this check, so offer the install once. On yes run
  `scripts/ready-check.py consent yes --project <repo>` with the full confirmed selection set. On no keep the stage
  `INCOMPLETE` and name the setup command (`/ready:setup` in Claude Code, `/setup` in Cursor, `$setup` in Codex).

A successful install is not a static pass.

## Bootstrap conflicts

When a check reports `bootstrap_conflict`, surface the function, both declaration locations and the log. If it also
reports `bootstrap_recovery`, record which file was scanned without being loaded. After PHPStan recovered from a
bootstrap conflict, the final gate reruns doctor (see [final result](final-result.md)).
