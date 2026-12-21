#!/usr/bin/env python3
"""Print "<plugin> <release tag>" for each plugin added or updated in the Claude catalog since a base commit."""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ".claude-plugin/marketplace.json"
VERSION = re.compile(r"^v?\d[\w.+-]*$")


def plugins(text):
    entries = json.loads(text).get("plugins") or []

    return {entry["name"]: entry for entry in entries if isinstance(entry, dict) and "name" in entry}


def release_key(entry):
    entry = entry if isinstance(entry, dict) else {}

    return entry.get("source"), entry.get("version")


def catalog_at(commit):
    try:
        result = subprocess.run(["git", "show", f"{commit}:{CATALOG}"], cwd=ROOT, capture_output=True, text=True, check=True)
    except subprocess.CalledProcessError:
        return {}

    return plugins(result.stdout)


def version(entry):
    source = entry.get("source")

    if isinstance(source, str):
        number = str(entry.get("version") or "").removeprefix("v")

        return f"v{number}" if number else ""

    source = source if isinstance(source, dict) else {}
    ref = source.get("ref") or ""
    sha = source.get("sha") or ""

    if VERSION.match(ref):
        return ref

    return sha[:7]


def main():
    if len(sys.argv) != 2:
        print("usage: released-plugins.py <base commit>", file=sys.stderr)
        return 2

    try:
        before = catalog_at(sys.argv[1])
        after = plugins((ROOT / CATALOG).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    for name, entry in sorted(after.items()):
        if release_key(before.get(name)) == release_key(entry):
            continue

        tag = version(entry)

        if not tag:
            print(f"warning: {name} has no version ref or sha, no release made", file=sys.stderr)
            continue

        print(f"{name} {name}-{tag}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
