# Optional PhpStorm code inspections

Read `ready-check.py config get phpstormMcp --project <repo>`; when off, continue the ordinary review. When on,
use the advertised PhpStorm MCP inspection tools if the IDE has the correct project open, passing its verified
`projectPath` and file paths relative to that project. Inspect only files in the review scope, resolving paths to
the repository paths used in the report (including linked Drupal extensions).

Prefer `lint_files` (warning severity, bounded batch); otherwise `get_file_problems` with `errorsOnly: false`.
Use the advertised schema. After an unavailable project, tool error, timeout or disconnect, stop calling, record
the source as unavailable with its reason and carry on with the same gates.

Messages are candidate evidence: read the saved code at the cited line and compare the task diff. An unsaved
editor result, different revision or out-of-scope record supports no finding. Deduplicate against static and
review findings at the same location, cite PhpStorm with file, line and IDE severity, and suggest fixes for
verified warnings worth addressing. A blocker needs the same demonstrated trigger and impact as any finding; fixes
go through the user decision in `check`. Use only inspection tools.
