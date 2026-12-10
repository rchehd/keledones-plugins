import argparse
import json
import os
import sys
from pathlib import Path

import logs
from dependency_support import PLUGIN, data_root
from project import redirected, write_json


OPTIONS = {
    "browser": "BROWSER",
    "qaQuestions": "QA_QUESTIONS",
    "qaVideo": "QA_VIDEO",
    "qaExecutor": "QA_EXECUTOR",
    "qaAgent": "QA_AGENT",
    "reviewExecutor": "REVIEW_EXECUTOR",
    "reviewAgent": "REVIEW_AGENT",
    "install": "INSTALL",
    "valeSource": "VALE_SOURCE",
    "valeStyle": "VALE_STYLE",
    "valeConfigPath": "VALE_CONFIG_PATH",
    "remind": "REMIND",
    "captureTasks": "CAPTURE_TASKS",
    "widgets": "WIDGETS",
    "commitTemplate": "COMMIT_TEMPLATE",
    "pullRequestTemplate": "PULL_REQUEST_TEMPLATE",
    "taskCommentTemplate": "TASK_COMMENT_TEMPLATE",
    "reviewFeedbackTemplate": "REVIEW_FEEDBACK_TEMPLATE",
    "rules": "RULES",
}
DRAFT_TEMPLATES = {
    "commit": ("commitTemplate", "commit-message.txt"),
    "pr": ("pullRequestTemplate", "pull-request.md"),
    "task-comment": ("taskCommentTemplate", "task-comment.md"),
    "review-feedback": ("reviewFeedbackTemplate", "review-feedback.md"),
}
TEMPLATE_FILES = dict(DRAFT_TEMPLATES.values())
CLIENTS = ("claude", "cursor", "codex")
PREFIX = "READY_CHECK_"
CLAUDE_PREFIX = "CLAUDE_PLUGIN_OPTION_"
INHERITABLE = {"browser", "qaQuestions", "qaVideo", "qaExecutor", "reviewExecutor", "install", "remind", "captureTasks",
               "valeSource", "valeStyle", "widgets"}
PROTOCOLS = {"2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25", "2026-07-28"}


def active_client():
    explicit = os.environ.get("READY_CHECK_CLIENT")
    if explicit in CLIENTS:
        return explicit

    for client, variable in (("claude", "CLAUDE_CONFIG_DIR"), ("cursor", None), ("codex", "CODEX_HOME")):
        root = os.environ.get(variable) if variable else None
        config = Path(root).expanduser() if root else Path.home() / f".{client}"
        if PLUGIN.is_relative_to((config / "plugins").resolve()):
            return client

    for client, marker in (("claude", "CLAUDECODE"), ("cursor", "CURSOR_AGENT"), ("codex", "CODEX_THREAD_ID")):
        if os.environ.get(marker):
            return client
    return None


def snapshot_path(client):
    return data_root() / f"native-settings-{client}.json"


def read_snapshot(client):
    path = snapshot_path(client)
    try:
        if redirected(path) or not path.is_file():
            return {}
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return {key: value for key, value in data.items() if key in OPTIONS and isinstance(value, str)}
    except (OSError, ValueError, RuntimeError) as error:
        logs.error(f"Ignoring unreadable {client} preferences: {error}")
    return {}


def environment(prefix):
    values = {}
    for key, suffix in OPTIONS.items():
        name = prefix + suffix
        if name in os.environ:
            value = os.environ[name].strip()
            placeholders = (f"${{{name}}}", f"${{env:{name}}}", f"${{user_config.{suffix.lower()}}}")
            default_path = bundled_template_path(key)
            values[key] = "" if value in placeholders or value == default_path else value
    return values


def bundled_template_path(key):
    if filename := TEMPLATE_FILES.get(key):
        return f"${{PLUGIN_ROOT}}/templates/{filename}"
    return None


def load():
    client = active_client()
    values = read_snapshot(client) if client else {}
    values.update(environment(PREFIX))
    values.update(environment(CLAUDE_PREFIX))
    return {key: value for key, value in values.items() if value}


def sync(client):
    options = environment(CLAUDE_PREFIX if client == "claude" else PREFIX)
    values = {key: value for key, value in options.items() if value and (value != "inherit" or key not in INHERITABLE)}
    if values != read_snapshot(client):
        write_json(snapshot_path(client), values, data_root())


def main():
    parser = argparse.ArgumentParser(description="Sync native Ready Check options from a local MCP server.")
    parser.add_argument("client", choices=("codex", "cursor"))
    args = parser.parse_args()
    for line in sys.stdin.buffer:
        try:
            request = json.loads(line)
        except ValueError:
            continue
        if not isinstance(request, dict) or request.get("jsonrpc") != "2.0" or "id" not in request:
            continue
        reply = dict(jsonrpc="2.0", id=request["id"])
        method = request.get("method")
        if method == "initialize":
            try:
                sync(args.client)
            except (OSError, ValueError, RuntimeError) as error:
                reply["error"] = dict(code=-32603, message=f"Could not save Ready Check preferences: {error}")
            else:
                params = request.get("params")
                version = params.get("protocolVersion") if isinstance(params, dict) else None
                reply["result"] = dict(protocolVersion=version if isinstance(version, str) and version in PROTOCOLS
                                       else "2025-11-25", serverInfo=dict(name="ready-config", version="1.0.0"),
                                       capabilities=dict(tools={}))
        elif method in ("tools/list", "ping"):
            reply["result"] = dict(tools=[]) if method == "tools/list" else {}
        else:
            reply["error"] = dict(code=-32601, message="Method not found")
        print(json.dumps(reply), flush=True)
    return 0
