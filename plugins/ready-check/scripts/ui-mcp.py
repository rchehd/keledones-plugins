import base64
import json
import os
import secrets
import sys
from datetime import datetime
from time import monotonic
from urllib.parse import quote, unquote, urlencode, urlsplit

import settings
from dependency_support import data_root
from project import toplevel, write_json
from ui import TTL, emit, html, markdown_text, qa_labels, start
from ui_state import ASSET_TYPES, QA_TRIAGE, TEXT_REVIEW_ACTIONS, TRIAGE, View


APP_URI = "ui://ready-check/qa-results.html"
REVIEW_URI = "ui://ready-check/review.html"
PLAN_URI = "ui://ready-check/qa-plan.html"
REQUIREMENTS_URI = "ui://ready-check/requirements.html"
REFLECT_URI = "ui://ready-check/reflect.html"
PROPOSALS_URI = "ui://ready-check/reflect-proposals.html"
SETTINGS_URI = "ui://ready-check/settings.html"
APP_MIME = "text/html;profile=mcp-app"
UI_EXTENSION = "io.modelcontextprotocol/ui"
MEDIA_URI = "ready-check-media://evidence/"
MEDIA_LIMIT = 4_000_000
PREVIEW_LIMIT = 3_000_000
PREVIEW_FILE_LIMIT = 1_500_000
TEXT_PREVIEW_LIMIT = 32_000
SSH_MEDIA_LIMIT = 2_000_000
SHOW_TOOL = "show_qa_report"
MEDIA_TOOL = "read_qa_media"
REPORT_LINK_TOOL = "get_qa_report_link"
SUBMIT_QA_TOOL = "submit_qa_decisions"
SHOW_REVIEW_TOOL = "show_review_report"
SUBMIT_REVIEW_TOOL = "submit_review_decisions"
SHOW_PLAN_TOOL = "show_qa_plan"
SUBMIT_PLAN_TOOL = "submit_qa_plan_decision"
SHOW_REQUIREMENTS_TOOL = "show_requirements"
SUBMIT_REQUIREMENTS_TOOL = "submit_requirements_decision"
SHOW_REFLECT_TOOL = "show_reflect_report"
SHOW_PROPOSALS_TOOL = "show_reflect_proposals"
SUBMIT_PROPOSALS_TOOL = "submit_reflect_proposals"
SHOW_SETTINGS_TOOL = "show_settings"
SUBMIT_SETTINGS_TOOL = "submit_settings"
SHOWN_WIDGET = ("When the widget is shown, finish the reply without a follow-up question in chat or a native "
                "question tool. Keep the composer available for widget actions. Use the chat fallback only if "
                "the tool is unavailable, the call fails, the client cannot render the widget, or the user reports "
                "that the widget did not appear.")
NO_WIDGET = ("No widget was shown: {reason}. Use the chat fallback now: put the full content and the user's "
             "choices in this reply, with the links above.")
SEND_FILES = ("Claude Code: when SendUserFile is available, send {files} with display render in this reply. The sent file "
              "replaces every report or plan link asked for above, so write no links to Ready Check files in the text. "
              "A phone or browser may not draw the widget, so the user can also type the decisions in the chat.")
NO_WIDGET_REASONS = dict(client="this client does not declare MCP Apps support",
                         setting="the widgets setting is off")
SHOWN_QA = ("The widget shows these results. Decisions for failed scenarios may return in the chat. "
            "Reply in one line with the QA verdict and this report link.")
SHOWN_REVIEW = ("The widget shows the findings. Decisions may return in the chat. "
                "Reply in one line with the review status and this report link, then wait for the user.")
SHOWN_COMMENTS = ("The widget is read-only. Reply in one line with the verdict and report link. "
                  "Keep actionable draft comments in the report and wait for an explicit request to post them.")
SHOWN_RESULTS = ("The widget shows the findings, the review verdict and the review results with a copy button. Reply in one "
                 "line with the review verdict and this report link; do not repeat the results.")
SHOWN_PLAN = ("Finish the turn with the Markdown plan link and one short sentence inviting the user to approve "
              "or request changes in the widget. Keep scenarios, environment, test data and recording details in "
              "the widget and the file. If the widget prepares a draft in the composer, the user can send it there.")
SHOWN_REQUIREMENTS = ("Keep the criteria in the widget and report. Reply in one line with the report link and "
                      "direct the user to the widget to submit their decisions.")
