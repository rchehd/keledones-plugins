import argparse
import html as html_lib
import json
import re
import secrets
import shutil
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread, Timer
from urllib.parse import parse_qs, quote, urlsplit

import report_html
from project import toplevel
from ui_state import IDE_STATUSES, VIEWS, View, reviewed_source


ASSETS = Path(__file__).resolve().parent.parent / "ui"
TTL = 900
LOCAL_VIEWS = {"qa-results", "reflect"}
RANGE = re.compile(r"bytes=(\d*)-(\d*)")


def html():
    return (ASSETS / "dist/index.html").read_text(encoding="utf-8")


class LocalView(ThreadingHTTPServer):
    def __init__(self, view, revision=None):
        if view.kind not in LOCAL_VIEWS:
            raise ValueError("The local HTML view only displays QA results or the Reflect overview")
        super().__init__(("127.0.0.1", 0), Handler)
        self.view = view
        self.revision = revision
        self.host = f"127.0.0.1:{self.server_port}"
        self.token = secrets.token_urlsafe(32)
        self.url = f"http://{self.host}/#{self.token}"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def allowed_host(self):
        return self.headers.get("Host") == self.server.host

    def authorized(self):
        header = self.headers.get("Authorization", "").removeprefix("Bearer ")
        return header.isascii() and secrets.compare_digest(header, self.server.token)

    def respond(self, status, content_type, size, download_name=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(size))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        if download_name:
            self.send_header("Content-Disposition", "attachment; filename*=UTF-8''" + quote(download_name, safe=""))

    def send_bytes(self, data, content_type, status=200, html_page=False):
        self.respond(status, content_type, len(data))
        if html_page:
            self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; "
                             "style-src 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; media-src 'self'; "
                             "form-action 'none'; base-uri 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, data, status=200):
        self.send_bytes(json.dumps(data, ensure_ascii=False).encode(), "application/json", status)

    def do_GET(self):
        if not self.allowed_host():
            self.send_json({"error": "Unexpected request host"}, 403)
            return
        url = urlsplit(self.path)
        try:
            if url.path == "/":
                self.send_bytes(html().encode(), "text/html; charset=utf-8", html_page=True)
            elif url.path == "/state" and self.authorized():
                current = self.server.view.current(self.server.revision, require_current_round=True)
                self.send_json(current)
            elif url.path == "/asset":
                query = parse_qs(url.query)
                token = query.get("access", [""])[0]
                if not token.isascii() or not secrets.compare_digest(token, self.server.token):
                    self.send_json({"error": "Evidence access expired"}, 403)
                    return
                revision = query.get("revision", [""])[0]
                if self.server.revision is not None and revision != self.server.revision:
                    raise ValueError("This view is out of date. Open the current round or revision.")
                path, media_type = self.server.view.artifact(query.get("name", [""])[0], revision)
                download = query.get("download") == ["1"]
                self.send_asset(path, media_type, path.name if download else None)
            else:
                self.send_json({"error": "Resource unavailable"}, 404)
        except (OSError, ValueError, TypeError, KeyError) as error:
            if not isinstance(error, (BrokenPipeError, ConnectionResetError)):
                self.send_json({"error": str(error)}, 400)

    def send_asset(self, path, media_type, download_name):
        with path.open("rb") as source:
            size = path.stat().st_size
            header = self.headers.get("Range")
            if not header:
                self.respond(200, media_type, size, download_name)
                self.send_header("Accept-Ranges", "bytes")
                self.end_headers()
                shutil.copyfileobj(source, self.wfile, length=64_000)
                return
            match = RANGE.fullmatch(header)
            if not match or not any(match.groups()):
                self.unsupported_range(size)
                return
            left, right = match.groups()
            start = int(left) if left else max(0, size - int(right))
            end = min(int(right), size - 1) if left and right else size - 1
            if not 0 <= start <= end < size:
                self.unsupported_range(size)
                return
            remaining = end - start + 1
            self.respond(206, media_type, remaining, download_name)
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.send_header("Accept-Ranges", "bytes")
            self.end_headers()
            source.seek(start)
            while remaining:
                block = source.read(min(remaining, 64_000))
                if not block:
                    break
                self.wfile.write(block)
                remaining -= len(block)

    def unsupported_range(self, size):
        self.respond(416, "text/plain", 0)
        self.send_header("Content-Range", f"bytes */{size}")
        self.end_headers()


