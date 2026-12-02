import { defineConfig } from "sunpeak/test/config";

export default defineConfig({
  server: { command: "python3", args: ["-B", "../scripts/ready-check.py", "ui-mcp"] },
  testDir: "./e2e",
  timeout: 90000,
});
