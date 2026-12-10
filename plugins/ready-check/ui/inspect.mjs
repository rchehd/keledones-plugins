import { mkdirSync, rmSync } from "node:fs";
import { execFileSync, spawn } from "node:child_process";
import { tmpdir } from "node:os";
import { join } from "node:path";

const here = import.meta.dirname;
const root = join(tmpdir(), "ready-check-inspector");
const data = join(root, "data");
const env = { ...process.env, READY_CHECK_DATA_DIR: data };

try {
  rmSync(root, { recursive: true, force: true });
  mkdirSync(join(root, "project"), { recursive: true });
  const fixture = JSON.parse(execFileSync("python3", ["-B", "e2e/fixture.py", join(root, "project")],
    { cwd: here, env, encoding: "utf8" }));

  const args = ["--no-install", "sunpeak", "inspect", "--server", "python3 -B ../scripts/ready-check.py ui-mcp",
    "--name", "Ready Check", "--simulations", fixture.simulations, "--env", `READY_CHECK_DATA_DIR=${data}`,
    ...process.argv.slice(2)];
  spawn("npx", args, { cwd: here, env, stdio: "inherit" }).on("exit", (code) => process.exit(code ?? 1));
} catch (error) {
  console.error(`Could not start the widget inspector: ${error.message}`);
  process.exit(1);
}
