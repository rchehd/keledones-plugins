import json
import os
import shutil
import subprocess
from unittest import skipUnless
from unittest.mock import patch

from helpers import PLUGIN, RepoTest
import native_settings
import settings


class NativeSettingsTest(RepoTest):
    def setUp(self):
        super().setUp()
        for prefix in (native_settings.PREFIX, native_settings.CLAUDE_PREFIX):
            for suffix in native_settings.OPTIONS.values():
                os.environ.pop(prefix + suffix, None)

    def test_native_fields_match_runtime_and_cursor_wiring(self):
        cursor = json.loads((PLUGIN / ".cursor-plugin/plugin.json").read_text(encoding="utf-8"))
        claude = json.loads((PLUGIN / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
        fields = {native_settings.PREFIX + suffix for suffix in native_settings.OPTIONS.values()}
        self.assertEqual(set(cursor["variables"]["properties"]), fields)
        self.assertEqual(cursor["mcpServers"]["ready-config"]["env"], {name: "${" + name + "}" for name in fields})
        self.assertEqual(set(claude["userConfig"]), {name.lower() for name in native_settings.OPTIONS.values()})
        for name in native_settings.INHERITABLE:
            suffix = native_settings.OPTIONS[name]
            choices = settings.CHOICES.get(name, {"true", "false"}) | {"inherit"}
            self.assertEqual(set(cursor["variables"]["properties"][native_settings.PREFIX + suffix]["enum"]), choices)
            self.assertEqual(set(claude["userConfig"][suffix.lower()]["options"]), choices)
        for key in native_settings.TEMPLATE_FILES:
            suffix = native_settings.OPTIONS[key]
            default_path = native_settings.bundled_template_path(key)
            self.assertEqual(cursor["variables"]["properties"][native_settings.PREFIX + suffix]["default"], default_path)
            self.assertEqual(claude["userConfig"][suffix.lower()]["default"], default_path)

    @skipUnless(shutil.which("node"), "Node.js is required for the plugin MCP launcher")
    def test_config_mcp_persists_defaults_and_clears_removed_values(self):
        requests = [dict(id=1, method="initialize", params={"protocolVersion": "2025-11-25"}),
                    dict(method="notifications/initialized"), dict(id=2, method="tools/list")]
        stdin = "".join(json.dumps(dict(jsonrpc="2.0", **request)) + "\n" for request in requests)

        def connect(client, **options):
            process = subprocess.run(["node", str(PLUGIN / "scripts/mcp.mjs"), "--config", client],
                                     env=dict(os.environ, **options), input=stdin, text=True, encoding="utf-8",
                                     capture_output=True, check=True)
            initialize, tools = map(json.loads, process.stdout.splitlines())
            self.assertEqual(initialize["result"]["serverInfo"]["name"], "ready-config")
            self.assertEqual(tools["result"]["tools"], [])

        settings.store("browser", "visible")
        settings.store("qaVideo", "marked", self.repo)
        (self.repo / "review.md").write_text("Review template\n", encoding="utf-8")
        connect("cursor", READY_CHECK_BROWSER="background", READY_CHECK_QA_VIDEO="failures", READY_CHECK_QA_EXECUTOR="named-agent",
                READY_CHECK_QA_AGENT="sonnet-low", READY_CHECK_REVIEW_EXECUTOR="named-agent", READY_CHECK_REVIEW_AGENT="review-local",
                READY_CHECK_CAPTURE_TASKS="false", READY_CHECK_RULES='["MUST: One line comment"]',
                READY_CHECK_REVIEW_FEEDBACK_TEMPLATE="review.md")
        connect("codex", READY_CHECK_BROWSER="ask")

        cursor = {"READY_CHECK_CLIENT": "cursor"}
        values = self.entry_json("config", "get", "--project", str(self.repo), env=cursor)["settings"]
        self.assertEqual(values["browser"], "background")
        self.assertEqual(values["qaVideo"], "marked")
        self.assertEqual((values["qaExecutor"], values["qaAgent"]), ("named-agent", "sonnet-low"))
        self.assertEqual((values["reviewExecutor"], values["reviewAgent"]), ("named-agent", "review-local"))
        self.assertFalse(values["captureTasks"])
        template = self.entry_json("template", "review-feedback", "--project", str(self.repo), env=cursor)
        self.assertEqual((template["source"], template["content"]), ("client", "Review template\n"))
        rules = self.entry_json("rules", "list", env=cursor)["rules"]
        self.assertEqual(rules, [{"source": "client settings", "must": True, "text": "One line comment"}])
        self.entry_json("customize", "disable", "One line comment", "--kind", "rule", "--scope", "project",
                        "--project", str(self.repo), env=cursor)
        self.assertEqual(self.entry_json("rules", "list", "--project", str(self.repo), env=cursor)["rules"], [])
        self.assertEqual(self.entry_json("config", "get", "browser", env={"READY_CHECK_CLIENT": "codex"})["settings"],
                         {"browser": "ask"})

        connect("cursor", READY_CHECK_BROWSER="inherit", READY_CHECK_QA_EXECUTOR="inherit", READY_CHECK_REVIEW_EXECUTOR="inherit",
                READY_CHECK_RULES="${READY_CHECK_RULES}")
        values = self.entry_json("config", "get", env=cursor)["settings"]
        self.assertEqual(values["browser"], "visible")
        self.assertEqual((values["qaExecutor"], values["qaAgent"]), ("current-chat", ""))
        self.assertEqual((values["reviewExecutor"], values["reviewAgent"]), ("current-chat", ""))
        self.assertEqual(self.entry_json("rules", "list", env=cursor)["rules"], [])

    def test_project_qa_agent_overrides_native_executor(self):
        project = ("--project", str(self.repo))
        native = {"CLAUDE_PLUGIN_OPTION_QA_EXECUTOR": "parent-model"}
        self.entry_json("config", "set", "qaExecutor", "named-agent", *project)
        self.entry_json("config", "set", "qaAgent", "team:qa-runner", *project)
        result = self.entry_json("config", "get", "qaExecutor", *project, env=native)
        self.assertEqual(result["settings"], {"qaExecutor": "named-agent"})
        self.assertEqual(self.entry_json("config", "get", "qaAgent", *project)["settings"], {"qaAgent": "team:qa-runner"})
        self.entry_json("config", "set", "qaAgent", "bad name", *project, code=2)
        self.entry_json("config", "unset", "qaExecutor", *project)
        result = self.entry_json("config", "get", "qaExecutor", *project, env=native)
        self.assertEqual(result["settings"], {"qaExecutor": "parent-model"})
        self.entry_json("config", "set", "qaExecutor", "agent:sonnet-low", *project)
        self.assertEqual(self.entry_json("config", "get", "qaExecutor", *project)["settings"], {"qaExecutor": "agent:sonnet-low"})

    def test_claude_session_hook_shares_options_with_later_commands(self):
        data = json.dumps({"cwd": str(self.repo), "session_id": "claude-native"})
        hook = ("hook", "session-start", "--client", "claude")
        options = {"CLAUDE_PLUGIN_OPTION_QA_QUESTIONS": "off", "CLAUDE_PLUGIN_OPTION_CAPTURE_TASKS": "false",
                   "CLAUDE_PLUGIN_OPTION_REMIND": "false", "CLAUDE_PLUGIN_OPTION_INSTALL": "ask",
                   "CLAUDE_PLUGIN_OPTION_REVIEW_EXECUTOR": "named-agent", "CLAUDE_PLUGIN_OPTION_REVIEW_AGENT": "review-local"}
        self.run_entry("consent", "no", "--project", str(self.repo), "--selection", "generic:local:.").check_returncode()
        context = self.entry_json(*hook, stdin=data, env=options)["hookSpecificOutput"]["additionalContext"]
        self.assertIn("Automatic Ready Check offers are off", context)
        self.assertNotIn("consent yes", context)
        with patch.dict(os.environ, {"READY_CHECK_CLIENT": "claude"}):
            values = settings.load(self.repo)
            self.assertEqual(values["qaQuestions"], "off")
            self.assertEqual((values["reviewExecutor"], values["reviewAgent"]), ("named-agent", "review-local"))
            self.assertEqual(settings.sources(self.repo)["qaQuestions"], "client")
            self.assertFalse(values["captureTasks"])

        self.entry_json(*hook, stdin=data)
        with patch.dict(os.environ, {"READY_CHECK_CLIENT": "claude"}):
            values = settings.load(self.repo)
            self.assertEqual(values["qaQuestions"], "always")
            self.assertEqual((values["reviewExecutor"], values["reviewAgent"]), ("current-chat", ""))
            self.assertTrue(values["captureTasks"])

    def test_prefilled_template_paths_keep_existing_fallbacks(self):
        fields = {native_settings.OPTIONS[key]: native_settings.bundled_template_path(key)
                  for key in native_settings.TEMPLATE_FILES}
        custom = self.root / "my-pr.md"
        custom.write_text("My PR template\n", encoding="utf-8")
        settings.store("pullRequestTemplate", str(custom))

        for prefix in (native_settings.PREFIX, native_settings.CLAUDE_PREFIX):
            environment = {prefix + name: default for name, default in fields.items()}
            pr = self.entry_json("template", "pr", "--project", str(self.repo), env=environment)
            self.assertEqual((pr["source"], pr["content"]), ("user", "My PR template\n"))
            comment = self.entry_json("template", "task-comment", "--project", str(self.repo), env=environment)
            self.assertEqual(comment["source"], "default")
