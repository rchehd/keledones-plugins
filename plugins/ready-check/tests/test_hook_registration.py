import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

from helpers import PLUGIN, RepoTest

STANDARD = {"SessionStart": "session-start", "UserPromptSubmit": "prompt", "PostToolUse": "answer", "Stop": "stop"}
CLIENTS = {
    "claude": ("hooks/hooks.json", "CLAUDE_PLUGIN_ROOT", STANDARD),
    "codex": ("hooks/codex-hooks.json", "PLUGIN_ROOT", STANDARD),
    "cursor": ("hooks/cursor-hooks.json", "CURSOR_PLUGIN_ROOT", {"sessionStart": "session-start", "beforeSubmitPrompt": "prompt", "postToolUse": "answer"}),
}


def registered(client):
    config = json.loads((PLUGIN / CLIENTS[client][0]).read_text(encoding="utf-8"))
    found = {}

    for event, groups in config["hooks"].items():
        entries = groups if client == "cursor" else [hook for group in groups for hook in group["hooks"]]
        found[event] = [entry["command"] for entry in entries]

    return found


@unittest.skipIf(os.name == "nt" or not shutil.which("sh"), "Registered hook commands are run through a POSIX shell")
class RegisteredHookTest(RepoTest):
    """Runs the hook commands exactly as each client registers them."""

    def setUp(self):
        super().setUp()
        self.plugin = self.root / "plugin with space"
        self.plugin.symlink_to(PLUGIN, target_is_directory=True)

    def run_hook(self, client, event, payload, path=None):
        variable = CLIENTS[client][1]
        environment = {k: v for k, v in os.environ.items() if k not in {c[1] for c in CLIENTS.values()}}
        environment[variable] = str(self.plugin)

        if path:
            environment["PATH"] = path
        outputs = []

        for command in registered(client)[event]:
            process = subprocess.run(["sh", "-c", command], input=json.dumps(payload), capture_output=True, text=True,
                                     encoding="utf-8", env=environment, cwd=self.repo, timeout=30)
            self.assertEqual(process.returncode, 0, f"{client} {event}: {process.stderr}")
            outputs.append(json.loads(process.stdout) if process.stdout.strip() else None)

        return outputs[0] if len(outputs) == 1 else outputs

    def payload(self, client, **extra):
        return dict(cwd=str(self.repo), session_id=client, workspace_roots=[str(self.repo)], **extra)

    def records(self):
        return [json.loads(line)["prompt"] for path in (self.repo / ".ai/ready-check/tasks").glob("*/*.jsonl")
                for line in path.read_text(encoding="utf-8").splitlines()]

    def test_each_client_registers_every_event_with_its_own_root(self):
        for client, (_, variable, events) in CLIENTS.items():
            commands = registered(client)
            self.assertEqual(set(commands), set(events), client)

            for event, action in events.items():
                self.assertEqual(len(commands[event]), 1, f"{client} {event}")
                command = commands[event][0]
                self.assertIn(f"hook {action} --client {client}", command)
                self.assertIn('"${' + variable + '}/scripts/hook.mjs"', command)
                self.assertIn('"${' + variable + '}/scripts/ready-check.py"', command)
                self.assertEqual([part.split()[0] for part in command.split(" || ")], ["node", "python3", "python", "py"])

                for other in {c[1] for c in CLIENTS.values()} - {variable}:
                    self.assertNotIn("${" + other + "}", command)

    def test_session_start_injects_the_rule_in_each_client_format(self):
        for client in CLIENTS:
            output = self.run_hook(client, "sessionStart" if client == "cursor" else "SessionStart", self.payload(client))
            text = output["additional_context"] if client == "cursor" else output["hookSpecificOutput"]["additionalContext"]

            if client != "cursor":
                self.assertEqual(output["hookSpecificOutput"]["hookEventName"], "SessionStart")
            self.assertIn("Ready Check is enabled", text)
            self.assertIn("check before push", text)

    def test_prompt_is_recorded_in_each_client(self):
        for client in CLIENTS:
            output = self.run_hook(client, "beforeSubmitPrompt" if client == "cursor" else "UserPromptSubmit",
                                   self.payload(client, prompt=f"Task from {client}"))
            if client == "cursor":
                self.assertIs(output["continue"], True)
                self.assertIn("Ready Check is enabled", output["additional_context"])
            else:
                self.assertIsNone(output)

        self.assertEqual(sorted(self.records()), ["Task from claude", "Task from codex", "Task from cursor"])

    def test_stop_reminds_in_claude_and_blocks_with_a_reason_in_codex(self):
        for client in ("claude", "codex"):
            self.run_hook(client, "SessionStart", self.payload(client))

        (self.repo / "a.php").write_text("<?php\n")
        claude = self.run_hook("claude", "Stop", self.payload("claude"))
        codex = self.run_hook("codex", "Stop", self.payload("codex"))
        self.assertEqual(claude["hookSpecificOutput"]["hookEventName"], "Stop")
        self.assertIn("Ready Check", claude["hookSpecificOutput"]["additionalContext"])
        self.assertEqual(codex["decision"], "block")
        self.assertIn("Ready Check", codex["reason"])

    def test_answer_hooks_match_only_question_tools_and_record_answers(self):
        matchers = {"claude": "AskUserQuestion", "codex": "request_user_input", "cursor": "[Qq]uestion"}

        for client, (path, _, events) in CLIENTS.items():
            event = next(name for name, action in events.items() if action == "answer")
            group = json.loads((PLUGIN / path).read_text(encoding="utf-8"))["hooks"][event][0]
            self.assertEqual(group["matcher"], matchers[client])
            tool = {"claude": "AskUserQuestion", "codex": "request_user_input", "cursor": "AskQuestion"}[client]
            payload = self.payload(client, tool_name=tool,
                                   tool_input={"questions": [{"question": f"Mode for {client}?"}]},
                                   tool_response={"answers": {f"Mode for {client}?": "background"}})
            self.assertIsNone(self.run_hook(client, event, payload))

        self.assertEqual(sorted(self.records()), [f"Q: Mode for {c}?\nA: background" for c in sorted(CLIENTS)])

    def test_fallback_interpreter_runs_when_python3_fails(self):
        folder = self.root / "bin"
        folder.mkdir()
        (folder / "python3").write_text("#!/bin/sh\nexit 127\n")
        (folder / "python").symlink_to(sys.executable)

        for name in ("git", "sh"):
            (folder / name).symlink_to(shutil.which(name))
        (folder / "python3").chmod(0o755)
        output = self.run_hook("cursor", "beforeSubmitPrompt", self.payload("cursor", prompt="Fallback task"), path=str(folder))
        self.assertIs(output["continue"], True)
        self.assertEqual(self.records(), ["Fallback task"])

    @unittest.skipUnless(shutil.which("node"), "The hook launcher needs Node.js")
    def test_missing_python_offers_installation_once(self):
        folder = self.root / "bin"
        folder.mkdir()

        for name in ("git", "sh", "node"):
            (folder / name).symlink_to(shutil.which(name))
        claude = self.run_hook("claude", "SessionStart", self.payload("claude"), path=str(folder))
        self.assertIn("Python 3.9 or newer was not found", claude["hookSpecificOutput"]["additionalContext"])
        self.assertIsNone(self.run_hook("claude", "Stop", self.payload("claude"), path=str(folder)))
        session = dict(self.payload("cursor", prompt="Task"), session_id=f"no-python-{self.root.name}")
        first = self.run_hook("cursor", "beforeSubmitPrompt", session, path=str(folder))
        again = self.run_hook("cursor", "beforeSubmitPrompt", session, path=str(folder))
        self.assertIn("offer to install Python", first["additional_context"])
        self.assertEqual(again, {"continue": True})

    @unittest.skipUnless(shutil.which("node"), "The hook launcher needs Node.js")
    def test_old_python_is_reported_instead_of_run(self):
        folder = self.root / "bin"
        folder.mkdir()
        (folder / "python3").write_text("#!/bin/sh\necho 2.7\n")
        (folder / "python3").chmod(0o755)

        for name in ("git", "sh", "node"):
            (folder / name).symlink_to(shutil.which(name))
        output = self.run_hook("claude", "SessionStart", self.payload("claude"), path=str(folder))
        self.assertIn("Found only python3 (2.7)", output["hookSpecificOutput"]["additionalContext"])


if __name__ == "__main__":
    unittest.main()
