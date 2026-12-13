# Interactive web browser modes

Use these recipes after the Ready Check gates and local environment are resolved. Commands are examples; replace
paths, URL, session name and element references with observed values. Follow the harness's command permissions.

## Choose the mode

Applies to interactive web scenarios, including mobile web viewports. Native apps, API, CLI and CI cases use
their own runners; an existing Playwright Test spec follows the [project test runner guidance](project-tests.md).

| Setting | Execution |
| --- | --- |
| `background` | Headless Playwright through `ready-playwright-background`. Collect evidence in the named session. |
| `visible` | Headed Playwright in an open browser window. Collect evidence in that same session. |

Read the choice from the conversation or `scripts/ready-check.py config get browser --project <app>`. For `ask`,
resolve it with the native question tool before presenting the plan. Confirm the browser actually opened before
claiming visibility. Visible mode needs a graphical session on the browser host; when unavailable, explain the
launch error and ask whether to use background mode.

## Login and sessions

Order: the tested application's profile passwordless method, then manual sign-in when the selected browser
supports it, then the local site's approved test accounts in `.ai/ready-check/qa-accounts.json`. For manual
sign-in (visible mode), pause automation, ask the user to sign in directly in the open test browser, wait for
their confirmation, verify the signed-in role, then continue in the same session. Use isolated sessions per role.
A conflict scenario needs both sessions open at once: two CLI sessions, or two tabs when one account is open twice.
Start approved recording after login and end it before cleanup or changing roles. Close the named session at
the end of the run.

## Locators and waiting

Role with accessible name, then label, visible text, test id; CSS or XPath only when nothing else identifies the
element, recording why. In MCP use refs from the latest snapshot and take a new one after navigation or
re-rendering. Wait for an expected element, text or state with a bounded timeout; on timeout inspect the page
and requests. No fixed sleeps or network-idle waits.

## Accessibility (axe)

The browser bundle includes a pinned `axe-core`; no network access is needed.

- **MCP:** the bundled server preloads axe into every page. Run it with the evaluate tool on the changed page:
  `async () => (await axe.run(document.querySelector('<changed component>') || document, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'] } })).violations.map(v => ({ id: v.id, impact: v.impact, help: v.help, nodes: v.nodes.slice(0, 10).map(n => n.target) }))`
- **CLI:** write the script once per run and execute it in the same session:
  `python3 <plugin>/scripts/ready-check.py a11y --output <reports directory>/evidence/axe.js [--include "<css>"]`, then
  `playwright-cli -s=<session> --raw run-code --filename=<reports directory>/evidence/axe.js` (`--raw` prints only the result, not the embedded axe source).

Save the JSON output as evidence with impact, rule, affected targets and whether the element is part of the
change.

## CLI

Resolve `playwright-cli` from the current environment or an explicitly identified existing local executable. If
absent, try `scripts/ready-check.py playwright --version` from the installed plugin; it selects the managed
bundle via `READY_CHECK_DATA_DIR` or the default data root, keeps the QA report working directory and installs
nothing. When usable, replace `playwright-cli` below with `python3 /absolute/plugin/scripts/ready-check.py
playwright` (Windows: `py -3`). Record its path and `--version`; inspect `--help` for the installed version.
Do not use `npx` for discovery. A project Playwright test runner alone does not prove this CLI is installed. If
the executable or browser is absent, record the error and ask about switching mode unless that fallback was
authorized. QA never installs anything ([setup](../../../dependencies/SETUP.md); `check` handles it).

Run commands from the task directory returned by `reports` so `.playwright-cli` artifacts stay out of the
application and plugin. Use a unique session name per run and role, reused on every command for that role, and
temporary browser profiles, never a personal browser.

Create a run-local JSON config with a real absolute evidence path and a browser installed for this CLI; choose the
browser per project requirements, and `headless: true` for background or `false` for visible. Firefox, a
persistent profile and ignoring TLS errors are not defaults.

