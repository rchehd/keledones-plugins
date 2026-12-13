import base64
import json
from pathlib import Path

from ui_state import ASSET_TYPES, identity, object_at


BUNDLE = Path(__file__).resolve().parent.parent / "ui/dist/index.html"
VIEWS = ("review", "qa-results")
TEXT_LIMIT = 32_000
IMAGE_LIMIT = 2_000_000
IMAGES_BUDGET = 12_000_000


def encoded(content, mime, truncated=False):
    return dict(mimeType=mime, blob=base64.b64encode(content).decode(), truncated=truncated)


# Inlines text excerpts and screenshots, so the page still shows them when sent alone to another device.
def embedded_media(directory, data):
    media = {}
    budget = IMAGES_BUDGET

    for row in data.get("scenarios", []):
        for asset in row.get("artifacts", []):
            path = directory / asset["path"]
            mime = ASSET_TYPES.get(path.suffix.lower(), "")

            if asset["path"] in media or not path.is_file():
                continue

            if mime == "text/plain":
                with path.open("rb") as source:
                    excerpt = source.read(TEXT_LIMIT + 1)

                media[asset["path"]] = encoded(excerpt[:TEXT_LIMIT], mime, len(excerpt) > TEXT_LIMIT)
                continue

            size = path.stat().st_size

            if mime.startswith("image/") and size <= min(IMAGE_LIMIT, budget):
                media[asset["path"]] = encoded(path.read_bytes(), mime)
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

    payload = json.dumps({"views": views}, ensure_ascii=False).replace("<", "\\u003c")
    page, marker, tail = BUNDLE.read_text(encoding="utf-8").rpartition("</body>")

    if not marker:
        raise ValueError("The widget bundle has no body")

    target = directory / "report.html"
    target.write_text(f'{page}<script type="application/json" id="ready-check-report">{payload}</script>'
                      f"{marker}{tail}", encoding="utf-8")
    return target
