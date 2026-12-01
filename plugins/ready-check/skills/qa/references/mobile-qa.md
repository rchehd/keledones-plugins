# Native mobile QA

Use existing device tests first, then Maestro flows or an available device UI tool for native UI and OS-level
behavior. A user-guided procedure works when the plan approves it and the results can be observed. Playwright
covers browser flows such as Flutter Web.

1. Identify the app ID, build or commit, variant, test data, expected result, and the scenario's device, OS
   version and accessibility or permission state.
2. Use an already-provisioned Android device or emulator, or an iOS Simulator on macOS for Maestro; identify
   the target with `adb devices` or `xcrun simctl list devices booted` and confirm the intended build is
   installed. Missing build, platform, tool or device evidence is `INCOMPLETE`.
3. Review the approved flow for fixture effects such as permission changes or clearing app data. Select elements
   by accessible labels or stable identifiers (Flutter: `Semantics`).
4. Run `maestro --device <id> test <flow>`, the project's device test command (for Flutter `flutter test
   integration_test -d <id>`) or the approved manual procedure. Record under the QA case the build, device and
   OS identity, tool version, exit or report status, and relevant logs and screenshots.
5. Journal observed steps; follow [QA evidence](evidence.md) for any approved device recording.

For a changed mobile security boundary, check the relevant OWASP MASVS controls and the approved negative
case. For an approved design comparison, apply the [UI design checklist](../../review/references/ui-design.md)
to the actual device screenshot. Use a provisioned, authorized environment for any hosted device run.

## Capture approved mobile scenarios

- **Maestro.** `maestro record --local` starts capture before the first flow step. Use it only for a flow that
  keeps the planned assertions, starts with authentication complete and has no login, reauthentication, account
  switch or reset that exposes credentials. Use the approved device and verify the installed version can write
  to the prepared clip path or another private location. If authentication is part of the flow, keep the
  approved test invocation and record with a device recorder only after authentication; otherwise use the journal
  and report the limitation.
- **Android and iOS Simulator.** Use the same device as the native QA case. Android:
  `adb -s <serial> shell screenrecord <unique-device-file>.mp4`, stop gracefully, then
  `adb -s <serial> pull <unique-device-file>.mp4 <case-evidence-file>.mp4`. macOS:
  `xcrun simctl io <UDID> recordVideo <case-evidence-file>.mp4`, stop gracefully. Works for a manually exercised
  app without Maestro. Remove only the temporary device file created for this capture.
- **Logs.** For a crash or app error, keep only the case's time window: Android
  `adb -s <serial> logcat -d -T '<MM-DD HH:MM:SS.mmm>' '*:E'`; iOS Simulator `xcrun simctl spawn <UDID> log show
  --start '<YYYY-MM-DD HH:MM:SS>' --predicate 'process == "<App>"' --style compact`; Maestro
  `--debug-output <case-evidence-dir>`. Save the filtered output as the case's console log and redact secrets.

[Maestro device selection](https://docs.maestro.dev/maestro-flows/flow-control-and-logic/specify-and-start-devices) ·
[Maestro Flutter support](https://docs.maestro.dev/get-started/supported-platform/flutter) ·
[Flutter integration testing](https://docs.flutter.dev/cookbook/testing/integration/introduction) ·
[OWASP MASVS](https://mas.owasp.org/MASVS/)
