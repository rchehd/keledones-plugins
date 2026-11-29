# Changes to automated tests

Use when the task adds, changes or removes automated tests, including test-only diffs and changes to runner
config, fixtures, helpers and CI discovery. For a test-only task the acceptance conditions describe the coverage
delivered and the expected runner result; the application can already implement the behavior. Inspect coverage
from the code even when the runner is unavailable.

## Evaluate coverage against the requirements

1. Derive the expected test conditions from each affected acceptance criterion, agreed regression or project test
   requirement, independently of the cases in the suite, and record the expected observable outcome for each.
   Pick the technique that fits ([ISTQB CTFL v4.0.1](https://istqb.org/?sdm_process_download=1&download_id=3345)
   §4.2; traceability §1.4.4):

   | Requirement pattern | Technique | Coverage to inspect |
   | --- | --- | --- |
   | Inputs with distinct outcomes | Equivalence partitioning | A representative of each relevant valid and invalid class; invalid classes in isolation where one could mask another. |
   | Ordered range with a limit | Boundary value analysis | The boundary and neighbors; outcomes on both sides. |
   | Several conditions decide an outcome | Decision table | Each feasible rule with a distinct combination. |
   | Prior state or sequence matters | State transition | Required and relevant rejected transitions, and the resulting state. |

2. Trace each condition to the actual setup, action and assertion (file and line), including parameterized
   cases. Count only cases eligible to run in the intended suite; for a disabled or excluded case record the gap
   and the config or marker causing it. For a regression, ask whether the original defect could recur while the
   assertion still passes. A test name, broad mock or green summary does not establish coverage.
3. Record one row per condition in the **Automated test coverage** table: `COVERED` (full expected result
   asserted), `PARTIAL`, `MISSING`, or `UNRESOLVED` (expected behavior or code evidence unclear), with the
   specific gap or question. These are code review conclusions; QA records whether tests ran.

Example: a 500-character limit expects cases at 499, 500 and 501; if 500 is missing, record the missing assertion
that the maximum valid value is accepted.

Missing agreed coverage or a test that fails to enforce the behavior it must prove is a requirement gap; extra
useful cases are suggestions. When the expected outcome is ambiguous, record a question rather than deriving it
from the implementation under review.

## Review test code and runner configuration

- Check that the intended runner and CI job discover the changed cases (globs, suite type, project selection,
  tags, skip/only markers, retries). For shared fixtures or runner config, identify existing consumers and the
  coverage they could lose.
- Check isolation, deterministic fixtures, mock and snapshot scope, hidden order dependencies, real credentials
  and unintended external calls.
- **Playwright Test:** user-facing locators or the project's test IDs, isolated contexts, retrying assertions;
  flag `waitForTimeout` for readiness and un-awaited assertions or actions.
- **Cypress:** the project's selector convention (such as `data-cy`), retryable `.should()` queries or a
  `cy.intercept()` alias that observes the intended request; flag arbitrary `cy.wait(ms)` and cross-test state.

Send test IDs or spec paths, runner and expected result to [QA](../../qa/references/project-tests.md), mapping
each case to its requirement or regression. Report defects as ordinary findings; leave execution results to QA.

[Playwright best practices](https://playwright.dev/docs/best-practices) ·
[Cypress best practices](https://docs.cypress.io/app/core-concepts/best-practices)
