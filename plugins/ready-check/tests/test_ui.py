import base64
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit


PLUGIN = Path(__file__).resolve().parent.parent
ENTRY = PLUGIN / "scripts/ready-check.py"
sys.path.insert(0, str(PLUGIN / "scripts"))
import git_exclude
from reports import prepare
from reflect_collect import collect, snapshot_data, snapshot_path, view_feedback
from setup import enable_phpstorm
from ui import LocalView, html, qa_markdown
from ui_state import View, reviewed_source


class InteractiveViewTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="ready-check-ui-test.")
        self.addCleanup(temporary.cleanup)
        self.project = Path(temporary.name).resolve()
        subprocess.run(["git", "init", "-b", "main"], cwd=self.project, capture_output=True, check=True)
        self.report = prepare(self.project, "interactive views")
        self.directory = Path(self.report["directory"])
        self.task = self.report["task_id"]
        self.report_file = self.directory / "report.md"
        self.report_revisions()

    def report_revisions(self, requirements=1, plan=1, round_number=1):
        self.report_file.write_text(f"# Ready Check\n\nRound: {round_number}\nRequirements revision: {requirements}\nQA plan revision: {plan}\n",
                                    encoding="utf-8")

    def prepare(self, kind, data):
        input_path = self.directory / "input.json"
        input_path.write_text(json.dumps(data), encoding="utf-8")
        view = View(self.project, self.task, kind)
        return view, view.prepare(input_path.name)

    def plan(self, revision=1):
        return dict(round=1, qa_plan_revision=revision, requirements_revision=1,
                    scenarios=[dict(id="QA-001", kind="browser", category="user-flow", required=True,
                                    recording="Retain the clip", recording_required=True,
                                    environment="Local test tenant", preconditions=["Load a disposable fixture"],
                                    execution="Background Chromium", test_data=["Create a record"],
                                    cleanup="Remove the fixture", recording_scope="Keep only the changed interaction"),
                               dict(id="QA-002", required=False)])

    @patch.dict("os.environ", {"SSH_CONNECTION": "fixture"})
    def test_widget_show_tools_leave_the_composer_available(self):
        spec = importlib.util.spec_from_file_location("ready_check_ui_mcp", PLUGIN / "scripts/ui-mcp.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        server = module.ReportServer()
        criterion = dict(id="RC-001", title="Save a record", clarity="DEFINED", expected="The record is visible.")
        self.prepare("requirements", dict(round=1, requirements_revision=1, criteria=[criterion]))
        self.prepare("qa-plan", self.plan())
        plan_file = self.directory / "qa-plan-round-1-rev-1.md"
        plan_file.write_text("# QA plan\n", encoding="utf-8")
        self.prepare("qa-results", dict(round=1, scenarios=[dict(id="QA-001", status="FAIL")]))
        self.prepare("review", dict(round=1, requirements_revision=1, reviewed_source=reviewed_source(self.project),
                                    findings=[dict(id="F-001", title="A finding")]))
        snapshot = "0" * 32
        history = snapshot_path(self.project, snapshot)
        history.parent.mkdir(parents=True, exist_ok=True)
        history.write_text(json.dumps(snapshot_data(collect(self.project, 10), None, "en")), encoding="utf-8")
        proposals = history.with_name("proposals.json")
        proposal = dict(id="P-001", type="rule", title="Add a rule", case="A finding")
        proposals.write_text(json.dumps(dict(snapshot=snapshot, proposals=[proposal])), encoding="utf-8")
        View(self.project, None, "reflect-proposals", snapshot=snapshot).prepare(proposals.name)
        cases = {
            "show_requirements": ("requirements", dict(task=self.task)),
            "show_qa_plan": ("qa-plan", dict(task=self.task)),
            "show_qa_report": ("qa-results", dict(task=self.task)),
            "show_review_report": ("review", dict(task=self.task)),
            "show_reflect_report": ("reflect", dict(snapshot=snapshot, locale="en")),
            "show_reflect_proposals": ("reflect-proposals", dict(snapshot=snapshot)),
            "show_settings": ("settings", dict(locale="en")),
        }
        tools = server.dispatch("tools/list", {})["tools"]
        self.assertEqual({tool["name"] for tool in tools if tool["name"].startswith("show_")}, cases.keys())
        for name, (view, arguments) in cases.items():
            with self.subTest(tool=name):
                response = server.dispatch("tools/call", dict(name=name, arguments=dict(project=str(self.project), **arguments)))
                guidance = response["content"][0]["text"]
                self.assertFalse(response.get("isError"), guidance)
                self.assertEqual(response["structuredContent"]["view"], view)
                self.assertIn("without a follow-up question in chat or a native question tool", guidance)
                self.assertIn("the user reports that the widget did not appear", guidance)

    def test_requirements_decisions_validate_and_detect_stale_views(self):
        data = dict(round=1, requirements_revision=1, criteria=[
            dict(id="RC-001", title="Save a record", clarity="DEFINED", expected="The record is visible."),
            dict(id="RC-002", title="Handle missing data", clarity="DRAFT", expected="Which message should appear?"),
        ])
        view, snapshot = self.prepare("requirements", data)
        revision = snapshot["revision"]
        accept = dict(action="decide", rows=[dict(id="RC-001", action="accept")], additions=[], revision=revision)
        with self.assertRaisesRegex(ValueError, "Approve every"):
            view.submit(accept)
        for changes in (dict(rows=[], additions=[]), dict(rows=[dict(id="RC-999", action="accept")]),
                        dict(rows=[dict(id="RC-001", action="accept"), dict(id="RC-001", action="reject")]),
                        dict(rows=[], additions=["  "])):
            with self.assertRaises(ValueError):
                view.submit(dict(accept, **changes))
        with self.assertRaisesRegex(ValueError, "Change the requirement text"):
            view.submit(dict(accept, rows=[dict(id="RC-001", action="edit", title="Save a record",
                                                expected="The record is visible.")]))
        with self.assertRaises(ValueError):
            view.submit(dict(accept, rows=[dict(id="RC-001", action="edit", title=" ")]))
        partial = dict(accept, rows=[dict(id="RC-002", action="reject", reason="Please clarify")])
        saved = view.submit(partial)
        self.assertEqual(saved, view.submit(partial))
        with self.assertRaisesRegex(ValueError, "already exists"):
            view.submit(dict(accept, additions=["Include export"]))
        self.report_revisions(requirements=2)
        with self.assertRaisesRegex(ValueError, "Requirements revision changed"):
            view.submit(partial)
        self.report_revisions()
        self.prepare("requirements", dict(data, criteria=[dict(data["criteria"][0], title="Save a draft")]))
        with self.assertRaisesRegex(ValueError, "out of date"):
            view.submit(partial)
        _, refreshed = self.prepare("requirements", dict(data, criteria=[dict(data["criteria"][0], title="Save a draft")]))
        complete = dict(action="decide", rows=[dict(id="RC-001", action="accept")], additions=[],
                        revision=refreshed["revision"])
        self.assertEqual(view.submit(complete)["rows"][0]["action"], "accept")
        with self.assertRaisesRegex(ValueError, "acceptance outcome"):
            self.prepare("requirements", dict(data, criteria=[dict(id="RC-001", title="Save", clarity="DEFINED")]))

    def test_requirements_mcp_and_chat_submissions(self):
        data = dict(round=1, requirements_revision=1, criteria=[
            dict(id="RC-001", title="Save a record", clarity="DEFINED", expected="The record is visible.")])
        view, snapshot = self.prepare("requirements", data)
        spec = importlib.util.spec_from_file_location("requirements_ui_mcp", PLUGIN / "scripts/ui-mcp.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        server = module.ReportServer()
        shown = server.dispatch("tools/call", dict(name="show_requirements", arguments=dict(project=str(self.project), task=self.task)))
        handle = shown["structuredContent"]["handle"]
        request = dict(action="decide", rows=[], additions=["Allow export"])
        args = dict(name="submit_requirements_decision", arguments=dict(handle=handle, decision=request))
        self.assertEqual(module.ReportServer().dispatch("tools/call", args)["structuredContent"]["status"], "CHAT_REQUIRED")
        command = [sys.executable, str(ENTRY), "ui", "submit", "--project", str(self.project), "--task", self.task,
                   "--view", "requirements", "--revision", snapshot["revision"], "--decision", json.dumps(request)]
        self.assertEqual(json.loads(subprocess.check_output(command))["decision"]["additions"], ["Allow export"])
        self.assertEqual(server.dispatch("tools/call", args)["structuredContent"], view.decision())
        self.report_revisions(requirements=2)
        self.assertTrue(server.dispatch("tools/call", args)["isError"])
        self.assertEqual(subprocess.run(command, capture_output=True).returncode, 2)

    def test_comments_only_reports_reject_triage(self):
        review = dict(round=1, requirements_revision=1, reviewed_source=reviewed_source(self.project),
                      mode="comments-only", findings=[dict(id="F-001", title="A finding")])
        view, snapshot = self.prepare("review", review)
        with self.assertRaisesRegex(ValueError, "Comments-only"):
            view.submit(dict(action="triage", revision=snapshot["revision"], rows=[dict(id="F-001", action="fix")]))
        _, final = self.prepare("review", dict(review, verdict="Returning for changes", results="**To fix**\n1. Item"))
        self.assertEqual(final["data"]["results"], "**To fix**\n1. Item")
        with self.assertRaisesRegex(ValueError, "Review only mode"):
            self.prepare("review", dict(review, mode="standard", results="Text"))
        with self.assertRaisesRegex(ValueError, "non-empty text"):
            self.prepare("review", dict(review, results=" "))
        qa, state = self.prepare("qa-results", dict(round=1, mode="comments-only",
                                     scenarios=[dict(id="QA-001", status="FAIL")]))
        with self.assertRaisesRegex(ValueError, "Comments-only"):
            qa.submit(dict(action="triage", revision=state["revision"], rows=[dict(id="QA-001", action="fix")]))

    def test_normal_host_receives_bounded_listed_evidence_previews(self):
        spec = importlib.util.spec_from_file_location("evidence_ui_mcp", PLUGIN / "scripts/ui-mcp.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        evidence = self.directory / "evidence"
        evidence.mkdir()
        (evidence / "clip.webm").write_bytes(b"video-data")
        (evidence / "trace.log").write_bytes(b"safe log\n" + b"x" * module.TEXT_PREVIEW_LIMIT)
        (evidence / "hidden.log").write_text("not listed")
        self.prepare("qa-results", dict(round=1, scenarios=[dict(id="QA-001", artifacts=[
            dict(path="evidence/clip.webm"), dict(path="evidence/trace.log")])]))
        server = module.ReportServer()
        local = {key: value for key, value in module.os.environ.items() if key not in ("SSH_CONNECTION", "SSH_CLIENT")}
        with patch.dict(module.os.environ, local, clear=True), patch.object(server, "report_url", side_effect=OSError):
            result = server.show(dict(project=str(self.project), task=self.task))
        previews = result["_meta"]["previews"]
        self.assertEqual(set(previews), {"evidence/clip.webm", "evidence/trace.log"})
        self.assertEqual(base64.b64decode(previews["evidence/clip.webm"]["blob"]), b"video-data")
        self.assertTrue(previews["evidence/trace.log"]["truncated"])
        self.assertEqual(len(base64.b64decode(previews["evidence/trace.log"]["blob"])), module.TEXT_PREVIEW_LIMIT)

    def test_widget_loads_text_evidence_without_a_live_session(self):
        spec = importlib.util.spec_from_file_location("text_ui_mcp", PLUGIN / "scripts/ui-mcp.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        evidence = self.directory / "evidence"
        evidence.mkdir()
        (evidence / "run.log").write_bytes(b"$ cli --help\n" + b"x" * module.TEXT_PREVIEW_LIMIT)
        _, state = self.prepare("qa-results", dict(round=1, scenarios=[dict(id="QA-001", artifacts=[
            dict(path="evidence/run.log")])]))
        report = dict(project=str(self.project), task=self.task, revision=state["revision"])
        media = module.ReportServer().media("gone", "evidence/run.log", report)
        self.assertEqual(media["mimeType"], "text/plain")
        self.assertTrue(media["truncated"])
        self.assertTrue(base64.b64decode(media["blob"]).startswith(b"$ cli --help"))

    def test_requirement_edit_and_plan_scenario_edits_are_saved(self):
        data = dict(round=1, requirements_revision=1, criteria=[
            dict(id="RC-001", title="Save a record", clarity="DEFINED", expected="The record is visible.")])
        view, snapshot = self.prepare("requirements", data)
        saved = view.submit(dict(action="decide", revision=snapshot["revision"], additions=[], rows=[
            dict(id="RC-001", action="edit", title="Save a draft record", expected="The draft is listed.")]))
        self.assertEqual(saved["rows"], [dict(id="RC-001", action="edit", reason="", title="Save a draft record",
                                              expected="The draft is listed.")])
        plan, state = self.prepare("qa-plan", self.plan())
        revised = plan.submit(dict(action="revise", revision=state["revision"], edits={"QA-001": "Check as an editor"}))
        self.assertEqual(revised["edits"], {"QA-001": "Check as an editor"})

    def test_plan_requires_current_revision_required_cases_and_explicit_recording(self):
        view, snapshot = self.prepare("qa-plan", self.plan())
        revision = snapshot["revision"]
        self.assertEqual(snapshot["data"]["scenarios"][0], self.plan()["scenarios"][0])
        self.assertIsNone(view.decision())
        with self.assertRaisesRegex(ValueError, "required scenario"):
            view.submit(dict(action="approve", revision=revision, selected=["QA-002"], recordings=[]))
        with self.assertRaisesRegex(ValueError, "mandatory recording"):
            view.submit(dict(action="approve", revision=revision, selected=["QA-001"], recordings=[]))
        approval = dict(action="approve", revision=revision, selected=["QA-001"], recordings=["QA-001"])
        self.assertEqual(view.submit(approval), view.submit(approval))
        self.assertEqual(view.decision()["qa_plan_revision"], 1)
        with self.assertRaisesRegex(ValueError, "already exists"):
            view.submit(dict(action="cancel", revision=revision))
        self.report_revisions(plan=2)
        self.prepare("qa-plan", self.plan(2))
        self.assertIsNone(view.decision())
        with self.assertRaisesRegex(ValueError, "out of date"):
            view.submit(approval)

    def test_plan_checks_report_revisions_before_preparing_submitting_and_reading(self):
        view, snapshot = self.prepare("qa-plan", self.plan())
        approval = dict(action="approve", revision=snapshot["revision"], selected=["QA-001"], recordings=["QA-001"])
        view.submit(approval)
        for requirements, plan, round_number, label in (
            (2, 1, 1, "Requirements revision"), (1, 2, 1, "QA plan revision"), (1, 1, 2, "Round"),
        ):
            with self.subTest(label=label):
                self.report_revisions(requirements, plan, round_number)
                with self.assertRaisesRegex(ValueError, label + " changed"):
                    view.submit(approval)
                with self.assertRaisesRegex(ValueError, label + " changed"):
                    view.decision()
                with self.assertRaisesRegex(ValueError, label + " changed"):
                    self.prepare("qa-plan", self.plan())

    def test_plan_mcp_saves_optional_skips_and_explicit_video_choices(self):
        spec = importlib.util.spec_from_file_location("ready_check_ui_mcp", PLUGIN / "scripts/ui-mcp.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        server = module.ReportServer()
        args = dict(project=str(self.project), task=self.task)
        data = self.plan()
        data["scenarios"].append(dict(id="QA-003", required=False, recording="Record the draft preview"))
        view, snapshot = self.prepare("qa-plan", data)
        with self.assertRaisesRegex(ValueError, "Markdown QA plan"):
            server.show_plan(args)
        (self.directory / "qa-plan-round-1-rev-1.md").write_text("# QA plan\n", encoding="utf-8")
        shown = server.show_plan(args)
        guidance = shown["content"][0]["text"]
        self.assertIn("[qa-plan-round-1-rev-1.md]", guidance)
        self.assertIn("one short sentence", guidance)
        self.assertNotIn("Record the draft preview", guidance)
        self.assertEqual(shown["structuredContent"]["data"]["scenarios"], snapshot["data"]["scenarios"])
        tool = next(tool for tool in server.dispatch("tools/list", {})["tools"] if tool["name"] == "submit_qa_plan_decision")
        self.assertEqual(tool["_meta"]["ui"]["visibility"], ["app"])
        self.assertFalse(tool["annotations"]["readOnlyHint"])
        handle = shown["structuredContent"]["handle"]

        def submit(decision, view_handle=handle, receiver=server):
            return receiver.dispatch("tools/call", dict(name="submit_qa_plan_decision",
                                   arguments=dict(handle=view_handle, decision=decision)))

        approval = dict(action="approve", selected=["QA-001", "QA-003"], recordings=["QA-001"],
                        declined_recordings=["QA-003"], skip_reasons={"QA-002": "Run in the next round"})
        for request in (approval, dict(action="revise", feedback="Change the scope")):
            response = submit(request, receiver=module.ReportServer())
            self.assertEqual(response["structuredContent"], {"status": "CHAT_REQUIRED"})
        self.assertTrue(submit(dict(approval, selected=["QA-003"], recordings=[]))["isError"])
        self.assertTrue(submit(dict(approval, recordings=[]))["isError"])
        self.assertTrue(submit(dict(approval, declined_recordings=[]))["isError"])
        self.assertTrue(submit(dict(approval, skip_reasons={"QA-003": "Selected"}))["isError"])
        self.assertIsNone(view.decision())
        saved = submit(approval)["structuredContent"]
        self.assertEqual(saved, dict(approval, view="qa-plan", task=self.task, revision=snapshot["revision"],
                                     round=1, qa_plan_revision=1, requirements_revision=1))
        self.assertEqual(view.decision(), saved)
        self.assertEqual(server.show_plan(args)["structuredContent"]["decision"], saved)
        self.report_revisions(plan=2)
        self.prepare("qa-plan", dict(data, qa_plan_revision=2))
        self.assertIn("out of date", submit(approval)["content"][0]["text"])
        (self.directory / "qa-plan-round-1-rev-2.md").write_text("# Revised QA plan\n", encoding="utf-8")
        current_handle = server.show_plan(args)["structuredContent"]["handle"]
        revised = submit(dict(action="revise", feedback="Use an isolated account"), current_handle)["structuredContent"]
        self.assertEqual((revised["action"], revised["feedback"], revised["qa_plan_revision"]),
                         ("revise", "Use an isolated account", 2))

    def test_chat_plan_approval_requires_explicit_recording_choices(self):
        data = self.plan()
        data["scenarios"].append(dict(id="QA-003", required=False, recording="Record the preview"))
        view, snapshot = self.prepare("qa-plan", data)
        approval = dict(action="approve", selected=["QA-001", "QA-003"], recordings=["QA-001"])
        command = [sys.executable, str(ENTRY), "ui", "submit", "--project", str(self.project),
                   "--task", self.task, "--view", "qa-plan", "--revision", snapshot["revision"], "--decision"]
        result = subprocess.run([*command, json.dumps(approval)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn("Choose whether to record", json.loads(result.stdout)["reason"])
        self.assertIsNone(view.decision())
        result = subprocess.run([*command, json.dumps(dict(approval, declined_recordings=["QA-003"]))],
                                capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(result.stdout)["decision"]["declined_recordings"], ["QA-003"])

    def test_qa_triage_rejects_an_old_round_before_new_results_are_prepared(self):
        view, snapshot = self.prepare("qa-results", dict(round=1, scenarios=[dict(id="QA-001", status="FAIL")]))
        self.report_revisions(round_number=2)
        with self.assertRaisesRegex(ValueError, "Round changed"):
            view.submit(dict(action="triage", revision=snapshot["revision"],
                             rows=[dict(id="QA-001", action="retest")]))

    def test_review_keeps_explicit_row_reasons(self):
        self.report_revisions(round_number=2)
        payload = dict(round=2, requirements_revision=1, findings=[dict(id="F-001")],
                       reviewed_source=reviewed_source(self.project))
        view, snapshot = self.prepare("review", payload)
        initial = dict(action="triage", revision=snapshot["revision"])
        with self.assertRaises(ValueError):
            view.submit(dict(initial, rows=[dict(id="F-001", action="accept-risk")]))
        result = view.submit(dict(initial, rows=[dict(id="F-001", action="accept-risk", reason="Accepted in scope")]))
        self.assertEqual(result["rows"], [dict(id="F-001", action="accept-risk", reason="Accepted in scope")])
        self.assertEqual(view.decision(), result)
        self.report_revisions(round_number=3)
        self.prepare("review", dict(payload, round=3))
        self.assertIsNone(view.decision())
        self.assertEqual(list(view_feedback(self.directory)), [dict(result["rows"][0], round=2)])

    def test_review_decision_requires_the_reviewed_source_at_submit_and_read(self):
        source = self.project / "demo.php"
        source.write_text("<?php echo 1;", encoding="utf-8")
        payload = dict(round=1, requirements_revision=1, findings=[dict(id="F-001", file="demo.php")],
                       reviewed_source=reviewed_source(self.project))
        view, snapshot = self.prepare("review", payload)
        request = dict(action="triage", revision=snapshot["revision"], rows=[dict(id="F-001", action="fix")])
        source.write_text("<?php echo 2;", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "review source snapshot is stale"):
            view.submit(request)
        source.write_text("<?php echo 1;", encoding="utf-8")
        self.assertEqual(view.submit(request)["reviewed_source"], snapshot["data"]["reviewed_source"])
        source.write_text("<?php echo 3;", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "review source snapshot is stale"):
            view.decision()
        _, refreshed = self.prepare("review", dict(payload, reviewed_source=reviewed_source(self.project)))
        self.assertNotEqual(refreshed["revision"], snapshot["revision"])
        self.assertIsNone(view.decision())

    def test_review_rejects_a_snapshot_that_changed_before_preparation(self):
        source = self.project / "demo.php"
        source.write_text("<?php echo 1;", encoding="utf-8")
        command = [sys.executable, str(ENTRY), "ui", "snapshot", "--project", str(self.project), "--view", "review"]
        result = json.loads(subprocess.check_output(command))
        self.assertEqual(result["status"], "PASS")
        payload = dict(round=1, requirements_revision=1, findings=[dict(id="F-001", file="demo.php")])
        with self.assertRaisesRegex(ValueError, "captured before inspection"):
            self.prepare("review", payload)
        source.write_text("<?php echo 2;", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "review source snapshot is stale"):
            self.prepare("review", dict(payload, reviewed_source=result["reviewed_source"]))
        self.assertFalse((self.directory / "ui-review.json").exists())
        view, current = self.prepare("review", dict(payload, reviewed_source=reviewed_source(self.project)))
        del current["data"]["reviewed_source"]["schema_version"]
        view.view_file.write_text(json.dumps(current["data"]), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "review source snapshot is stale"):
            view.current()

    def test_review_decision_is_invalid_when_only_requirements_change(self):
        payload = dict(round=1, requirements_revision=1, findings=[dict(id="F-001")],
                       reviewed_source=reviewed_source(self.project))
        view, snapshot = self.prepare("review", payload)
        request = dict(action="triage", revision=snapshot["revision"], rows=[dict(id="F-001", action="fix")])
        self.assertEqual(view.submit(request)["requirements_revision"], 1)
        self.report_revisions(requirements=2)
        with self.assertRaisesRegex(ValueError, "Requirements revision changed"):
            view.submit(request)
        with self.assertRaisesRegex(ValueError, "Requirements revision changed"):
            view.decision()
        with self.assertRaisesRegex(ValueError, "Requirements revision changed"):
            self.prepare("review", payload)
        _, current = self.prepare("review", dict(payload, requirements_revision=2))
        self.assertNotEqual(current["revision"], snapshot["revision"])
        self.assertIsNone(view.decision())

    def test_text_review_saves_individual_decisions_for_an_exact_source(self):
        document = self.project / "guide.md"
        document.write_text("Use a clear verb. Keep this line.\n", encoding="utf-8")
        data = dict(round=1, mode="text-review", reviewed_source=reviewed_source(self.project), findings=[
            dict(id="F-001", before="Use a clear verb.", after="Start with a verb."),
            dict(id="F-002", before="Keep this line.", after=""),
            dict(id="F-003", before="clear", after="precise"),
        ])
        view, snapshot = self.prepare("review", data)
        revision = snapshot["revision"]
        with self.assertRaisesRegex(ValueError, "accept or reject"):
            view.submit(dict(action="triage", revision=revision, rows=[dict(id="F-001", action="fix")]))
        choices = [dict(id="F-001", action="accept"), dict(id="F-002", action="reject")]
        decision = view.submit(dict(action="triage", revision=revision, rows=choices))
        self.assertEqual((decision["mode"], decision["rows"]), ("text-review", choices))
        self.assertEqual(view.decision(), decision)
        document.write_text("The author revised the text.\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "review source snapshot is stale"):
            view.decision()

    def test_review_mcp_saves_only_authorized_current_decisions(self):
        spec = importlib.util.spec_from_file_location("ready_check_ui_mcp", PLUGIN / "scripts/ui-mcp.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        server = module.ReportServer()
        findings = [dict(id="F-001", source="Review"), dict(id="F-002", fixable=False)]
        view, snapshot = self.prepare("review", dict(round=1, requirements_revision=1, findings=findings,
                                      reviewed_source=reviewed_source(self.project), checks=[dict(name="Lint", status="PASS")]))
        tools = {tool["name"]: tool for tool in server.dispatch("tools/list", {})["tools"]}
        submit_tool = tools["submit_review_decisions"]
        self.assertEqual(submit_tool["_meta"]["ui"]["visibility"], ["app"])
        self.assertFalse(submit_tool["annotations"]["readOnlyHint"])
        show_args = dict(project=str(self.project), task=self.task)
        response = server.show_review(show_args)
        self.assertEqual(response["structuredContent"]["data"], snapshot["data"])
        self.assertIn("[report.md]", response["content"][0]["text"])
        handle = response["structuredContent"]["handle"]

        def submit(rows, receiver=server):
            return receiver.dispatch("tools/call", dict(name="submit_review_decisions", arguments=dict(handle=handle, rows=rows)))

        fix = dict(id="F-001", action="fix")
        accepted = dict(id="F-002", action="accept-risk", reason="Known trade-off")
        response = submit([fix, accepted], receiver=module.ReportServer())
        self.assertEqual(response["structuredContent"], {"status": "CHAT_REQUIRED"})
        self.assertTrue(submit([dict(id="F-002", action="fix")])["isError"])
        self.assertTrue(submit([dict(id="F-002", action="accept-risk")])["isError"])
        self.assertTrue(submit([dict(id="F-999", action="fix")])["isError"])
        self.assertIsNone(view.decision())
        saved = submit([fix, accepted])["structuredContent"]
        self.assertEqual(saved["rows"], [dict(fix, source="Review", reason=""), accepted])
        self.assertEqual(submit([fix, accepted])["structuredContent"], saved)
        self.assertEqual(server.show_review(show_args)["structuredContent"]["decision"], saved)
        self.assertTrue(submit([fix])["isError"])
        self.report_revisions(round_number=2)
        self.assertIn("Round changed", submit([fix, accepted])["content"][0]["text"])

    @unittest.skipIf(sys.platform == "win32", "This case changes POSIX executable permissions")
    def test_review_snapshot_tracks_git_modes_and_is_stable_across_staging(self):
        source = self.project / "build.sh"
        source.write_text("#!/bin/sh\n", encoding="utf-8")
        source.chmod(0o644)
        git = ["git", "-C", str(self.project)]
        subprocess.run([*git, "config", "core.filemode", "true"], check=True)
        before = reviewed_source(self.project)
        subprocess.run([*git, "add", source.name], check=True)
        self.assertEqual(reviewed_source(self.project), before)
        payload = dict(round=1, requirements_revision=1, findings=[dict(id="F-001")], reviewed_source=before)
        view, snapshot = self.prepare("review", payload)
        source.chmod(0o755)
        after = reviewed_source(self.project)
        self.assertNotEqual(before, after)
        with self.assertRaisesRegex(ValueError, "review source snapshot is stale"):
            view.submit(dict(action="triage", revision=snapshot["revision"], rows=[dict(id="F-001", action="fix")]))
        subprocess.run([*git, "add", source.name], check=True)
        self.assertEqual(reviewed_source(self.project), after)

    def test_gallery_accepts_distinct_actions_and_deduplicates_retries(self):
        self.report_revisions(round_number=2)
        view, state = self.prepare("qa-results", dict(round=2, scenarios=[dict(id="QA-001"), dict(id="QA-002")]))
        actions = [
            dict(action="draft", selected=["QA-001"]),
            dict(action="retest", selected=["QA-002"]),
            dict(action="false-positive", selected=["QA-001"], reason="Fixture drift"),
        ]
        for action in [*actions, actions[0]]:
            view.submit(dict(action, revision=state["revision"]))
        self.assertEqual([item["id"] for item in view.decision()["actions"]],
                         ["draft:QA-001", "retest:QA-002", "false-positive:QA-001"])
        self.assertEqual(list(view_feedback(self.directory)),
                         [dict(id="QA-001", action="false-positive", source="QA", reason="Fixture drift", round=2)])

    def test_reflect_reads_project_history_without_a_task_or_decision(self):
        self.report_file.write_text("Round: 2\nVerdict: BLOCKED\n", encoding="utf-8")
        view = View(self.project, None, "reflect", tasks=1, locale="uk")
        state = view.current()
        data = state["data"]
        self.assertEqual(data["title"], "Статистика Ready Check")
        self.assertEqual(data["metrics"][0]["value"], 1)
        self.assertEqual(data["sections"][0]["rows"][0], [self.task, self.task[-10:], 2, "Є блокери", None])
        self.assertIsNone(view.decision(state))
        with self.assertRaisesRegex(ValueError, "read-only"):
            view.submit(dict(action="approve", revision=state["revision"]))
        following = prepare(self.project, "newer task")
        Path(following["report"]).write_text("Round: 1\nVerdict: READY TO PUSH\n", encoding="utf-8")
        self.assertEqual(view.current(), state)
        latest = View(self.project, None, "reflect", tasks=1, locale="uk").current()
        self.assertEqual(latest["data"]["sections"][0]["rows"][0][0], following["task_id"])

    def test_gallery_cli_returns_saved_actions_after_round_rollover(self):
        scenarios = [dict(id="QA-001"), dict(id="QA-002")]
        view, original = self.prepare("qa-results", dict(round=1, scenarios=scenarios))
        view.submit(dict(action="retest", selected=["QA-001"], revision=original["revision"]))
        view.submit(dict(action="draft", selected=["QA-002"], revision=original["revision"]))
        self.report_revisions(round_number=2)
        _, current = self.prepare("qa-results", dict(round=2, scenarios=scenarios))
        command = [sys.executable, str(ENTRY), "ui", "decision", "--project", str(self.project),
                   "--task", self.task, "--view", "qa-results"]
        result = json.loads(subprocess.check_output(command))
        self.assertEqual(result["status"], "PASS")
        self.assertIsNone(result["decision"])
        previous, = result["previous_decisions"]
        self.assertEqual((previous["round"], previous["revision"]), (1, original["revision"]))
        self.assertEqual([item["id"] for item in previous["actions"]], ["retest:QA-001", "draft:QA-002"])
        view.submit(dict(action="draft", selected=["QA-002"], revision=current["revision"]))
        updated = json.loads(subprocess.check_output(command))
        self.assertEqual(updated["decision"]["revision"], current["revision"])
        self.assertEqual(updated["previous_decisions"], [previous])

    def test_artifacts_require_a_listed_safe_path_within_evidence(self):
        evidence = self.directory / "evidence"
        evidence.mkdir()
        (evidence / "approved.png").write_bytes(b"PNG")
        (evidence / "hidden.png").write_bytes(b"PNG")
        rows = [dict(id="QA-001", artifacts=[dict(path="evidence/approved.png")])]
        view, snapshot = self.prepare("qa-results", dict(round=1, scenarios=rows))
        revision = snapshot["revision"]
        self.assertEqual(view.artifact("evidence/approved.png", revision)[1], "image/png")
        with self.assertRaisesRegex(ValueError, "not listed"):
            view.artifact("evidence/hidden.png", revision)
        rows[0]["artifacts"][0]["path"] = "evidence/../input.json"
        with self.assertRaisesRegex(ValueError, "inside the report"):
            self.prepare("qa-results", dict(round=1, scenarios=rows))

    def test_settings_and_explicit_setup_share_project_preference(self):
        view = View(self.project, None, "settings")
        self.assertFalse(view.current()["data"]["phpstormMcp"])
        command = [sys.executable, str(ENTRY), "setup", "--project", str(self.project), "--component", "phpstorm"]
        subprocess.run([*command, "--dry-run"], capture_output=True, check=True)
        self.assertFalse(view.current()["data"]["phpstormMcp"])
        with patch("ui_state.secrets.token_hex", return_value="-" + "a" * 31):
            requested = view.submit(dict(revision=view.current()["revision"], action="connect-phpstorm"))
        self.assertTrue(requested["data"]["phpstormPending"])
        self.assertFalse(requested["data"]["phpstormMcp"])
        with self.assertRaisesRegex(ValueError, "Use a connection request"):
            view.submit(dict(revision=requested["revision"], action="set", key="phpstormMcp", value=True))
        decision = subprocess.run([sys.executable, str(ENTRY), "ui", "decision", "--project", str(self.project),
                                   "--view", "settings"], capture_output=True, check=True)
        pending = json.loads(decision.stdout)["decision"]
        self.assertEqual(pending["action"], "connect-phpstorm")
        self.assertEqual(pending["request_id"], requested["data"]["phpstormRequestId"])
        result = subprocess.run([*command, f"--phpstorm-request={pending['request_id']}"],
                                capture_output=True, check=True)
        self.assertEqual(json.loads(result.stdout)["components"][0]["connection"], "UNVERIFIED")
        current = view.current()
        self.assertTrue(current["data"]["phpstormMcp"])
        self.assertIsNone(view.decision())
        updated = view.submit(dict(revision=current["revision"], action="set", key="phpstormMcp", value=False))
        self.assertFalse(updated["data"]["phpstormMcp"])
        requested = view.submit(dict(revision=updated["revision"], action="connect-phpstorm"))
        self.assertRegex(requested["data"]["phpstormRequestId"], r"^[0-9a-f]{32}$")
        view.submit(dict(revision=requested["revision"], action="set", key="phpstormMcp", value=False))
        self.assertIsNone(view.decision())
        old_setup = [*command, "--phpstorm-request", requested["data"]["phpstormRequestId"]]
        aborted = subprocess.run(old_setup, capture_output=True)
        self.assertEqual(aborted.returncode, 2)
        self.assertIn("cancelled or replaced", json.loads(aborted.stdout)["reason"])
        replacement = view.submit(dict(revision=view.current()["revision"], action="connect-phpstorm"))
        self.assertNotEqual(replacement["revision"], requested["revision"])
        self.assertEqual(subprocess.run(old_setup, capture_output=True).returncode, 2)
        self.assertFalse(view.current()["data"]["phpstormMcp"])
        self.assertEqual(view.decision()["request_id"], replacement["data"]["phpstormRequestId"])
        subprocess.run(command, capture_output=True, check=True)
        self.assertTrue(view.current()["data"]["phpstormMcp"])

    def test_settings_widget_saves_preferences_templates_rules_and_profiles(self):
        environment = patch.dict("os.environ", {"READY_CHECK_DATA_DIR": str(self.project / "data")})
        environment.start()
        self.addCleanup(environment.stop)
        spec = importlib.util.spec_from_file_location("settings_ui_mcp", PLUGIN / "scripts/ui-mcp.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        server = module.ReportServer()
        shown = server.show_settings(dict(project=str(self.project), locale="uk"))["structuredContent"]
        self.assertEqual(shown["data"]["templates"]["commitTemplate"]["source"], "default")
        self.assertEqual(shown["data"]["qaVideo"], "failures-and-marked")
        self.assertIn("drupal", [option["id"] for option in shown["data"]["profileOptions"]])
        submit = lambda request: server.submit_settings(dict(handle=shown["handle"], request=request))["structuredContent"]
        saved = submit(dict(changes=[dict(key="browser", value="background"), dict(key="qaVideo", value="marked")],
                            templates=[dict(key="commitTemplate", content="<Subject>")],
                            rules=[dict(action="add", new="Use t() for text", must=True)],
                            profiles=[dict(profile="drupal", runner="ddev", application=".")]))["data"]
        self.assertEqual((saved["browser"], saved["sources"]["browser"]), ("background", "project"))
        self.assertEqual((saved["qaVideo"], saved["sources"]["qaVideo"]), ("marked", "project"))
        self.assertEqual(saved["templates"]["commitTemplate"], dict(source="project", content="<Subject>\n"))
        self.assertEqual((self.project / ".ai/ready-check/templates/commit-message.txt").read_text(encoding="utf-8"),
                         "<Subject>\n")
        self.assertEqual(saved["rules"], [dict(source="team", must=True, text="Use t() for text", editable=True)])
        self.assertEqual(saved["profiles"], [dict(profile="drupal", runner="ddev", application=".")])
        edited = submit(dict(rules=[dict(action="replace", source="team", text="Use t() for text", new="Use t()")]))
        self.assertEqual(edited["data"]["rules"][0]["text"], "Use t()")
        self.assertFalse(edited["data"]["rules"][0]["must"])
        cleared = submit(dict(rules=[dict(action="remove", source="team", text="Use t()")],
                              templates=[dict(key="commitTemplate", reset=True)], phpstorm="connect"))
        self.assertEqual((cleared["data"]["rules"], cleared["data"]["templates"]["commitTemplate"]["source"]),
                         ([], "default"))
        self.assertTrue(cleared["data"]["phpstormPending"])
        view = View(self.project, None, "settings", locale="uk")
        for request, error in ((dict(changes=[dict(key="browser", value="loud")]), "Invalid value for browser"),
                               (dict(changes=[dict(key="phpstormMcp", value=True)]), "Unsupported setting"),
                               (dict(templates=[dict(key="commitTemplate", content=" ")]), "Invalid template text"),
                               (dict(rules=[dict(action="remove", source="client settings", text="x")]),
                                "personal and team rules"),
                               (dict(profiles=[]), "valid profile")):
            with self.assertRaisesRegex(ValueError, error):
                view.submit(dict(request, action="apply", revision=cleared["revision"]))

    def test_cursor_setup_registers_only_an_approved_local_connection(self):
        view = View(self.project, None, "settings")
        config = self.project / ".cursor/mcp.json"
        config.parent.mkdir()
        other = dict(url="https://example.test/mcp")
        config.write_text(json.dumps(dict(mcpServers=dict(other=other))), encoding="utf-8")
        original = config.read_bytes()
        endpoint = "http://127.0.0.1:64442/stream"

        requested = view.submit(dict(revision=view.current()["revision"], action="connect-phpstorm"))
        request_id = requested["data"]["phpstormRequestId"]
        view.submit(dict(revision=requested["revision"], action="set", key="phpstormMcp", value=False))
        with patch("phpstorm_mcp.verified_endpoint", return_value=True):
            with self.assertRaisesRegex(ValueError, "cancelled or replaced"):
                enable_phpstorm(self.project, False, request_id, "cursor", endpoint)
            self.assertEqual(config.read_bytes(), original)
            self.assertFalse(view.current()["data"]["phpstormMcp"])

            pending = view.submit(dict(revision=view.current()["revision"], action="connect-phpstorm"))
            applied = enable_phpstorm(self.project, False, pending["data"]["phpstormRequestId"], "cursor", endpoint)
            repeated = enable_phpstorm(self.project, False, client="cursor", url=endpoint)

        registration = applied["components"][0]["registration"]
        self.assertEqual(registration["status"], "REGISTERED")
        self.assertTrue(registration["restart_required"])
        self.assertEqual(applied["components"][0]["connection"], "UNVERIFIED")
        self.assertEqual(repeated["components"][0]["registration"]["status"], "ALREADY_REGISTERED")
        servers = json.loads(config.read_text(encoding="utf-8"))["mcpServers"]
        self.assertEqual(servers, {"other": other, registration["server"]: dict(url=endpoint,
                         headers={"IJ_MCP_SERVER_PROJECT_PATH": "${workspaceFolder}"})})
        subprocess.run(["git", "check-ignore", str(config)], cwd=self.project, capture_output=True, check=True)
        self.assertTrue(view.current()["data"]["phpstormMcp"])
        self.assertIsNone(view.decision())

    def test_cursor_setup_leaves_tracked_config_and_missing_server_alone(self):
        config = self.project / ".cursor/mcp.json"
        config.parent.mkdir()
        config.write_text('{"mcpServers": {}}\n', encoding="utf-8")
        subprocess.run(["git", "add", str(config)], cwd=self.project, capture_output=True, check=True)
        endpoint = "http://127.0.0.1:64442/stream"
        with patch("phpstorm_mcp.verified_endpoint", return_value=True):
            with self.assertRaisesRegex(ValueError, "tracked Cursor MCP config"):
                enable_phpstorm(self.project, False, client="cursor", url=endpoint)
        self.assertEqual(config.read_text(encoding="utf-8"), '{"mcpServers": {}}\n')
        self.assertFalse(View(self.project, None, "settings").current()["data"]["phpstormMcp"])

        with patch("phpstorm_mcp.verified_endpoint", return_value=False):
            result = enable_phpstorm(self.project, False, client="cursor", url=endpoint)["components"][0]
        self.assertEqual(result["registration"]["status"], "SERVER_UNAVAILABLE")
        self.assertEqual(result["connection"], "UNVERIFIED")
        self.assertEqual(config.read_text(encoding="utf-8"), '{"mcpServers": {}}\n')

    def test_cursor_setup_preserves_concurrent_config_edit_and_can_retry(self):
        config = self.project / ".cursor/mcp.json"
        config.parent.mkdir()
        config.write_text('{"mcpServers": {}}\n', encoding="utf-8")
        updated = '{"mcpServers": {"new-server": {"url": "https://example.test/mcp"}}}\n'
        view = View(self.project, None, "settings")
        request = view.submit(dict(revision=view.current()["revision"], action="connect-phpstorm"))
        request_id = request["data"]["phpstormRequestId"]
        apply_exclude = git_exclude.apply

        def save_from_cursor(plan, **kwargs):
            apply_exclude(plan, **kwargs)
            if "/.cursor/mcp.json" in plan["entries"]:
                config.write_text(updated, encoding="utf-8")

        endpoint = "http://127.0.0.1:64442/stream"
        with patch("phpstorm_mcp.verified_endpoint", return_value=True):
            with patch.object(git_exclude, "apply", side_effect=save_from_cursor):
                with self.assertRaisesRegex(ValueError, "File changed during setup"):
                    enable_phpstorm(self.project, False, request_id, "cursor", endpoint)
            self.assertEqual(config.read_text(encoding="utf-8"), updated)
            self.assertFalse(view.current()["data"]["phpstormMcp"])
            self.assertEqual(view.decision()["request_id"], request_id)
            result = enable_phpstorm(self.project, False, request_id, "cursor", endpoint)["components"][0]
        self.assertEqual(result["registration"]["status"], "REGISTERED")
        servers = json.loads(config.read_text(encoding="utf-8"))["mcpServers"]
        self.assertEqual(servers["new-server"], {"url": "https://example.test/mcp"})
        self.assertIsNone(view.decision())

    def test_cursor_setup_verifies_unicode_project_with_inspection_only(self):
        endpoint = "http://127.0.0.1:64442/stream"
        for index, tool in enumerate(("lint_files", "get_file_problems")):
            with self.subTest(tool=tool):
                project = self.project / f"Проєкт-{index}"
                project.mkdir()
                subprocess.run(["git", "init", "--quiet"], cwd=project, capture_output=True, check=True)
                (project / "index.php").write_text("<?php\n", encoding="utf-8")
                subprocess.run(["git", "add", "index.php"], cwd=project, capture_output=True, check=True)

                def reply(_port, headers, method, params, request_id=None):
                    self.assertNotIn("IJ_MCP_SERVER_PROJECT_PATH", headers)
                    if method == "initialize":
                        return dict(serverInfo=dict(name="PhpStorm MCP Server"), protocolVersion="2025-03-26")
                    if method == "tools/list":
                        return dict(tools=[dict(name=tool)])
                    if method == "tools/call":
                        self.assertEqual(params["name"], tool)
                        args = params["arguments"]
                        self.assertEqual(args["projectPath"], str(project))
                        self.assertEqual(args.get("files", [args.get("filePath")]), ["index.php"])
                    return {}

                with patch("phpstorm_mcp.rpc", side_effect=reply):
                    result = enable_phpstorm(project, False, client="cursor", url=endpoint)["components"][0]
                registration = result["registration"]
                self.assertEqual(registration["status"], "REGISTERED")
                config = json.loads((project / ".cursor/mcp.json").read_text(encoding="utf-8"))
                self.assertEqual(config["mcpServers"][registration["server"]], {"url": endpoint})

    def test_qa_results_render_custom_labels_and_read_hidden_round_metadata(self):
        self.report_file.write_text("# Результати\n\n<!--\nRound: 1\n-->\n", encoding="utf-8")
        data = dict(locale="pl-PL", round=1, scenarios=[dict(id="QA-001", status="FAIL")])
        with self.assertRaisesRegex(ValueError, "complete translation"):
            self.prepare("qa-results", data)
        labels = json.loads((PLUGIN / "ui/qa-labels.json").read_text(encoding="utf-8"))["en"]
        labels["qaResults"] = "Wyniki testów"
        labels["statuses"]["FAIL"] = "Niepowodzenie"
        labels["expected"], labels["actual"] = "Oczekiwano", "Uzyskano"
        data["scenarios"][0].update(expected="First", actual="Second")
        view, snapshot = self.prepare("qa-results", dict(data, labels=labels))
        self.assertEqual(view.current(require_current_round=True), snapshot)
        self.assertEqual(snapshot["data"]["labels"]["statuses"]["FAIL"], "Niepowodzenie")
        markdown = qa_markdown(snapshot["data"])
        self.assertLess(markdown.index("**Oczekiwano** First"), markdown.index("**Uzyskano** Second"))
        labels.pop("media")
        labels["presentation"].pop("technicalDetails")
        labels["presentation"].pop("impact")
        self.prepare("qa-results", dict(data, labels=labels))

    def test_qa_markdown_separates_behavior_impact_and_technical_details(self):
        data = dict(round=1, locale="uk", scenarios=[dict(id="QA-001", status="FAIL",
                    expected="The record is visible.", actual="The record is missing.",
                    impact="The user cannot continue.", log="value: null\n~~~\n</details>", location="fixture/example")])
        _, snapshot = self.prepare("qa-results", data)
        markdown = qa_markdown(snapshot["data"])
        self.assertIn("**Очікуваний результат** The record is visible.", markdown)
        self.assertIn("**Фактичний результат** The record is missing.", markdown)
        self.assertLess(markdown.index("Очікуваний результат"), markdown.index("Фактичний результат"))
        self.assertLess(markdown.index("The record is missing."), markdown.index("<details>"))
        self.assertLess(markdown.index("The user cannot continue."), markdown.index("<details>"))
        self.assertLess(markdown.index("<details>"), markdown.index("value: null"))
        self.assertIn("~~~~text\nvalue: null\n~~~\n</details>\n~~~~", markdown)
        self.assertLess(markdown.index("fixture/example"), markdown.rindex("</details>"))
        data["labels"] = {"presentation": {"technicalDetails": "A < B & C"}}
        self.assertIn("<summary>A &lt; B &amp; C</summary>", qa_markdown(data))

    def test_qa_results_keep_explicit_comparisons_and_reject_ambiguous_pairs(self):
        evidence = self.directory / "evidence"
        evidence.mkdir()
        for name in ("old.png", "new.png", "new.webm"):
            (evidence / name).write_bytes(b"evidence")

        def asset(name, side):
            return dict(path="evidence/" + name, title=name,
                        comparison=dict(id="save-screen", side=side))

        def prepare_pair(*items):
            return self.prepare("qa-results", dict(round=1, locale="uk",
                                scenarios=[dict(id="QA-001", status="PASS", artifacts=list(items))]))

        before, after = asset("old.png", "before"), asset("new.png", "after")
        view, snapshot = prepare_pair(before, after)
        data = snapshot["data"]
        self.assertEqual(data["scenarios"][0]["artifacts"], [before, after])
        self.assertIn("**До** · [old.png](evidence/old.png)", qa_markdown(data))
        self.assertIn("**Після** · [new.png](evidence/new.png)", qa_markdown(data))
        for items, message in [
            ((before,), "both a before and an after"),
            ((before, before), "more than one before"),
            ((before, asset("old.png", "after")), "two distinct images"),
            ((before, asset("new.webm", "after")), "two distinct images"),
            ((before, asset("new.png", "unknown")), "before or after side"),
        ]:
            with self.subTest(items=items), self.assertRaisesRegex(ValueError, message):
                prepare_pair(*items)
        self.assertEqual(view.current(), snapshot)

    def test_qa_widget_and_markdown_use_the_same_round_and_evidence(self):
        evidence = self.directory / "evidence"
        evidence.mkdir()
        (evidence / "listed clip.webm").write_bytes(b"clip")
        (evidence / "private.webm").write_bytes(b"private")
        (evidence / "saved.png").write_bytes(b"screenshot")
        rows = [dict(id="QA-001", title="Save [record]", status="PASS", artifacts=[
                    dict(path="evidence/saved.png", title="Saved state")]),
                dict(id="QA-002", status="FAIL", steps=["Open the form"], artifacts=[
                    dict(path="evidence/listed clip.webm", title="Recording")])]
        _, snapshot = self.prepare("qa-results", dict(round=1, duration_seconds=7.5, scenarios=rows))
        args = dict(project=str(self.project), task=self.task)
        with subprocess.Popen([sys.executable, str(ENTRY), "ui-mcp"], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, encoding="utf-8") as server:
            def call(method, params=None):
                server.stdin.write(json.dumps(dict(jsonrpc="2.0", id=1, method=method, params=params or {})) + "\n")
                server.stdin.flush()
                return json.loads(server.stdout.readline())

            try:
                ui = {"io.modelcontextprotocol/ui": {"mimeTypes": ["text/html;profile=mcp-app"]}}
                call("initialize", {"protocolVersion": "2025-11-25", "capabilities": {"extensions": ui}})
                show, media, report_link, *_ = call("tools/list")["result"]["tools"]
                self.assertEqual(media["_meta"]["ui"]["visibility"], ["app"])
                self.assertEqual(report_link["_meta"]["ui"]["visibility"], ["app"])
                self.assertEqual(report_link["inputSchema"]["required"], ["handle", "path"])
                uri = show["_meta"]["ui"]["resourceUri"]
                widget = call("resources/read", dict(uri=uri))["result"]["contents"][0]
                self.assertEqual(widget["mimeType"], "text/html;profile=mcp-app")
                self.assertIs(widget["_meta"]["ui"]["prefersBorder"], False)
                self.assertIn('id="ready-check"', widget["text"])
                shown = call("tools/call", dict(name=show["name"], arguments=args))["result"]
                self.assertIn(f"[report.md]({self.report_file.as_posix()})", shown["content"][0]["text"])
                data = shown["structuredContent"]
                self.assertEqual(data["data"], snapshot["data"])
                markdown = qa_markdown(data["data"])
                self.assertLess(markdown.index("QA-002"), markdown.index("QA-001"))
                self.assertIn(r"Save \[record\]", markdown)
                self.assertIn("[Recording](evidence/listed%20clip.webm)", markdown)
                self.assertIn("[Saved state](evidence/saved.png)", markdown)
                media_uri = f"ready-check-media://evidence/{data['handle']}/evidence%2Flisted%20clip.webm"
                clip = call("resources/read", dict(uri=media_uri))["result"]["contents"][0]
                self.assertEqual(base64.b64decode(clip["blob"]), b"clip")
                hidden = dict(handle=data["handle"], path="evidence/private.webm")
                reply = call("tools/call", dict(name=media["name"], arguments=hidden))["result"]
                self.assertTrue(reply["isError"])
                self.report_revisions(round_number=2)
                self.assertIn("Round changed", call("resources/read", dict(uri=media_uri))["error"]["message"])
            finally:
                server.stdin.close()
                server.wait(timeout=5)

    @patch.dict("os.environ", {"SSH_CONNECTION": "", "SSH_CLIENT": ""})
    def test_qa_chat_links_only_the_report_and_download_url_refreshes(self):
        spec = importlib.util.spec_from_file_location("ready_check_ui_mcp", PLUGIN / "scripts/ui-mcp.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        args = dict(project=str(self.project), task=self.task)
        server = module.ReportServer()
        artifact = "evidence/clip.webm"
        (self.directory / "evidence").mkdir()
        (self.directory / artifact).touch()
        for locale, caption, passed in (
            ("ru-RU", "Результаты QA", "Пройдено"),
            ("en-US", "QA results", "Passed"),
        ):
            with self.subTest(locale=locale):
                _, snapshot = self.prepare("qa-results", dict(round=1, locale=locale,
                                           scenarios=[dict(id="QA-001", status="PASS", artifacts=[dict(path=artifact)])]))
                original = "http://127.0.0.1:43001/#original"
                updated = "http://127.0.0.1:43002/#updated"
                with patch.object(module, "start", side_effect=[(original, None, None), (updated, None, None)]):
                    shown = server.show(args)
                    chat = shown["content"][0]["text"]
                    self.assertIn(caption, chat)
                    self.assertIn(f"[report.md]({self.report_file.as_posix()})", chat)
                    self.assertNotIn(original, chat)
                    self.assertEqual(shown["structuredContent"]["url"], original)
                    self.assertIn(passed, qa_markdown(snapshot["data"]))
                    handle = shown["structuredContent"]["handle"]
                    server.sessions[handle]["expires"] = 0
                    refreshed = urlsplit(server.report_link(handle, artifact)["structuredContent"]["url"])
                    self.assertEqual((refreshed.port, refreshed.path), (43002, "/asset"))
                    self.assertEqual(parse_qs(refreshed.query)["access"], ["updated"])
        with patch.object(module, "start", side_effect=OSError):
            chat = server.show(args)["content"][0]["text"]
            self.assertIn("[report.md]", chat)
            self.assertNotIn("(HTML)", chat)
        self.report_revisions(round_number=2)
        with self.assertRaisesRegex(ValueError, "Round changed"):
            server.report_link(handle, artifact)

    def test_ssh_qa_widget_carries_listed_media_within_its_size_budget(self):
        spec = importlib.util.spec_from_file_location("ready_check_ui_mcp", PLUGIN / "scripts/ui-mcp.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        evidence = self.directory / "evidence"
        evidence.mkdir()
        media_files = {"listed.png": b"image", "listed.webm": b"clip", "large.webm": b"long clip",
                       "private.png": b"private"}
        for name, content in media_files.items():
            (evidence / name).write_bytes(content)
        assets = [dict(path="evidence/" + name) for name in media_files if name != "private.png"]
        rows = [dict(id="QA-001", status="FAIL", artifacts=assets)]
        self.prepare("qa-results", dict(round=1, scenarios=rows))

        with patch.dict(module.os.environ, {"SSH_CONNECTION": "test"}), patch.object(module, "SSH_MEDIA_LIMIT", 9):
            server = module.ReportServer()
            shown = server.show(dict(project=str(self.project), task=self.task))
        data = shown["structuredContent"]
        self.assertNotIn("url", data)
        self.assertNotIn("_meta", shown)
        files = {path: base64.b64decode(asset["blob"]) for path, asset in data["embeddedMedia"].items()}
        self.assertEqual(files, {"evidence/listed.png": b"image", "evidence/listed.webm": b"clip"})

    def test_loopback_requires_token_identity_and_serves_a_media_range(self):
        evidence = self.directory / "evidence"
        evidence.mkdir()
        (evidence / "screen.png").write_bytes(b"PNG")
        (evidence / "play.webm").write_bytes(b"0123456789")
        rows = [dict(id="QA-001", artifacts=[dict(path="evidence/screen.png"), dict(path="evidence/play.webm")])]
        view, snapshot = self.prepare("qa-results", dict(round=1, scenarios=rows))
        try:
            server = LocalView(view)
        except PermissionError:
            self.skipTest("Loopback sockets are unavailable in this sandbox")
        self.addCleanup(server.server_close)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        connection = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        self.addCleanup(connection.close)

        def get(path, headers=None):
            connection.request("GET", path, headers=headers or {})
            response = connection.getresponse()
            return response.status, response.read()

        self.assertEqual(get("/state", {"Host": "unexpected.test"})[0], 403)
        self.assertEqual(get("/state")[0], 404)
        self.assertEqual(get("/state", {"Authorization": "Bearer " + server.token})[0], 200)
        connection.request("GET", "/")
        response = connection.getresponse()
        self.assertEqual(response.status, 200)
        self.assertIn("media-src 'self'", response.getheader("Content-Security-Policy"))
        self.assertIn(b'id="ready-check"', response.read())
        connection.request("POST", "/decision", body=b"{}", headers={"Authorization": "Bearer " + server.token})
        response = connection.getresponse()
        self.assertEqual(response.status, 501)
        response.read()
        access = f"&access={server.token}&revision={snapshot['revision']}"
        self.assertEqual(get("/asset?name=evidence/screen.png" + access), (200, b"PNG"))
        url = "/asset?name=evidence/play.webm" + access
        connection.request("GET", url, headers={"Range": "bytes=2-5"})
        response = connection.getresponse()
        self.assertEqual(response.status, 206)
        self.assertEqual(response.getheader("Content-Type"), "video/webm")
        self.assertEqual(response.getheader("Content-Range"), "bytes 2-5/10")
        self.assertEqual(response.read(), b"2345")
        connection.request("GET", url + "&download=1")
        response = connection.getresponse()
        self.assertEqual(response.getheader("Content-Disposition"), "attachment; filename*=UTF-8''play.webm")
        self.assertEqual(response.read(), b"0123456789")
        self.report_revisions(round_number=2)
        for route, headers in (("/state", {"Authorization": "Bearer " + server.token}), (url, {})):
            status, body = get(route, headers)
            self.assertEqual(status, 400)
            self.assertIn("Round changed", json.loads(body)["error"])
        self.prepare("qa-results", dict(round=2, scenarios=rows))
        status, body = get(url)
        self.assertEqual(status, 400)
        self.assertIn("out of date", json.loads(body)["error"])
