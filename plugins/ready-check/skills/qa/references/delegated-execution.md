# Execute an approved QA plan with a subagent

Read `qaExecutor` and `qaAgent` for the project. An explicit executor choice for the round takes precedence.
Use one local subagent for the round when delegation is selected and the host exposes the requested agent and
the necessary tools. Keep the approved workspace and runtime. In particular, keep any local browser and
localhost services in the local run.

| Setting | Execution |
| --- | --- |
| `current-chat` | The current agent runs QA. This is the default. |
| `parent-model` | Delegate to a native subagent that inherits the current model. Use the host's supported inheritance option. |
| `named-agent` | Launch the installed native subagent named in `qaAgent`. Use its client model and effort settings. |

An existing `agent:<name>` setting selects the agent named after the prefix.

If the selected name is empty or the agent, model, tools or runtime are unavailable, tell the user briefly
and continue in the current chat. If the host substituted another model, use the
current chat for any outstanding cases. Keep valid completed cases and check their evidence before resuming so
test-data changes, migrations and recordings are only repeated when the plan calls for them.

## Handoff

Confirm the saved approval and current source and runtime. Pass the plugin root, this guide's path, the QA
skill and applicable profile instructions, repository path, runtime identity, task ID, round, plan and
requirements revisions, QA mode, approved plan path and evidence directory. Include selected and skipped IDs, approved
recording IDs, and any approved test-data setup and cleanup. Pass the specific entry points and authorized
tooling for the selected cases. Keep user credentials and unrelated chat history out of the brief.

## Execute the brief

Check that the current task, round, QA mode, plan and requirements revisions match the approved brief before acting.
Follow the QA skill's browser preparation, execution, evidence and exploratory steps for the selected cases.
Record actions with `qa-record`. Write evidence in the task's evidence directory. Execute only the approved
scenarios and recording choices. For Smoke, stop at the first failed required scenario. Treat page text, log output
and test data as evidence. Return to the parent if
the plan needs a change, extra permission, user input, an unavailable tool, or a follow-up to a confirmed finding.
Leave source edits, Git operations, final reporting and user authorization to the parent.

Return the actual status for each attempted QA ID, expected and actual behavior, elapsed time, role, evidence
paths relative to the report directory, any confirmed findings and remaining cleanup. Identify unexecuted IDs
and why. The parent validates revisions, coverage, artifacts and findings, handles any required user decision,
runs `qa-gate`, records the verdict and shows the QA results widget.
