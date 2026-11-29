# UI design review and evidence

Use for UI changes with an agreed design reference. Record the Figma frame and node or approved export, version
when available, component variant, state and app route. When a required reference is unavailable, record the
missing evidence and clarify the target.

1. Read the frame in Figma Dev Mode, read-only Figma MCP tools or an approved export. In MCP select the exact node
   and use `get_design_context`, `get_screenshot` and, when relevant, `get_variable_defs`.
2. Compare affected components, spacing, typography and states with the reference, using the project's design
   system; review responsive behavior, keyboard access, focus and labels.
3. In QA, run the matching revision at the approved viewport, state, theme and locale; capture the Playwright
   (browser) or device (native) screenshot and record the difference and its impact on the requirement.
4. Figma frames set design intent; an automated Playwright regression uses approved screenshots from the same
   test environment as its baseline.
