import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
COMMAND = [sys.executable, "-B", str(PLUGIN / "scripts/ready-check.py")]


def smoke(reports=None, expected_platform=None):
    with tempfile.TemporaryDirectory(prefix="ready check vale ") as folder:
        root = Path(folder).resolve()
        project, data = root / "Demo project", root / "Managed tools"
        project.mkdir()
        (project / "README.md").write_text("Use a value, e.g. a number.\n", encoding="utf-8")
        env = {key: value for key, value in os.environ.items() if not key.startswith("READY_CHECK_")}
        env.update(READY_CHECK_DATA_DIR=str(data), PYTHONIOENCODING="utf-8")
        subprocess.run(["git", "init", "-b", "main"], cwd=project, env=env, check=True, capture_output=True)

        def run(action, *args, content=None, **options):
            result = subprocess.run([*COMMAND, action, "--project", str(project), *args],
                                    cwd=project, env=dict(env, **options), input=content, capture_output=True,
                                    encoding="utf-8", timeout=300)
            if result.returncode not in (0, 2):
                raise RuntimeError(result.stdout + result.stderr)
            return result.returncode, json.loads(result.stdout)

        def check(locale, kind, expected, rule=None, text=None, **options):
            args = ["--locale", locale, "--kind", kind, "--path", "README.md"]
            if text is not None:
                args.append("--stdin")
            code, result = run("prose", *args, content=text, **options)
            findings = {item["Check"] for items in result.get("findings", {}).values() for item in items}
            if result["status"] != expected or code != (2 if expected == "SETUP_REQUIRED" else 0):
                raise RuntimeError(json.dumps(result))
            if rule and (rule not in findings or result.get("source") != "ready-check"):
                raise RuntimeError(f"Expected {rule} in {json.dumps(result)}")
            return result

        for policy in ("ask", "never"):
            code, result = run("config", "set", "install", policy)
            if code:
                raise RuntimeError(json.dumps(result))
            report = check("en", "docs", "SETUP_REQUIRED")
            if report["install_policy"] != policy or (data / "vale").exists():
                raise RuntimeError(f"Vale installed with the {policy} policy")

        code, result = run("config", "set", "install", "auto")
        if code:
            raise RuntimeError(json.dumps(result))
        first = check("en", "docs", "FINDINGS", "Google.Latin")
        marker, = (data / "vale").glob("*/*/ready.json")
        install = json.loads(marker.read_text(encoding="utf-8"))
        platform = marker.parent.name
        if expected_platform and platform != expected_platform:
            raise RuntimeError(f"Expected native {expected_platform}, installed {platform}")
        timestamp = marker.stat().st_mtime_ns
        draft = check("en-US", "draft", "FINDINGS", "Microsoft.Foreign",
                      "Use a value, e.g. a number.\n", READY_CHECK_VALE_STYLE="microsoft")
        uk = check("uk-UA", "docs", "FINDINGS", "Ukrainian.Spelling", "Збережіть докуммент.\n")
        ru = check("ru-RU", "docs", "FINDINGS", "Russian.Spelling", "Сохраните докуммент.\n")
        check("uk-UA", "docs", "PASS", text="Збережіть документ.\n")
        if marker.stat().st_mtime_ns != timestamp or (project / "vale").exists():
            raise RuntimeError("The second prose check did not reuse the external installation")
        summary = dict(status="PASS", platform=platform, version=install["version"],
                       skipped_install_policies=["ask", "never"], first_check=first["status"],
                       reused_installation=True, draft=draft["status"], uk=uk["status"], ru=ru["status"])
        if reports:
            reports.mkdir(parents=True, exist_ok=True)
            (reports / "vale-demo.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(summary), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Check first-use Vale installation in a clean demo project.")
    parser.add_argument("--report-dir", type=Path)
    parser.add_argument("--expected-platform")
    options = parser.parse_args()
    smoke(options.report_dir, options.expected_platform)
