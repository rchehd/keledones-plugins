import { spawn } from "node:child_process";
import { createHash } from "node:crypto";
import { existsSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { ENV, findPython } from "./python.mjs";

const entry = join(dirname(fileURLToPath(import.meta.url)), "ready-check.py");
const [event, ...rest] = process.argv.slice(2);
const client = rest[rest.indexOf("--client") + 1];

function notice(rejected) {
  const found = rejected.length ? ` Found only ${rejected.join(", ")}.` : " Tried python3, python and py -3.";
  return `Ready Check is installed but cannot run: Python 3.9 or newer was not found.${found} Once, in the user's ` +
    "language, offer to install Python 3.9+ with the command for their system, such as " +
    "`winget install Python.Python.3.12` on Windows, `brew install python` on macOS or the distribution's package " +
    "manager on Linux. Run it only after the user agrees; otherwise point to https://www.python.org/downloads/. " +
    "Ready Check starts working in a new session after installation. Until then do not run Ready Check commands " +
    "or offer Ready Check checks.";
}

function read() {
  return new Promise((resolve) => {
    const chunks = [];
    process.stdin.on("data", (chunk) => chunks.push(chunk));
    process.stdin.on("end", () => resolve(Buffer.concat(chunks)));
    process.stdin.on("error", () => resolve(Buffer.concat(chunks)));
  });
}

function payload(input) {
  try {
    const data = JSON.parse(input.toString("utf8") || "{}");
    return data && typeof data === "object" ? data : {};
  } catch {
    return {};
  }
}

// Cursor can deliver sessionStart after the first prompt, so its prompt hook also tells the agent, once per chat.
function firstNotice(data) {
  const session = String(data.session_id || data.conversation_id || "unknown");
  const marker = join(tmpdir(), `ready-check-no-python-${createHash("sha256").update(session).digest("hex").slice(0, 16)}`);

  try {
    if (existsSync(marker)) return false;
    writeFileSync(marker, "");
  } catch {
    return true;
  }
  return true;
}

function missing(data, rejected) {
  const text = notice(rejected);

  if (event === "session-start") {
    return client === "cursor" ? { additional_context: text } :
      { hookSpecificOutput: { hookEventName: "SessionStart", additionalContext: text } };
  }

  if (event === "prompt" && client === "cursor") {
    return firstNotice(data) ? { continue: true, additional_context: text } : { continue: true };
  }
  return null;
}

const input = await read();
const { python, rejected } = findPython();

if (!python) {
  const output = missing(payload(input), rejected);
  if (output) process.stdout.write(`${JSON.stringify(output)}\n`);
  process.exit(0);
}

const [command, ...prefix] = python;
const child = spawn(command, [...prefix, entry, "hook", event, ...rest], { env: ENV, stdio: ["pipe", "inherit", "inherit"] });
child.on("error", (error) => {
  console.error(`Cannot start the Ready Check hook: ${error.message}`);
  process.exit(0);
});
child.on("exit", (code, signal) => process.exit(signal ? 1 : code ?? 1));
child.stdin.on("error", () => {});
child.stdin.end(input);