def start(view, ttl=TTL, revision=None):
    server = LocalView(view, revision)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()

    def close():
        timer.cancel()
        server.shutdown()
        server.server_close()

    timer = Timer(ttl, close)
    timer.daemon = True
    timer.start()
    return server.url, thread, close


def emit(data):
    print(json.dumps(data, ensure_ascii=False), flush=True)


def markdown_text(value):
    return re.sub(r"([\\`*_{}\[\]<>#+!|])", r"\\\1", " ".join(str(value).split()))


def qa_labels(data):
    translations = json.loads((ASSETS / "qa-labels.json").read_text(encoding="utf-8"))
    locale = data.get("locale", "en").lower().split("-")[0]
    defaults = translations.get(locale, translations["en"])
    labels = data.get("labels", {})
    return {**defaults, **labels, "presentation": {**defaults["presentation"], **labels.get("presentation", {})}}


def qa_markdown(data):
    labels = qa_labels(data)
    words = labels["presentation"]
    statuses = labels["statuses"]
    title = markdown_text(data.get("title") or labels["qaResults"])
    meta = [labels["round"] + " " + str(data["round"]), statuses.get(data.get("status"), data.get("status")),
            data.get("environment")]
    scenarios = sorted(data["scenarios"], key=lambda row: row.get("status") != "FAIL")
    counts = [f"{words['total']} {len(scenarios)}"]
    counts.extend(f"{label} {sum(row.get('status') == status for row in scenarios)}"
                  for status, label in statuses.items() if any(row.get("status") == status for row in scenarios))
    lines = [f"# {title}", "", " · ".join(markdown_text(item) for item in meta if item), "", " · ".join(counts)]
    for row in scenarios:
        status = row.get("status", "")
        heading = " · ".join(markdown_text(item) for item in (row["id"], row.get("title"),
                                                               statuses.get(status, status)) if item)
        lines.extend(("", f"## {heading}", ""))
        for key, label in (("expected", labels["expected"]), ("actual", labels["actual"]), ("impact", words["impact"])):
            if row.get(key):
                lines.append(f"- **{label}** {markdown_text(row[key])}")
        steps = row.get("steps")
        if steps:
            lines.extend(("", f"**{words['steps']}**", ""))
            for index, step in enumerate(steps if isinstance(steps, list) else [steps], 1):
                lines.append(f"{index}. {markdown_text(step)}")
        if row.get("log") or row.get("location"):
            lines.extend(("", "<details>", f"<summary>{html_lib.escape(words['technicalDetails'])}</summary>", ""))
            if row.get("log"):
                fence = "~" * max(3, max((len(run) for run in re.findall(r"~+", row["log"])), default=0) + 1)
                lines.extend((f"**{words['log']}**", "", f"{fence}text", row["log"], fence, ""))
            if row.get("location"):
                lines.extend((markdown_text(row["location"]), ""))
            lines.append("</details>")
        if row.get("artifacts"):
            lines.append("")
            for asset in row["artifacts"]:
                caption = markdown_text(asset.get("title") or asset["path"])
                side = asset.get("comparison", {}).get("side")
                phase = f"**{labels['media'][side]}** · " if side else ""
                lines.append(f"- {phase}[{caption}]({quote(asset['path'])})")
    for key in ("coverage", "limitations"):
        if data.get(key):
            lines.extend(("", f"## {words[key]}", "", markdown_text(data[key])))
    return "\n".join(lines)


