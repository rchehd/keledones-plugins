import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from process_support import execute
from core_scope import git, own

DEFINITIONS = {
    ".py": [re.compile(r"^\s*(?:async\s+)?def\s+(\w+)"), re.compile(r"^\s*class\s+(\w+)")],
    ".php": [re.compile(r"\bfunction\s+&?(\w+)\s*\("),
             re.compile(r"^\s*(?:(?:abstract|final|readonly)\s+)*(?:class|interface|trait|enum)\s+(\w+)")],
    ".go": [re.compile(r"^func\s+(?:\([^)]*\)\s*)?(\w+)"), re.compile(r"^type\s+(\w+)")],
}
IGNORED = {"main", "init", "setUp", "tearDown"}
MAX_FILES = 200
CHUNK = 200
HIT = re.compile(r"^(.*?):(\d+):(.*)$")
DIFF = ("-U0", "--no-renames", "--relative")


def empty():
    return dict(symbols=[], lines={}, stale={}, truncated=False)


def ignored(name):
    return name.startswith("__") or len(name) < 4 or name in IGNORED


def defined(path, text):
    names = set()

    for pattern in DEFINITIONS.get(Path(path).suffix, ()):
        match = pattern.search(text)

        if match:
            names.add(match[1])
    return names


def patch_definitions(patch):
    removed, added = set(), set()
    suffix, header = "", True

    for row in patch.splitlines():
        if row.startswith("diff --git"):
            suffix, header = "", True
        elif header and row.startswith(("--- ", "+++ ")):
            name = row[4:].split("\t")[0]

            if name != "/dev/null":
                suffix = Path(name).suffix
        elif row.startswith("@@"):
            header = False
        elif not header and row[:1] in "+-":
            (added if row[0] == "+" else removed).update(defined("x" + suffix, row[1:]))
    return removed, added


def diff_definitions(project, scope):
    files = [p for p in scope["changed_files"] if Path(p).suffix in DEFINITIONS]
    removed, added = set(), set()

    for start in range(0, len(files), CHUNK):
        chunk = ("--", *files[start:start + CHUNK])
        patches = []

        if scope["mode"] == "base":
            patches.append(git(project, "--literal-pathspecs", "diff", *DIFF, "--no-ext-diff", "--no-textconv",
                               scope["merge_base"], *chunk))
        else:
            for sha in scope["commits"]:
                patches.append(git(project, "--literal-pathspecs", "show", *DIFF, "--format=", sha, *chunk))
            patches.append(git(project, "--literal-pathspecs", "diff", *DIFF, "HEAD", *chunk))

        for patch in patches:
            old, new = patch_definitions(patch.decode(errors="replace"))
            removed |= old
            added |= new
    return removed, added


def search(project, symbols, suffixes, timeout=120):
    args = ["git", "grep", "-n", "-I", "-w", "-F"]

    for name in symbols:
        args += ["-e", name]
    code, stdout, stderr = execute([*args, "--", *("*" + s for s in suffixes)], project, timeout=timeout)

    if code == 1:
        return []

    if code:
        raise ValueError(stderr.decode(errors="replace").strip() or "Git grep failed")
    return [m.groups() for m in map(HIT.match, stdout.decode(errors="replace").splitlines()) if m]


def callers(project, scope, spec, keep):
    removed, _ = diff_definitions(project, scope)
    symbols = sorted(name for name in removed if not ignored(name))

    if not symbols:
        return empty()
    suffixes = sorted(s for s in spec.code_extensions if s in DEFINITIONS)

    if not suffixes:
        return empty()
    names = set(symbols)
    changed = set(scope["changed_files"])
    found, references = set(), {}
    lines = {}

    for path, number, text in search(project, symbols, suffixes):
        own_names = defined(path, text) & names
        found |= own_names
        used = (set(re.findall(r"\w+", text)) & names) - own_names

        if not used or own(path) or not keep(path):
            continue

        for name in used:
            references.setdefault(name, []).append((path, int(number)))

        if path not in changed:
            lines.setdefault(path, set()).add(int(number))
    stale = {name: references[name] for name in symbols if name not in found and name in references}
    files = sorted(lines)

    return dict(symbols=symbols, lines={f: lines[f] for f in files[:MAX_FILES]}, stale=stale,
                truncated=len(files) > MAX_FILES)
