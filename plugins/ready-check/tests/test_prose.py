import json
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

from helpers import RepoTest
import prose


class ProseTest(RepoTest):
    def draft(self, *options, locale="en", code=0, **kwargs):
        return self.entry_json("prose", "--project", str(self.repo), "--kind", "draft",
                               "--locale", locale, "--path", "README.md", *options, code=code, **kwargs)

    def test_project_and_disabled_modes_skip_without_setup(self):
        for mode, reason in (("project", "no Vale configuration"), ("off", "turned off")):
            with self.subTest(mode=mode):
                result = self.draft("--stdin", env={"READY_CHECK_VALE_SOURCE": mode})
                self.assertEqual(result["status"], "SKIPPED")
                self.assertIn(reason, result["reason"])

    def test_bundled_styles_skip_unsupported_languages(self):
        result = self.draft("--stdin", locale="pl-PL", env={"READY_CHECK_VALE_SOURCE": "ready-check"})
        self.assertEqual(result["status"], "SKIPPED")
        self.assertIn("pl-PL", result["reason"])

    def test_setup_required_reports_install_policy(self):
        self.entry_json("config", "set", "install", "never", "--project", str(self.repo))
        result = self.draft("--stdin", code=2, stdin="A short draft.\n",
                            env={"READY_CHECK_VALE_SOURCE": "ready-check"})
        self.assertEqual((result["status"], result["install_policy"]), ("SETUP_REQUIRED", "never"))

    def test_invalid_input_does_not_trigger_automatic_setup(self):
        self.entry_json("config", "set", "install", "auto")
        args = SimpleNamespace(project=self.repo, path="missing.md", locale="en", kind="docs", stdin=False)
        with patch.object(prose, "setup_vale") as setup:
            with self.assertRaisesRegex(ValueError, "Prose file is missing"):
                prose.lint(args)
        setup.assert_not_called()

    def test_project_configuration_takes_precedence_for_unsaved_drafts(self):
        config = self.repo / "team" / "vale.ini"
        config.parent.mkdir()
        config.touch()
        self.entry_json("config", "set", "valeConfigPath", "team/vale.ini", "--project", str(self.repo))
        content = "Збережіть документ.\n".encode()
        findings = {"README.md": [{"Check": "Team.Style"}]}
        args = SimpleNamespace(project=self.repo, path="README.md", locale="uk-UA", kind="draft", stdin=True)
        with patch.object(prose, "managed", return_value=(self.root, None)), \
                patch.object(prose, "find_command", return_value="vale"), \
                patch.object(prose.sys, "stdin", SimpleNamespace(buffer=BytesIO(content))), \
                patch.object(prose, "execute", return_value=(1, json.dumps(findings).encode(), b"")) as execute:
            report = prose.lint(args)
        self.assertEqual((report["status"], report["source"]), ("FINDINGS", "project"))
        self.assertEqual(report["findings"], findings)
        execute.assert_called_once_with(["vale", "--no-global", f"--config={config}", "--output=JSON",
                                         "--path=README.md"], self.repo, timeout=45, input=content)

    def test_bundled_mode_ignores_the_project_configuration(self):
        (self.repo / ".vale.ini").touch()
        self.entry_json("config", "set", "valeSource", "ready-check", "--project", str(self.repo))
        self.entry_json("config", "set", "valeStyle", "microsoft", "--project", str(self.repo))
        document = self.repo / "sample.md"
        document.write_text("A document.", encoding="utf-8")
        args = SimpleNamespace(project=self.repo, path=document.name, locale="en-GB", kind="docs", stdin=False)
        with patch.object(prose, "managed", return_value=(self.root, "vale")), \
                patch.object(prose, "execute", return_value=(0, b"{}", b"")) as execute:
            report = prose.lint(args)
        self.assertEqual((report["status"], report["source"]), ("PASS", "ready-check"))
        self.assertEqual(report["config"], str(self.root / "docs-microsoft.ini"))
        self.assertEqual(execute.call_args.args[0][-1], str(document))

    def test_path_cannot_escape_the_project(self):
        result = self.entry_json("prose", "--project", str(self.repo), "--locale", "en", "--path", "../note.md", code=2)
        self.assertEqual(result["status"], "INCOMPLETE")
        self.assertIn("project-relative", result["reason"])
