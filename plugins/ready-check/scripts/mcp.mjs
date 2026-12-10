import { spawn } from "node:child_process";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { ENV, findPython } from "./python.mjs";

const entry = join(dirname(fileURLToPath(import.meta.url)), "ready-check.py");
const options = process.argv.slice(2);
const entryPoints = { "--ui": "ui-mcp", "--config": "native-config" };
const action = Object.hasOwn(entryPoints, options[0]) ? entryPoints[options.shift()] : "mcp";
const { python, rejected } = findPython();

if (!python) {
  const found = rejected.length ? `found only ${rejected.join(", ")}` : "tried python3, python and py -3";
  console.error(`Cannot start Ready Check MCP: Python 3.9 or newer was not found (${found}). ` +
    "Install it from https://www.python.org/downloads/ and restart the client.");
  process.exit(2);
}

const [command, ...prefix] = python;
const child = spawn(command, [...prefix, entry, action, ...options], { env: ENV, stdio: "inherit" });
child.on("error", (error) => {
  console.error(`Cannot start Ready Check MCP: ${error.message}`);
  process.exit(2);
});
child.on("exit", (code, signal) => process.exit(signal ? 1 : code ?? 1));
