# Review with a subagent

Read `reviewExecutor` and `reviewAgent` for the project. An explicit choice for this review takes precedence.
Use the current harness and working tree for inspection. Pass the exact scope established by the review skill.

| Setting | Execution |
| --- | --- |
| `current-chat` | Inspect the change in the current chat. This is the default. |
| `parent-model` | Use one native subagent that inherits the current model. Use the host's supported inheritance option. |
| `named-agent` | Use the installed native subagent named in `reviewAgent` with its configured model and effort. |

If the selected name is empty or the agent, model, tools or current working tree are unavailable to the subagent,
tell the user briefly and inspect the change in this chat. If a delegated review is partial, verify the usable
evidence and finish the missing parts in the current chat.

## Inspection brief

Pass the review skill path, plugin root, project, report path, review mode, round, requirements revision and
the complete current RC IDs and requirements. Give the reviewed source snapshot, base, exclusions, profile and
application pairs, their review resources and verified static or partial scope evidence. In later rounds include
the affected paths and the rows eligible for carryover. Include any active coding rules and available read-only
inspection tools or the commands to read those settings.

Have the subagent read the review skill and follow its inspection sections from **Size of the change** through
**Substantiate findings**. It checks the current source against the brief before inspecting and returns a blocker
if the scope changed or it cannot access essential evidence. It inspects code and relevant callers, records every
current RC and required checklist item in scope, and returns code evidence with file and line. It returns
concrete QA handoffs for observations that require runtime verification. Keep the report, decisions, fixes,
runtime QA and Git writes under the main workflow. The subagent returns any question to the parent with affected
IDs and completes independent rows when possible.

## Verify the return

Match the review round, requirements revision and source snapshot. Check that the coverage matrix and checklist
results account for every required row. Verify supporting code for blockers and follow up on missing or uncertain
evidence. The parent records findings and stable IDs, handles user decisions, rechecks scope, records the review
gate and follows the current review mode for the report and widget.
