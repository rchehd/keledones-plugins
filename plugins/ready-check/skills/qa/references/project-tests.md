# Verify changes to automated tests

When automated tests are a deliverable (test-only changes too), put running the new or affected tests in the
approved QA plan. Read the project's scripts, config and CI invocation to find the runner, suite type, spec
selection, environment and version; use the project's command and provisioned tools and fixtures. Plan the exact
selection before executing it. Use the runner's headed option for visible mode (Playwright Test `--headed`); for
manual sign-in use an existing project-supported pause in a headed run.

- **Browser end-to-end and component tests** are browser cases with the project test runner as the execution
  method (Playwright Test with its config, specs and `--project`; Cypress `cypress run --e2e|--component --spec
  <file>`), configured through the project's test configuration against a test environment with approved data.
  Use a separate Playwright MCP/CLI session only for separately planned interactive cases.
- **Recording.** Before running, inspect the effective recording settings (config, selected project, environment,
  command), disclose automatic recording in the plan and get approval for the affected scenarios. Verify it
  starts after authentication, checking tests, setup projects, fixtures, hooks and session recovery for login,
  reauthentication, account switching or credential entry. If the runner cannot exclude those, or recording was
  declined, disable video with a verified run-local override that keeps selection and environment (Cypress
  `--config video=false`; Playwright Test a config or wrapper whose effective `use.video` is `off`). An approved
  separate recorder may start after authentication. Resolve unknown settings before running; otherwise record the
  limitation and use the journal. A required case without an authorized method or evidence is `INCOMPLETE`.
  Uploads, including Cypress Cloud `--record`, need separate authorization.
- **Playwright Test tracing.** Check the effective `use.trace`, flags and custom tracing in tests, fixtures and
  hooks before approving the plan. Traces can contain submitted credentials even with video off. For runs that
  enter credentials, including login on retries, use `--trace off` or a verified run-local equivalent and verify
  no custom trace covers authentication. If tracing cannot exclude credential entry, use a project-approved
  preauthenticated fixture with no sign-in during capture, or mark the required case `INCOMPLETE`.
- **Output isolation.** Give each invocation a fresh, empty output location outside the worktree or in a
  Git-ignored directory, separate from the task report and stored evidence, even with recording disabled.
  Playwright Test clears `outputDir` at startup (use `--output <run-dir>` or a verified equivalent); Cypress
  clears `videosFolder`, `screenshotsFolder` and `downloadsFolder` (point each to a subdirectory of the run
  directory via run-local config). If the invocation cannot isolate safely, resolve the risk first or use an
  approved fallback.
- **Failure footage.** When approved and compatible with the authentication rule above, use a setting that
  records the first attempt and retains failures even if a retry passes (Playwright Test
  `use.video: 'retain-on-failure'`). Keep successful clips when the plan specifies video as evidence, a demo or
  required proof. If the first attempt cannot be captured, disclose it in the plan or use an approved fallback.
- **Other suites.** API, device or CLI suites use the matching scenario kind; a local unit, kernel or service
  integration run is a CLI scenario; CI cases cover test discovery, configuration or artifacts in the hosted
  pipeline. Record tool, version, working directory, environment, exact command or CI job and tested revision.
- **Confirm what ran.** Check that the intended test names and projects ran; record outcomes, skipped or filtered
  cases, retries and flaky results. A zero exit code with zero matching tests leaves the case unverified.
  Capture a redacted runner summary and eligible traces, screenshots and logs. Tie each retained clip to its test
  and attempt, and copy clips chosen by the [retention policy](evidence.md#create-a-replay-and-hand-off-from-qa)
  into their prepared evidence directories before a rerun, cleanup or handoff; link only those copies. Run
  affected neighboring specs when shared config or fixtures changed.
- **Regression tests.** Where feasible use a safe agreed baseline or isolated fixture to show the assertion
  catches the original failure, without mutating tracked application code or switching branches. Otherwise
  record what the current run showed and what review supports. A missing runner, browser or environment makes
  the required case `INCOMPLETE`. A separate browser probe can prove UI behavior but not that the delivered spec
  ran.
