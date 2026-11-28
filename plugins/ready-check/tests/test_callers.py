import json
import subprocess
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

from helpers import RepoTest

PLUGIN = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PLUGIN / "scripts"))
sys.path.insert(0, str(PLUGIN / "profiles/_shared/core"))
import core_callers
import core_main
from core_checks import Lint

PYTHON = PLUGIN / "profiles/python/scripts/checks.py"


def spec(*extensions):
    return SimpleNamespace(code_extensions=set(extensions))


class CallersTest(RepoTest):
    def write(self, name, text):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def commit(self, message="c"):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def scope(self, mode="base", commits=None):
        changed = [p for p in self.git("diff", "--name-only", "--no-renames", "main").split("\n") if p]
        base = self.git("rev-parse", "main").strip()
        return dict(mode=mode, merge_base=base, commits=commits, changed_files=changed)

    def collect(self, extension, scope=None):
        return core_callers.callers(self.repo, scope or self.scope(), spec(extension), lambda path: True)

    def seed_python(self):
        self.write("lib.py", "def total(a):\n    return a\n\n\ndef keep_me():\n    return 1\n")
        self.write("user.py", "import lib\n\nold = undefined_name\nvalue = lib.total(1)\nother = 2\n")
        self.commit("seed")
        self.git("checkout", "-q", "-b", "work")

    def test_removed_function_is_stale(self):
        self.seed_python()
        self.write("lib.py", "def keep_me():\n    return 1\n")
        found = self.collect(".py")

        self.assertEqual(found["symbols"], ["total"])
        self.assertEqual(found["stale"], {"total": [("user.py", 4)]})
        self.assertEqual(found["lines"], {"user.py": {4}})

    def test_renamed_function_is_stale(self):
        self.seed_python()
        self.write("lib.py", "def sum_all(a):\n    return a\n\n\ndef keep_me():\n    return 1\n")
        found = self.collect(".py")

        self.assertEqual(found["stale"], {"total": [("user.py", 4)]})

    def test_signature_change_collects_callers_without_warning(self):
        self.seed_python()
        self.write("lib.py", "def total(a, b):\n    return a\n\n\ndef keep_me():\n    return 1\n")
        found = self.collect(".py")

        self.assertEqual(found["stale"], {})
        self.assertEqual(found["lines"], {"user.py": {4}})

    def test_dunder_and_short_names_are_ignored(self):
        self.write("lib.py", "class Box:\n    def __init__(self):\n        pass\n\n    def run(self):\n        pass\n")
        self.write("user.py", "import lib\n\nlib.Box().run()\n")
        self.commit("seed")
        self.git("checkout", "-q", "-b", "work")
        self.write("lib.py", "class Box:\n    def __init__(self, a):\n        pass\n\n    def run(self, a):\n        pass\n")
        found = self.collect(".py")

        self.assertEqual(found, core_callers.empty())

    def test_php_method_and_class_removal(self):
        self.write("src/Service.php", "<?php\nfinal class Billing\n{\n    public function charge($a) {}\n}\n")
        self.write("src/Use.php", "<?php\n$b = new Billing();\n$b->charge(1);\n$x = 1;\n")
        self.commit("seed")
        self.git("checkout", "-q", "-b", "work")
        self.write("src/Service.php", "<?php\n")
        found = self.collect(".php")

        self.assertEqual(found["symbols"], ["Billing", "charge"])
        self.assertEqual(found["stale"], {"Billing": [("src/Use.php", 2)], "charge": [("src/Use.php", 3)]})
        self.assertEqual(found["lines"], {"src/Use.php": {2, 3}})

    def test_go_function_with_receiver(self):
        self.write("a/a.go", "package a\n\nfunc (s *Store) Fetch(id int) int { return id }\n")
        self.write("b/b.go", "package b\n\nfunc use(s *a.Store) int { return s.Fetch(1) }\n")
        self.commit("seed")
        self.git("checkout", "-q", "-b", "work")
        self.write("a/a.go", "package a\n")
        found = self.collect(".go")

        self.assertEqual(found["symbols"], ["Fetch"])
        self.assertEqual(found["stale"]["Fetch"], [("b/b.go", 3)])

    def test_commits_mode_collects_commits_and_uncommitted_edits(self):
        self.write("a.py", "def alpha_one():\n    pass\n\n\ndef beta_two():\n    pass\n")
        self.write("c.py", "alpha_one()\nbeta_two()\n")
        self.commit("seed")
        self.write("a.py", "def beta_two():\n    pass\n")
        self.commit("remove alpha")
        sha = self.git("rev-parse", "HEAD").strip()
        self.write("a.py", "")
        scope = dict(mode="commits", commits=[sha], merge_base=None, changed_files=["a.py"])
        removed, added = core_callers.diff_definitions(self.repo, scope)

        self.assertEqual(removed, {"alpha_one", "beta_two"})
        self.assertEqual(added, set())

    def test_deleted_file_counts(self):
        self.seed_python()
        (self.repo / "lib.py").unlink()
        found = self.collect(".py")

        self.assertEqual(sorted(found["symbols"]), ["keep_me", "total"])

    def test_truncation_at_200_files(self):
        self.write("lib.py", "def gone():\n    pass\n")
        for number in range(205):
            self.write(f"m{number:03d}.py", "gone()\n")
        self.commit("seed")
        self.git("checkout", "-q", "-b", "work")
        self.write("lib.py", "")
        found = self.collect(".py")

        self.assertTrue(found["truncated"])
        self.assertEqual(len(found["lines"]), 200)

    def test_caller_check_drops_findings_outside_caller_lines(self):
        definition = {"id": "mypy", "callers": True}
        found = dict(lines={"user.py": {4}})
        lines = core_main.check_lines(definition, {"lib.py": None}, found)
        runner = SimpleNamespace(root=str(self.repo))
        lint = Lint.__new__(Lint)
        lint.runner, lint.project, lint.linked_path, lint.lines, lint.findings, lint.check = runner, self.repo, None, lines, [], "mypy"
        lint.add("user.py", 3, "legacy", filter_lines=True)
        lint.add("user.py", 4, "caller", filter_lines=True)
        lint.add("lib.py", 9, "changed", filter_lines=True)

        self.assertEqual([f["message"] for f in lint.findings], ["caller", "changed"])
        self.assertEqual(core_main.widen(definition, ["lib.py"], found), ["lib.py", "user.py"])
        self.assertEqual(core_main.widen({"id": "ruff"}, ["lib.py"], found), ["lib.py"])
        self.assertEqual(core_main.check_lines({"id": "ruff"}, {"lib.py": None}, found), {"lib.py": None})

    def test_static_run_reports_callers_check(self):
        self.write("pyproject.toml", "[project]\nname = 'x'\n")
        self.seed_python()
        self.write("lib.py", "def keep_me():\n    return 1\n")
        process = subprocess.run([sys.executable, "-B", str(PYTHON), "static", "--project", str(self.repo), "--base", "main"],
                                 capture_output=True, text=True, encoding="utf-8")
        result = json.loads(process.stdout)
        check = next(c for c in result["checks"] if c["id"] == "callers")

        self.assertEqual(check["status"], "PASS")
        self.assertEqual([(f["file"], f["line"], f["severity"]) for f in check["findings"]], [("user.py", 4, "warning")])
        self.assertEqual(result["scope"]["caller_files"], ["user.py"])
        self.assertEqual(result["scope"]["changed_symbols"], ["total"])
        self.assertFalse(result["scope"]["callers_truncated"])


if __name__ == "__main__":
    unittest.main()
