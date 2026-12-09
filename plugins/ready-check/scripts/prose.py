import argparse
import json
import sys
from pathlib import Path

import settings
from dependency_support import data_root
from process_support import execute, find_command
from project import toplevel
from prose_tools import managed, setup as setup_vale

MAX_DRAFT = 2_000_000


def project_config(project, values):
    configured = values["valeConfigPath"]
    if configured:
        path = (project / Path(configured).expanduser()).resolve()
        if not path.is_file():
            raise ValueError(f"Vale config is missing: {path}")
        return path
    return next((project / name for name in (".vale.ini", "_vale.ini", "vale.ini", ".vale", "_vale")
                 if (project / name).is_file()), None)


def lint(args):
    workspace = args.project.resolve(strict=True)
    project = toplevel(workspace) or workspace
    if not project.is_dir():
        raise ValueError("Prose checking requires a directory")
    values = settings.load(project)
    mode = values["valeSource"]
    if mode == "off":
        return dict(status="SKIPPED", reason="Vale is turned off")
    path = Path(args.path)
    if path.is_absolute() or path.drive or ".." in path.parts:
        raise ValueError("Use a project-relative prose path")
    target = (project / path).resolve()
    if not path.suffix or not target.is_relative_to(project):
        raise ValueError("The prose path must stay in the project and have a file extension")
    config = project_config(project, values) if mode != "ready-check" else None
    language = args.locale.lower().split("-")[0]
    if mode == "project" and not config:
        return dict(status="SKIPPED", reason="This project has no Vale configuration")
    if not config and language not in {"en", "uk", "ru"}:
        return dict(status="SKIPPED", reason=f"Use a project Vale configuration for locale {args.locale}")
    if args.stdin:
        content = sys.stdin.buffer.read(MAX_DRAFT + 1)
        if not content or len(content) > MAX_DRAFT:
            raise ValueError("Provide a non-empty UTF-8 draft no larger than 2 MB")
        content.decode("utf-8")
        vale_path = f"--path={path.as_posix()}"
    else:
        if not target.is_file():
            raise ValueError(f"Prose file is missing: {path}")
        content = b""
        vale_path = str(target)
    directory, executable = managed()
    source = "project" if config else "ready-check"
    if not executable and config:
        executable = find_command("vale")
    if not executable:
        if values["install"] != "auto":
            return dict(status="SETUP_REQUIRED", install_policy=values["install"],
                        reason="Use Ready Check setup --component vale to install or refresh Vale")
        try:
            setup_vale(project, data_root(), dry_run=False, timeout=180)
        except (OSError, ValueError) as error:
            raise ValueError(f"Vale setup failed: {error}") from error
        directory, executable = managed()
        if not executable:
            raise ValueError("Vale setup completed without a managed executable")
    if config is None:
        preset = f"{args.kind}-{values['valeStyle']}" if language == "en" else language
        config = directory / f"{preset}.ini"
    command = [executable, "--no-global", f"--config={config}", "--output=JSON", vale_path]
    code, stdout, stderr = execute(command, project, timeout=45, input=content)
    warning = stderr.decode("utf-8", errors="replace").strip()
    if code not in (0, 1):
        raise ValueError(warning or f"Vale exited with code {code}")
    alerts = json.loads(stdout.decode("utf-8"))
    if not isinstance(alerts, dict) or any(not isinstance(items, list) for items in alerts.values()):
        raise ValueError("Vale returned an invalid findings report")
    return dict(status="FINDINGS" if any(alerts.values()) else "PASS", source=source,
                locale=args.locale, config=str(config), findings=alerts, diagnostics=warning)


def main():
    parser = argparse.ArgumentParser(description="Check a local document or draft with Vale.")
    parser.add_argument("--project", type=Path, default=Path.cwd())
    parser.add_argument("--locale", required=True, help="Language of the checked text")
    parser.add_argument("--kind", choices=("docs", "draft"), default="docs")
    parser.add_argument("--path", required=True, help="Project-relative file or intended draft path")
    parser.add_argument("--stdin", action="store_true", help="Read the draft from standard input")
    args = parser.parse_args()
    try:
        result = lint(args)
    except (OSError, ValueError) as error:
        result = dict(status="INCOMPLETE", reason=str(error))
    print(json.dumps(dict(schema_version=1, action="prose", **result), ensure_ascii=True))
    return 2 if result["status"] in {"SETUP_REQUIRED", "INCOMPLETE"} else 0


if __name__ == "__main__":
    sys.exit(main())
