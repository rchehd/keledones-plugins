# Test design, oracles and investigation

Apply only what the change and its RCs need.

## Risk and techniques

Rate each touched area H/M/L for likelihood (change size, shared code, past problems) and impact (data loss or
disclosure, main flow blocked, wrong result, cosmetic). High × high areas get required scenarios first; low × low
may stay out with a stated reason. Pick regression scenarios from callers and shared paths of the changed code.

Choose per RC and name the technique in each scenario: equivalence classes (one value per class, including every
invalid one), boundary values (the boundary and each side), state transitions (every valid one plus an invalid
one such as repeat, back, double submit, action after delete), decision tables (one case per combination that
changes the outcome), and error guessing from the profile's familiar problems.

## Coverage categories

Select the primary category from the expected outcome; omit it if none fits. Keep execution kind and technique
in their own fields.

| Category | What the scenario verifies |
| --- | --- |
| `accessibility` | A person can use the interface with a keyboard, assistive technology or other applicable accessibility criteria. |
| `user-flow` | A user completes a task and reaches the expected screen, data or state. |
| `access-control` | A role, permission or ownership rule allows or denies the action as intended. An expected denial can pass. |
| `error-handling` | Invalid input or a failure triggers the expected feedback, recovery or fallback. |

## Oracles

The RC's expected result comes first. Where it is silent compare with HICCUPPS: history, image, comparable
products, claims (task text, docs, UI copy), users' desires, product consistency, purpose, standards. Each finding
names its oracle. When oracles disagree or only a weak one applies, ask the user.

## Exploratory session

After the required scenarios run one session with a charter, "Explore `<changed area>` with `<roles, data>` to
discover `<risk>`", varying along SFDPOT (structure, function, data, platform, operations, time) within the
planned action budget. Record what was covered, bugs, issues and open questions.

## Investigating a finding (RIMGEA)

Replicate from a known state when safe; isolate the minimal steps; maximize the worst realistic consequence;
generalize to related places; externalize who is affected; report neutrally (steps, expected, actual, evidence).
