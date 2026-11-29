# API, CLI and CI QA

Use the project's existing tests and documented commands first. Record the target and its revision or build,
actor or fixture, the action, expected behavior, actual result and redacted evidence in the task report.
For a carried result, verify its source, runtime, data and expected behavior still match the case.

## API

- Use the project's API tests, an existing HTTP client such as curl, or Playwright's API request context.
  Verify method, route, status and relevant headers or response fields; match an existing OpenAPI contract's
  operation, version and response shape.
- When authorization changes, include the allowed role and a denied role or resource owner, check the actual
  response, and verify denied writes leave state unchanged. An expected denial passes when response and state
  match the plan.
- For a changed contract use the project's compatibility check or oasdiff. Run generated schema cases (an
  existing Schemathesis setup) only with approved scope and data; they can support runtime evidence.

Record the request path and sanitized inputs and response fields. Resolve secrets through the project's test
setup and leave out authorization headers, cookies, tokens and private response data.

## CLI

- Use an isolated fixture and the project's shell or test runner. Run the documented entry point with the
  approved arguments and working directory; verify exit status, stdout/stderr and relevant files or state. For
  retry behavior, repeat the operation when safe.
- Include the error path when it changes; an expected failure passes when exit code, error output and side
  effects match. Reuse existing Bats tests for Bash projects.
- Record the executable or package version, fixture identity and a redacted command and output excerpt. A
  missing executable, timed-out fixture or unverified run is incomplete.

## CI and artifacts

- Use an existing provider run, a project tool, or provider UI/API evidence. Match the commit or build,
  workflow, event/ref, job or matrix entry and outcome to the scenario. A run for another commit, a skipped
  required job or missing job evidence leaves it incomplete.
- When the deliverable changes, inspect the produced artifact and test the documented install or consume path if
  the requirement depends on it; record artifact identity (manifest or digest). A local build verifies artifact
  contents; provider execution needs provider evidence.
- Launch new jobs, upload data or deploy only when the user authorizes the specific operation.

Save sanitized evidence beneath the report's `evidence/` folder, or link the applicable provider evidence.
Report a confirmed mismatch as `FAIL` and missing access, setup or attributable evidence as `INCOMPLETE`.

[OpenAPI Specification](https://spec.openapis.org/oas/latest.html) ·
[Playwright API testing](https://playwright.dev/docs/api-testing) ·
[oasdiff](https://github.com/oasdiff/oasdiff) ·
[Schemathesis](https://schemathesis.readthedocs.io/en/stable/) ·
[Bats](https://bats-core.readthedocs.io/en/stable/writing-tests.html) ·
[GitHub Actions run history](https://docs.github.com/en/actions/monitoring-and-troubleshooting-workflows/monitoring-workflows/viewing-workflow-run-history) ·
[GitLab pipelines](https://docs.gitlab.com/ci/pipelines/)
