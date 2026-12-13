# Discovery questions

Run before the plan, only when `qaQuestions` enables it.

1. Treat each RC as a rule and write concrete examples (input → expected result) covering its acceptance condition
   and the edges the profile QA checklist and [test design](test-design.md) techniques suggest: partitions,
   boundaries, states, decision tables, use case behaviors, role handoffs, edit conflicts, SFDPOT, CRUD,
   interruptions, empty and huge values.
2. Draft each example's expected result twice, independently. An example whose drafts differ, or that the task,
   code, review or earlier answers cannot decide, becomes a candidate question naming its RC and technique.
3. Drop candidates the task, code or an earlier answer already settles; a candidate whose likely answer only
   repeats the task's own words ("as in the task") is settled. Rank the rest by risk (likelihood ×
   impact) and by whether the answer changes a case or an expected result. Ask at most 8 through the
   [native question flow](../../check/references/decision-questions.md), up to 4 per form, each with 2–4 concrete
   options plus the client's free-text answer. Show the context first, as that flow requires.
4. More than 8 open questions after ranking means the task is underspecified: say so, ask the 8 highest and
   recommend clarifying the task before planning.
5. Record each answer as task data: update the affected RCs and increment `Requirements revision` in the report,
   as in the check skill's requirements step. Keep the questions and answers in the report so later rounds and
   `reflect` reuse them. Never ask again what the report already answers.
6. Retests and later rounds skip discovery unless the requirements changed.