SHOWN_PROPOSALS = ("The widget shows the proposals and collects the user's decisions. Reply in one line and end the turn; "
                   "do not repeat the proposals.")
SHOWN_SETTINGS = ("Direct the user to the widget controls in one line. Keep the settings in the widget. "
                  "Follow the setup skill when the user sends a PhpStorm connection request from the widget.")
SHOWN_REFLECT = ("For an overview-only request, reply in one line with the task count and period. "
                 "Keep the overview in the widget.")


def tool(name, description, fields, metadata):
    return dict(name=name, description=description, _meta={"ui": metadata},
                annotations={"readOnlyHint": True, "openWorldHint": False},
                inputSchema=dict(type="object", required=fields, additionalProperties=False,
                                 properties={field: {"type": "string"} for field in fields}))


def media_tool(metadata):
    media = tool(MEDIA_TOOL, "Load image, video or text evidence for the open QA report.", ["handle", "path"], metadata)
    media["inputSchema"]["properties"].update({field: {"type": "string"} for field in ("project", "task", "revision")})
    return media


def settings_tool():
    submit = tool(SUBMIT_SETTINGS_TOOL, "Save the settings the user changed in the settings widget.",
                  ["handle", "request"], {"resourceUri": SETTINGS_URI, "visibility": ["app"]})
    submit["annotations"]["readOnlyHint"] = False
    text = {"type": "string", "maxLength": 20000}
    item = lambda required, **fields: dict(type="object", required=required, additionalProperties=False, properties=fields)
    submit["inputSchema"]["properties"]["request"] = item([], phpstorm={"enum": ["connect", "disconnect"]},
        changes={"type": "array", "items": item(["key", "value"], key={"type": "string"},
                                                value={"type": ["string", "boolean"]})},
        templates={"type": "array", "items": item(["key"], key={"type": "string"}, content=text, reset={"const": True})},
        rules={"type": "array", "items": item(["action"], action={"enum": ["add", "replace", "remove"]},
                                              source={"type": "string"}, text=text, new=text, must={"type": "boolean"})},
        profiles={"type": "array", "items": item(["profile", "runner", "application"], profile={"type": "string"},
                                                 runner={"type": "string"}, application={"type": "string"})})
    return submit


def result(text, data):
    return dict(content=[dict(type="text", text=text)], structuredContent=data)


def plan_tool():
    submit = tool(SUBMIT_PLAN_TOOL, "Save the user's approval or change request for the current QA plan.",
                  ["handle", "decision"], {"resourceUri": PLAN_URI, "visibility": ["app"]})
    ids = {"type": "array", "items": {"type": "string"}, "uniqueItems": True}
    entry = {"type": "string", "maxLength": 4000}
    approve = dict(action={"const": "approve"}, selected=ids, recordings=ids, declined_recordings=ids,
                   skip_reasons={"type": "object", "additionalProperties": entry})
    revise = dict(action={"const": "revise"}, feedback=entry, edits={"type": "object", "additionalProperties": entry})
    submit["annotations"]["readOnlyHint"] = False
    submit["inputSchema"]["properties"]["decision"] = {"oneOf": [
        dict(type="object", properties=fields, required=required, additionalProperties=False)
        for fields, required in ((approve, list(approve)), (revise, ["action"]))
    ]}
    return submit


def text_only(tools):
    return [{key: value for key, value in item.items() if key != "_meta"} for item in tools
            if item["_meta"]["ui"].get("visibility") != ["app"]]


def supports_ui(capabilities):
    extensions = capabilities.get("extensions") if isinstance(capabilities, dict) else None
    ui = extensions.get(UI_EXTENSION) if isinstance(extensions, dict) else None
    mime_types = ui.get("mimeTypes") if isinstance(ui, dict) else None
    return isinstance(mime_types, list) and APP_MIME in mime_types


def record_client(params, ui):
    client = params.get("clientInfo") if isinstance(params.get("clientInfo"), dict) else {}
    entry = dict(time=datetime.now().isoformat(timespec="seconds"), ui=ui,
                 protocolVersion=params.get("protocolVersion"),
                 client={key: client[key] for key in ("name", "title", "version") if isinstance(client.get(key), str)})
    try:
        write_json(data_root() / "ui-client.json", entry, data_root())
    except (OSError, ValueError):
        pass


# The saved HTML page carries the whole review and QA round; Markdown is the fallback before it exists.
def report_files(view):
    page = view.path("report.html")
    return (page,) if page.is_file() else (view.path("report.md"),)


