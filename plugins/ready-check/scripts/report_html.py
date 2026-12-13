import base64
import json
from pathlib import Path

from ui_state import ASSET_TYPES, identity, object_at


BUNDLE = Path(__file__).resolve().parent.parent / "ui/dist/index.html"
VIEWS = ("review", "qa-results")
TEXT_LIMIT = 32_000
IMAGE_LIMIT = 2_000_000
CLIP_LIMIT = 4_000_000
MEDIA_BUDGET = 12_000_000


def encoded(content, mime, truncated=False):
    return dict(mimeType=mime, blob=base64.b64encode(content).decode(), truncated=truncated)


def asset_type(name):
    return ASSET_TYPES.get(Path(name).suffix.lower(), "")


# Inlines evidence, so the page still shows it when sent alone; recordings come last and take what screenshots leave.
def embedded_media(directory, data):
    media = {}
    budget = MEDIA_BUDGET
    names = [asset["path"] for row in data.get("scenarios", []) for asset in row.get("artifacts", [])]

    for name in sorted(dict.fromkeys(names), key=lambda item: asset_type(item).startswith("video/")):
        path = directory / name
        mime = asset_type(name)

        if not mime or not path.is_file():
            continue

        if mime == "text/plain":
            with path.open("rb") as source:
                excerpt = source.read(TEXT_LIMIT + 1)

            media[name] = encoded(excerpt[:TEXT_LIMIT], mime, len(excerpt) > TEXT_LIMIT)
            continue

        size = path.stat().st_size
        limit = CLIP_LIMIT if mime.startswith("video/") else IMAGE_LIMIT

        if size <= min(limit, budget):
            media[name] = encoded(path.read_bytes(), mime)
            budget -= size

    return media


# Saves the latest review and QA views as one page that opens from disk, for clients that cannot show widgets.
def write(directory, task):
    views = []

    for kind in VIEWS:
        source = directory / f"ui-{kind}.json"

        if not source.is_file():
            continue

        data = object_at(source)
        view = dict(view=kind, task=task, revision=identity(data), data=data)

        if kind == "qa-results":
            view["embeddedMedia"] = embedded_media(directory, data)

        views.append(view)

    # A QA-only round leaves an older review view behind; its findings stay in report.md.
    if len(views) > 1 and views[0]["data"]["round"] < views[1]["data"]["round"]:
        views.pop(0)

    payload = json.dumps({"views": views}, ensure_ascii=False).replace("<", "\\u003c")
    page, marker, tail = BUNDLE.read_text(encoding="utf-8").rpartition("</body>")

    if not marker:
        raise ValueError("The widget bundle has no body")

    target = directory / "report.html"
    target.write_text(f'{page}<script type="application/json" id="ready-check-report">{payload}</script>'
                      f"{marker}{tail}", encoding="utf-8")
    return target