```json
{
  "browser": {
    "browserName": "chromium",
    "isolated": true,
    "launchOptions": {"headless": true},
    "contextOptions": {"viewport": {"width": 1280, "height": 800}}
  },
  "outputDir": "/absolute/reports-directory/evidence",
  "outputMode": "file"
}
```

For a local self-signed certificate use the project's trust setup or resolve it with the user; record an agreed
run-local `ignoreHTTPSErrors`. Do not change project or global browser configuration.

```sh
playwright-cli -s=tc-run-member open 'http://localhost:8080' --config=/absolute/reports-directory/pw.json
playwright-cli -s=tc-run-member snapshot
playwright-cli -s=tc-run-member fill e12 'Ready Check sample'
playwright-cli -s=tc-run-member click e15
playwright-cli -s=tc-run-member console error
playwright-cli -s=tc-run-member requests
playwright-cli -s=tc-run-member screenshot --filename=/absolute/reports-directory/browser/QA-001.png
playwright-cli -s=tc-run-member screenshot e12 --filename=/absolute/reports-directory/browser/QA-001-element.png
playwright-cli -s=tc-run-member resize 375 812
playwright-cli -s=tc-run-member close
```

When a step logs console errors or failed requests, save that output as `<ID>-console.txt` for the case.
Capture the decisive element (`screenshot <ref>`; Playwright MCP: `browser_take_screenshot` with `ref`), and the
whole page (`--full-page`) only when the layout is the claim. Read the saved snapshot before choosing refs (`e12`,
`e15` are illustrative). Link relevant output files to the scenario. Request headers and bodies may contain authentication material; use them only when needed. For waits
or assertions that need code, inspect `run-code --help` and save a small probe beside the report; verify the
page and exact expected state, since a successful snippet is not proof.

Never run `install`, `install-browser`, package managers, global `close-all` or `kill-all` during QA. Close only
this run's named sessions; if one fails to close, record it for cleanup.

## Official Playwright MCP

The client starts the bundled server when the plugin is enabled (`node <plugin>/scripts/mcp.mjs` runs
`scripts/ready-check.py mcp` with the managed browser, an isolated context and artifacts under
`.ai/ready-check/tmp/playwright-mcp/`). Two servers start with the session: `ready-playwright-background` is
always headless, and `ready-playwright` is visible when the browser host has a display (it also follows the
`browser` setting). Use `ready-playwright-background` tools for the approved background mode and
`ready-playwright` tools for visible mode; never run a background scenario through a visible browser. When the
needed server is missing or its mode differs from the approved one, use the CLI with a run-local config. Use the
official Microsoft Playwright MCP tools connected to the harness; record the connection identity, browser mode and any fallback reason, and
resolve an unclear origin or configuration before use. Do not substitute an unrelated browser integration, start
another harness, install a server or edit MCP settings during `/check`.

Read the tool schemas; names and capabilities vary by version. Typical tools: `browser_navigate`,
`browser_snapshot`, `browser_click`, `browser_fill_form`, `browser_press_key`, `browser_select_option`,
`browser_console_messages`, `browser_network_requests`, `browser_take_screenshot`, `browser_resize`, recording
(`browser_start_video`, `browser_video_show_actions`, `browser_video_chapter`, `browser_stop_video`) and
`browser_close`.

Confirm an isolated test context before login. Tabs normally share authentication; if separate role contexts are
unavailable, log out and in and verify the actor between cases. A shared personal session is not a substitute for
the test role. Do not claim an unknown browser version was verified.

MCP saves artifacts to its output directory while relative filenames can resolve against its workspace root.
Verify output routing before file-producing actions, use absolute paths under `<reports directory>/evidence/`
when supported, and copy cited artifacts there. If the server cannot keep required artifacts under
`.ai/ready-check/`, resolve setup or mark the evidence `INCOMPLETE`; never contaminate the checked diff or change
the server configuration.

Check navigation, UI, console, network and persistence as for the CLI. Missing observability needed for a
requirement is a coverage gap; changing transport does not lower the criteria. If neither transport can run
required browser cases, use the approved tool or user-guided fallback from the plan when it can observe the
outcomes; otherwise save `INCOMPLETE` and the concrete setup need.