def encoded(path, limit):
    with path.open("rb") as source:
        data = source.read(limit + 1)
    if 0 < len(data) <= limit:
        return base64.b64encode(data).decode("ascii")


def embedded_media(view, current, remaining, file_limit, mime_prefixes, text_excerpt=False):
    assets = {}
    cases = sorted(current["data"]["scenarios"], key=lambda case: case.get("status") != "FAIL")
    for case in cases:
        for asset in case.get("artifacts", []):
            name = asset["path"]
            if name in assets:
                continue
            try:
                path = view.artifact_path(name)
                mime = ASSET_TYPES[path.suffix.lower()]
                if not mime.startswith(mime_prefixes):
                    continue
                if mime == "text/plain" and text_excerpt:
                    with path.open("rb") as source:
                        content = source.read(min(remaining, TEXT_PREVIEW_LIMIT) + 1)
                    limit = min(remaining, TEXT_PREVIEW_LIMIT)
                    truncated = len(content) > limit
                    blob = base64.b64encode(content[:limit]).decode("ascii") if content else None
                else:
                    blob = encoded(path, min(remaining, file_limit))
            except (OSError, ValueError):
                continue
            if blob:
                assets[name] = dict(mimeType=mime, blob=blob)
                if mime == "text/plain" and text_excerpt:
                    assets[name]["truncated"] = truncated
                remaining -= len(blob) * 3 // 4 - blob[-2:].count("=")
            if remaining <= 0:
                return assets
    return assets