WIDGET_TOOLS = {"requirements": "show_requirements", "qa-plan": "show_qa_plan", "qa-results": "show_qa_report",
                "review": "show_review_report", "reflect-proposals": "show_reflect_proposals"}


def next_step(view, args):
    target = f"snapshot={args.snapshot}" if view.kind == "reflect-proposals" else f"task={args.task}"
    return (f"Call the ready-ui tool {WIDGET_TOOLS[view.kind]} with project={view.root} and {target}, "
            "looking it up first when MCP tools load on demand.")


def main():
    parser = argparse.ArgumentParser(description="Prepare or serve a Ready Check HTML report, read a saved decision, or capture a review snapshot.")
    parser.add_argument("operation", choices=("snapshot", "prepare", "serve", "decision", "submit", "markdown"))
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument("--task")
    parser.add_argument("--view", required=True, choices=VIEWS)
    parser.add_argument("--input", help="JSON file relative to the task report")
    parser.add_argument("--ttl", type=int, default=TTL)
    parser.add_argument("--ide-status", choices=IDE_STATUSES, default="unverified")
    parser.add_argument("--tasks", type=int, default=10, help="Number of recent tasks in Reflect")
    parser.add_argument("--locale", default="en", help="Display language tag")
    parser.add_argument("--snapshot", help="Use the saved Reflect snapshot from reflect-collect")
    parser.add_argument("--revision", help="View revision from a widget message handed to chat")
    parser.add_argument("--decision", help="JSON decision line from a widget message handed to chat")
    args = parser.parse_args()
    try:
        if args.operation == "snapshot":
            root = toplevel(args.project)
            if args.view != "review" or not root:
                raise ValueError("A Git project and the review view are required for a source snapshot")
            emit(dict(status="PASS", reviewed_source=reviewed_source(root)))
            return 0
        view = View(args.project, args.task, args.view, args.ide_status, args.tasks, args.locale, args.snapshot)
        if args.operation == "prepare":
            if not args.input:
                raise ValueError("View preparation requires --input")
            prepared = view.prepare(args.input)
            result = {"status": "PASS", **prepared, "next": next_step(view, args)}

            if view.kind in report_html.VIEWS:
                result["html"] = str(report_html.write(view.directory, args.task))

            emit(result)
        elif args.operation == "submit":
            if not args.revision or not args.decision:
                raise ValueError("Submitting a chat decision requires --revision and --decision")

            request = json.loads(args.decision)

            if not isinstance(request, dict):
                raise ValueError("Expected a decision object")

            if view.kind == "qa-plan" and request.get("action") == "approve" and "declined_recordings" not in request:
                raise ValueError("Choose whether to record every selected scenario that proposes video")

            emit(dict(status="PASS", decision=view.submit(dict(request, revision=args.revision))))
        elif args.operation == "markdown":
            if view.kind != "qa-results":
                raise ValueError("Markdown export requires the QA results view.")
            print(qa_markdown(view.current(require_current_round=True)["data"]))
        elif args.operation == "decision":
            current = view.current()
            decision = view.decision(current)
            result = dict(status="PASS" if decision else "PENDING", decision=decision)
            if view.kind in ("qa-plan", "review", "reflect-proposals"):
                result["revision"] = current["revision"]
            if view.kind == "qa-results":
                previous = view.previous_gallery_decisions(current)
                result["previous_decisions"] = previous
                if previous:
                    result["status"] = "PASS"
            emit(result)
        else:
            if not 1 <= args.ttl <= TTL:
                raise ValueError(f"--ttl must be between 1 and {TTL} seconds")
            current = view.current(require_current_round=True)
            url, thread, _ = start(view, args.ttl, revision=current["revision"])
            emit(dict(status="PASS", url=url, expires_in=args.ttl))
            thread.join()
        return 0
    except (OSError, ValueError, TypeError, KeyError) as error:
        emit(dict(status="INCOMPLETE", reason=str(error)))
        return 2