class ReportServer:
    def __init__(self):
        self.sessions = {}
        self.ui = None
        self.client = None

    def widget_blocker(self, top):
        if self.ui is False:
            return "client"

        try:
            return "setting" if settings.load(top).get("widgets") == "off" else None
        except (OSError, ValueError):
            return None

    def widget_result(self, view, text, data, guidance, files=()):
        blocker = self.widget_blocker(view.root)
        delivery = self.file_delivery(files)
        if blocker:
            return result(f"{text}\n\n{NO_WIDGET.format(reason=NO_WIDGET_REASONS[blocker])}{delivery}",
                          dict(data, widget=False))
        return result(f"{text}\n\n{SHOWN_WIDGET}\n\n{guidance}{delivery}", data)

    def file_delivery(self, files):
        files = [path for path in files if path.is_file()]
        if self.client != "claude-code" or not files:
            return ""
        return "\n\n" + SEND_FILES.format(files=", ".join(f"`{path}`" for path in files))

    def session(self, view, current):
        handle = secrets.token_urlsafe(24)
        if len(self.sessions) >= 8:
            old = self.sessions.pop(next(iter(self.sessions)))
            if old.get("close") and old["expires"] > monotonic():
                old["close"]()
        session = dict(view=view, revision=current["revision"], expires=monotonic() + TTL)
        self.sessions[handle] = session
        return handle, session

    def show(self, args):
        view = View(args["project"], args["task"], "qa-results")
        current = view.current(require_current_round=True)
        handle, session = self.session(view, current)
        labels = qa_labels(current["data"])
        outcomes = f"{labels['qaResults']} · {labels['round']} {current['data']['round']}"
        report_path = quote(view.path("report.md").as_posix(), safe="/:")
        decision = view.decision(current)
        decision = decision if decision and decision.get("action") == "triage" else None
        guidance = SHOWN_COMMENTS if current["data"].get("mode") == "comments-only" else SHOWN_QA
        response = self.widget_result(view, f"{outcomes}\n\n[report.md]({report_path})",
                                      dict(current, handle=handle, decision=decision, project=args["project"]), guidance,
                                      report_files(view))
        if os.environ.get("SSH_CONNECTION") or os.environ.get("SSH_CLIENT"):
            response["structuredContent"]["embeddedMedia"] = embedded_media(
                view, current, SSH_MEDIA_LIMIT, SSH_MEDIA_LIMIT, ("image/", "video/"))
            previews = embedded_media(view, current, PREVIEW_LIMIT, PREVIEW_FILE_LIMIT, ("text/",), True)
            if previews:
                response["_meta"] = {"previews": previews}
            return response
        try:
            response["structuredContent"]["url"] = self.report_url(session)
        except OSError:
            pass
        previews = embedded_media(view, current, PREVIEW_LIMIT, PREVIEW_FILE_LIMIT, ("image/", "video/", "text/"), True)
        if previews:
            response["_meta"] = {"previews": previews}
        return response

    def show_review(self, args):
        view = View(args["project"], args["task"], "review")
        current = view.current()
        decision = view.decision(current)
        handle, _ = self.session(view, current)
        report = quote(view.path("report.md").as_posix(), safe="/:")
        mode = current["data"].get("mode")
        title = markdown_text(current["data"].get("title") or ("Text review" if mode == "text-review" else "Code review"))
        guidance = SHOWN_RESULTS if current["data"].get("results") else SHOWN_COMMENTS if mode == "comments-only" else SHOWN_REVIEW
        return self.widget_result(view, f"{title}\n\n[report.md]({report})",
                                  dict(current, handle=handle, decision=decision), guidance, report_files(view))

    def submit_review(self, args):
        session = self.sessions.get(args["handle"])
        if not session or session["view"].kind != "review" or session["expires"] <= monotonic():
            return result("Continue with the review decisions in the chat.", dict(status="CHAT_REQUIRED"))
        decision = session["view"].submit(dict(action="triage", revision=session["revision"], rows=args["rows"]))
        return result("Review decisions saved.", decision)

    def submit_qa(self, args):
        session = self.sessions.get(args["handle"])
        if not session or session["view"].kind != "qa-results" or session["expires"] <= monotonic():
            return result("Continue with the QA decisions in the chat.", dict(status="CHAT_REQUIRED"))
        decision = session["view"].submit(dict(action="triage", revision=session["revision"], rows=args["rows"]))
        return result("QA decisions saved.", decision)

    def show_plan(self, args):
        view = View(args["project"], args["task"], "qa-plan")
        current = view.current(require_current_round=True)
        data = current["data"]
        filename = f"qa-plan-round-{data['round']}-rev-{data['qa_plan_revision']}.md"
        plan = view.path(filename)
        if not plan.is_file() or not plan.stat().st_size:
            raise ValueError("Save the current Markdown QA plan before opening it.")
        handle, _ = self.session(view, current)
        title = markdown_text(data.get("title") or "QA plan")
        path = quote(plan.as_posix(), safe="/:")
        return self.widget_result(view, f"{title}\n\n[{filename}]({path})",
                                  dict(current, handle=handle, decision=view.decision(current)), SHOWN_PLAN, (plan,))

    def submit_plan(self, args):
        session = self.sessions.get(args["handle"])
        if not session or session["view"].kind != "qa-plan" or session["expires"] <= monotonic():
            return result("Continue with the QA plan decision in the chat.", dict(status="CHAT_REQUIRED"))
        request = args["decision"]
        if not isinstance(request, dict) or request.get("action") not in {"approve", "revise"}:
            raise ValueError("Choose a supported QA plan action")
        if request["action"] == "approve" and "declined_recordings" not in request:
            raise ValueError("Choose whether to record every selected scenario that proposes video")
        decision = session["view"].submit(dict(request, revision=session["revision"]))
        return result("QA plan decision saved.", decision)

    def show_requirements(self, args):
        view = View(args["project"], args["task"], "requirements")
        current = view.current(require_current_round=True)
        handle, _ = self.session(view, current)
        report = quote(view.path("report.md").as_posix(), safe="/:")
        return self.widget_result(view, f"Requirements\n\n[report.md]({report})",
                                  dict(current, handle=handle, decision=view.decision(current)), SHOWN_REQUIREMENTS,
                                  (view.path("report.md"),))

    def submit_requirements(self, args):
        session = self.sessions.get(args["handle"])
        if not session or session["view"].kind != "requirements" or session["expires"] <= monotonic():
            return result("Continue with the requirements decision in the chat.", dict(status="CHAT_REQUIRED"))
        decision = session["view"].submit(dict(args["decision"], revision=session["revision"]))
        return result("Requirements decision saved.", decision)

    def show_reflect(self, args):
        from reflect_collect import snapshot_path

        view = View(args["project"], None, "reflect", locale=args["locale"], snapshot=args["snapshot"])
        current = view.current()
        title = markdown_text(current["data"].get("title") or "Ready Check overview")
        directory = snapshot_path(view.root, args["snapshot"]).parent
        pages = sorted(directory.glob(f"overview-*-{args['snapshot']}.html"))
        links = "".join(f"\n\n[{page.name}]({quote(page.as_posix(), safe='/:')})" for page in pages)
        return self.widget_result(view, f"{title}{links}", current, SHOWN_REFLECT, pages)

    def show_proposals(self, args):
        view = View(args["project"], None, "reflect-proposals", snapshot=args["snapshot"])
        current = view.current()
        handle, _ = self.session(view, current)
        title = markdown_text(current["data"].get("title") or "Improvement proposals")
        return self.widget_result(view, title, dict(current, handle=handle, decision=view.decision(current)),
                                  SHOWN_PROPOSALS)

    def submit_proposals(self, args):
        session = self.sessions.get(args["handle"])
        if not session or session["view"].kind != "reflect-proposals" or session["expires"] <= monotonic():
            return result("Continue with the proposal decisions in the chat.", dict(status="CHAT_REQUIRED"))
        decision = session["view"].submit(dict(action="decide", revision=session["revision"], rows=args["rows"]))
        return result("Proposal decisions saved.", decision)

    def show_settings(self, args):
        view = View(args["project"], None, "settings", locale=args["locale"])
        current = view.current()
        handle, _ = self.session(view, current)
        return self.widget_result(view, "Ready Check settings", dict(current, handle=handle, decision=None),
                                  SHOWN_SETTINGS)

    def submit_settings(self, args):
        session = self.sessions.get(args["handle"])
        if not session or session["view"].kind != "settings" or session["expires"] <= monotonic():
            return result("Open the settings again to change them.", dict(status="CHAT_REQUIRED"))
        current = session["view"].submit(dict(args["request"], action="apply", revision=session["revision"]))
        session["revision"] = current["revision"]
        return result("Settings saved.", dict(current, handle=args["handle"], decision=None))

    def report_url(self, session):
        if not session.get("url") or session["expires"] <= monotonic():
            url, _, close = start(session["view"], revision=session["revision"])
            session.update(url=url, close=close, expires=monotonic() + TTL)
        return session["url"]

    def report_link(self, handle, artifact):
        session = self.sessions.get(handle)
        if not session:
            raise ValueError("Open the current QA report again to get its local link.")
        current = session["view"].current(session["revision"], require_current_round=True)
        session["view"].artifact(artifact, session["revision"])
        report = urlsplit(self.report_url(session))
        query = urlencode(dict(name=artifact, access=report.fragment, revision=session["revision"], download=1))
        url = report._replace(path="/asset", query=query, fragment="").geturl()
        return result(qa_labels(current["data"])["downloads"]["label"], dict(url=url))

    def media(self, handle, name, report=None):
        session = self.sessions.get(handle)
        if session and session["expires"] > monotonic():
            path, mime = session["view"].artifact(name, session["revision"])
        elif report and all(isinstance(report.get(key), str) for key in ("project", "task", "revision")):
            path, mime = View(report["project"], report["task"], "qa-results").artifact(name, report["revision"])
        else:
            raise ValueError("Open the current QA report again to view its evidence.")
        if mime == "text/plain":
            with path.open("rb") as source:
                data = source.read(TEXT_PREVIEW_LIMIT + 1)
            return dict(mimeType=mime, blob=base64.b64encode(data[:TEXT_PREVIEW_LIMIT]).decode("ascii"),
                        truncated=len(data) > TEXT_PREVIEW_LIMIT)
        if not mime.startswith(("image/", "video/")):
            raise ValueError("Open the local report to view this evidence.")
        blob = encoded(path, MEDIA_LIMIT)
        if not blob:
            raise ValueError("This evidence is too large for the widget. Open the local report.")
        return dict(mimeType=mime, blob=blob)

    def resource(self, uri):
        if uri in (APP_URI, REVIEW_URI, PLAN_URI, REQUIREMENTS_URI, REFLECT_URI, PROPOSALS_URI, SETTINGS_URI):
            return dict(contents=[dict(uri=uri, mimeType=APP_MIME, text=html(), _meta={"ui": {"prefersBorder": False}})])
        if not isinstance(uri, str) or not uri.startswith(MEDIA_URI):
            raise ValueError("Unknown Ready Check resource.")
        handle, separator, path = uri[len(MEDIA_URI):].partition("/")
        if not separator or not path:
            raise ValueError("A QA evidence URI requires a report handle and path.")
        return dict(contents=[dict(uri=uri, **self.media(handle, unquote(path, errors="strict")))])

    def dispatch(self, method, params):
        if method == "initialize":
            versions = {"2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25", "2026-07-28"}
            version = params["protocolVersion"]
            self.ui = supports_ui(params.get("capabilities"))
            client = params.get("clientInfo")
            self.client = client.get("name") if isinstance(client, dict) else None
            record_client(params, self.ui)
            return dict(protocolVersion=version if version in versions else "2025-11-25",
                        serverInfo=dict(name="ready-ui", version="1.0.0"), capabilities=dict(tools={}, resources={}))
        if method == "ping":
            return {}
        if method == "tools/list":
            ui = {"resourceUri": APP_URI}
            private = {"resourceUri": APP_URI, "visibility": ["app"]}
            review = {"resourceUri": REVIEW_URI}
            plan = {"resourceUri": PLAN_URI}
            requirements = {"resourceUri": REQUIREMENTS_URI}
            requirements_save = tool(SUBMIT_REQUIREMENTS_TOOL, "Save decisions on the current requirements.",
                                     ["handle", "decision"], {"resourceUri": REQUIREMENTS_URI, "visibility": ["app"]})
            requirements_save["annotations"]["readOnlyHint"] = False
            requirements_save["inputSchema"]["properties"]["decision"] = dict(type="object", additionalProperties=False,
                required=["action", "rows", "additions"], properties=dict(
                    action={"const": "decide"}, additions={"type": "array", "items": {"type": "string", "maxLength": 4000}},
                    rows={"type": "array", "items": dict(type="object", additionalProperties=False,
                        required=["id", "action"], properties=dict(id={"type": "string"}, action={"enum": ["accept", "reject", "edit"]},
                                                                  reason={"type": "string", "maxLength": 4000},
                                                                  title={"type": "string", "maxLength": 4000},
                                                                  expected={"type": "string", "maxLength": 4000}))}))
            reflect = {"resourceUri": REFLECT_URI}
            preferences = {"resourceUri": SETTINGS_URI}
            proposals = {"resourceUri": PROPOSALS_URI}
            save = tool(SUBMIT_PROPOSALS_TOOL, "Save the user's decisions for the current improvement proposals.",
                        ["handle", "rows"], {"resourceUri": PROPOSALS_URI, "visibility": ["app"]})
            save["annotations"]["readOnlyHint"] = False
            save["inputSchema"]["properties"]["rows"] = dict(type="array", items=dict(
                type="object", required=["id", "local", "pr"], additionalProperties=False, properties=dict(
                    id={"type": "string"}, local={"enum": ["project", "global", None]}, pr={"type": "boolean"})))
            submit = tool(SUBMIT_REVIEW_TOOL, "Save the user's decisions for the current review.",
                          ["handle", "rows"], {"resourceUri": REVIEW_URI, "visibility": ["app"]})
            submit["annotations"]["readOnlyHint"] = False
            submit["inputSchema"]["properties"]["rows"] = dict(type="array", minItems=1, items=dict(
                type="object", required=["id", "action"], additionalProperties=False, properties=dict(
                    id={"type": "string"}, action={"type": "string", "enum": list(TRIAGE + TEXT_REVIEW_ACTIONS)},
                    reason={"type": "string", "maxLength": 4000})))
            submit_qa = tool(SUBMIT_QA_TOOL, "Save the user's decisions for the failed scenarios of the current QA round.",
                             ["handle", "rows"], private)
            submit_qa["annotations"]["readOnlyHint"] = False
            submit_qa["inputSchema"]["properties"]["rows"] = dict(type="array", minItems=1, items=dict(
                type="object", required=["id", "action"], additionalProperties=False, properties=dict(
                    id={"type": "string"}, action={"type": "string", "enum": list(QA_TRIAGE)},
                    reason={"type": "string", "maxLength": 4000})))
            tools = [tool(SHOW_TOOL, "Show the prepared Ready Check QA round and provide the report links for the final chat reply.",
                          ["project", "task"], ui),
                     media_tool(private),
                     tool(REPORT_LINK_TOOL, "Get a download link for a listed QA attachment.",
                          ["handle", "path"], private), submit_qa,
                     tool(SHOW_REVIEW_TOOL, "Show the prepared review and report link. Wait for the user's decisions.",
                          ["project", "task"], review), submit,
                     tool(SHOW_PLAN_TOOL, "Show the current QA plan for approval in the widget. Link its Markdown file in a one-line final reply.",
                          ["project", "task"], plan), plan_tool(),
                     tool(SHOW_REQUIREMENTS_TOOL, "Show the current requirements and collect the user's decisions.",
                          ["project", "task"], requirements), requirements_save,
                     tool(SHOW_REFLECT_TOOL, "Show the saved Ready Check task overview. Reply in one line with the task count and period.",
                          ["project", "snapshot", "locale"], reflect),
                     tool(SHOW_PROPOSALS_TOOL, "Show the saved improvement proposals and collect the user's decisions. Reply in one line, then end the turn.",
                          ["project", "snapshot"], proposals), save,
                     tool(SHOW_SETTINGS_TOOL, "Open the editor for this repository's Ready Check settings. Use the client's native settings for personal defaults.",
                          ["project", "locale"], preferences), settings_tool()]
            return dict(tools=text_only(tools) if self.widget_blocker(toplevel(os.getcwd())) else tools)
        if method == "tools/call":
            try:
                args = params.get("arguments", {})
                if params["name"] == SHOW_TOOL:
                    return self.show(args)
                if params["name"] == MEDIA_TOOL:
                    return result("QA evidence loaded.", self.media(args["handle"], args["path"], args))
                if params["name"] == REPORT_LINK_TOOL:
                    return self.report_link(args["handle"], args["path"])
                if params["name"] == SUBMIT_QA_TOOL:
                    return self.submit_qa(args)
                if params["name"] == SHOW_REVIEW_TOOL:
                    return self.show_review(args)
                if params["name"] == SUBMIT_REVIEW_TOOL:
                    return self.submit_review(args)
                if params["name"] == SHOW_PLAN_TOOL:
                    return self.show_plan(args)
                if params["name"] == SUBMIT_PLAN_TOOL:
                    return self.submit_plan(args)
                if params["name"] == SHOW_REQUIREMENTS_TOOL:
                    return self.show_requirements(args)
                if params["name"] == SUBMIT_REQUIREMENTS_TOOL:
                    return self.submit_requirements(args)
                if params["name"] == SHOW_REFLECT_TOOL:
                    return self.show_reflect(args)
                if params["name"] == SHOW_PROPOSALS_TOOL:
                    return self.show_proposals(args)
                if params["name"] == SUBMIT_PROPOSALS_TOOL:
                    return self.submit_proposals(args)
                if params["name"] == SHOW_SETTINGS_TOOL:
                    return self.show_settings(args)
                if params["name"] == SUBMIT_SETTINGS_TOOL:
                    return self.submit_settings(args)
                raise ValueError("Unknown Ready Check tool.")
            except (OSError, ValueError, TypeError, KeyError) as error:
                return dict(content=[dict(type="text", text=str(error))], isError=True)
        if method == "resources/list":
            return dict(resources=[dict(uri=APP_URI, name="Ready Check QA results", mimeType=APP_MIME),
                                   dict(uri=REVIEW_URI, name="Ready Check code review", mimeType=APP_MIME),
                                   dict(uri=PLAN_URI, name="Ready Check QA plan", mimeType=APP_MIME),
                                   dict(uri=REQUIREMENTS_URI, name="Ready Check requirements", mimeType=APP_MIME),
                                   dict(uri=REFLECT_URI, name="Ready Check overview", mimeType=APP_MIME),
                                   dict(uri=PROPOSALS_URI, name="Ready Check proposals", mimeType=APP_MIME),
                                   dict(uri=SETTINGS_URI, name="Ready Check settings", mimeType=APP_MIME)])
        if method == "resources/templates/list":
            return dict(resourceTemplates=[dict(uriTemplate=MEDIA_URI + "{handle}/{path}", name="QA evidence")])
        if method == "resources/read":
            return self.resource(params["uri"])
        raise LookupError("Unknown MCP method.")


def main():
    server = ReportServer()
    for line in sys.stdin.buffer:
        request = {}
        error = None
        try:
            request = json.loads(line)
            if not isinstance(request, dict) or request.get("jsonrpc") != "2.0":
                raise ValueError("Expected a JSON-RPC request.")
            if "id" not in request:
                continue
            data = server.dispatch(request["method"], request.get("params", {}))
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as problem:
            error = dict(code=-32602, message=str(problem))
        except LookupError as problem:
            error = dict(code=-32601, message=str(problem))
        request_id = request.get("id") if isinstance(request, dict) else None
        emit(dict(jsonrpc="2.0", id=request_id, **({"error": error} if error else {"result": data})))
    return 0
