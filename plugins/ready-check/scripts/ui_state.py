import hashlib
import json
import re
import secrets
from pathlib import Path

import settings
import settings_view
from fingerprint import work_fingerprint
from project import BASE, ensure_excluded, migrate, migration_lock, redirected, toplevel, write_json
from reports import branch_name, prepare


VIEWS = ("requirements", "qa-plan", "qa-results", "review", "settings", "reflect", "reflect-proposals")
PROPOSAL_TYPES = ("review-item", "qa-item", "rule", "process", "ready-check-bug")
ASSET_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
               ".webp": "image/webp", ".gif": "image/gif", ".mp4": "video/mp4",
               ".webm": "video/webm", ".txt": "text/plain", ".log": "text/plain"}
TRIAGE = ("fix", "accept-risk", "false-positive", "out-of-scope")
TEXT_REVIEW_ACTIONS = ("accept", "reject")
QA_TRIAGE = ("fix", "retest", "false-positive", "accept-risk")
LABEL_FILES = {"requirements": "requirements-labels.json", "qa-plan": "qa-plan-labels.json", "review": "review-labels.json",
               "reflect-proposals": "proposals-labels.json"}
OPTIONAL_LABELS = {
    "qa-plan-labels.json": {"purpose", "technicalDetails", "requirements", "requiredReason", "riskLevels",
                            "viaChat", "approveInChat", "preparingChat", "editScenario", "editHint", "qaMode"},
    "requirements-labels.json": {"undecided", "edit", "editTitle"},
    "review-labels.json": {"blocking", "trigger", "impact", "expected", "technicalDetails", "viaChat", "preparingChat",
                           "fixAll", "reasonMissing", "results", "textReview"},
    "qa-labels.json": {"viaChat", "preparingChat", "presentation.technicalDetails", "presentation.impact", "presentation.excerptTruncated",
                       "decisions.reasonMissing", "media.pause", "media.position", "media.speed", "media.more"},
}
IDE_STATUSES = ("unverified", "available", "unavailable")
COMMON = ("locale", "title", "round", "status", "coverage", "limitations")
DETAILS = ("id", "title", "role", "risk", "requirements", "steps", "expected")
VIEW_FIELDS = {
    "requirements": ("criteria", "requirements_revision", "labels"),
    "qa-plan": ("scenarios", "qa_plan_revision", "requirements_revision", "qa_mode", "charter", "labels"),
    "qa-results": ("scenarios", "labels", "duration_seconds", "environment", "mode"),
    "review": ("findings", "reviewed_source", "requirements_revision", "checks", "stats", "labels", "mode", "verdict",
               "results"),
    "reflect-proposals": ("proposals", "snapshot", "labels"),
}
ROW_FIELDS = {
    "requirements": ("clarity", "context", "source", "verification"),
    "qa-plan": ("required", "required_reason", "purpose", "recording", "recording_required", "evidence",
                "environment", "preconditions", "execution", "test_data", "cleanup", "recording_scope",
                "kind", "category"),
    "qa-results": ("kind", "category", "status", "actual", "artifacts", "elapsed", "classification", "location",
                   "impact", "log"),
    "review": ("description", "trigger", "impact", "severity", "source", "file", "line", "snippet", "blocking", "fixable",
               "before", "after"),
    "reflect-proposals": ("type", "case", "evidence", "text", "target"),
}


def object_at(path):
    if redirected(path) or not path.is_file() or path.stat().st_size > 2_000_000:
        raise ValueError(f"Expected a local JSON object at {path.name}")
    result = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(result, dict):
        raise ValueError("Expected a JSON object")
    return result


def indexed(rows, pattern):
    if not isinstance(rows, list):
        raise ValueError("Expected an array of rows")
    items = {}
    for row in rows:
        identifier = row.get("id") if isinstance(row, dict) else None
        if not isinstance(identifier, str) or not re.fullmatch(pattern, identifier) or identifier in items:
            raise ValueError("Row IDs must be valid and unique")
        items[identifier] = row
    return items


def identity(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def positive_number(value):
    return type(value) is int and value > 0


LANGUAGE_TAG = r"[a-zA-Z]{2,8}(?:-[a-zA-Z0-9]{1,8})*"


def check_language_tag(locale):
    if not isinstance(locale, str) or not re.fullmatch(LANGUAGE_TAG, locale):
        raise ValueError("A valid language tag is required")


def check_labels(data, name, trim=None):
    locale = data.get("locale", "en")
    check_language_tag(locale)
    path = Path(__file__).resolve().parent.parent / "ui" / name
    available = json.loads(path.read_text(encoding="utf-8"))

    if locale.lower().split("-")[0] not in available or "labels" in data:
        labels = data.get("labels")
        expected = available["en"]

        if trim and isinstance(labels, dict):
            labels, expected = trim(labels, expected)
            data["labels"] = labels

        validate_label_map(expected, labels, OPTIONAL_LABELS.get(name, set()))


def trim_qa_labels(labels, expected):
    labels = labels.copy()

    for group, field in (("presentation", "showAddress"), ("downloads", "address")):
        if isinstance(labels.get(group), dict):
            labels[group] = {key: value for key, value in labels[group].items() if key != field}

    expected = {key: value for key, value in expected.items()
                if key not in {"presentation", "media", "downloads", "decisions"} or key in labels}
    return labels, expected


def check_qa_labels(data):
    check_labels(data, "qa-labels.json", trim_qa_labels)


def validate_label_map(expected, labels, optional, prefix=""):
    if not isinstance(labels, dict) or labels.keys() - expected.keys() or any(
        prefix + key not in optional for key in expected.keys() - labels.keys()
    ):
        raise ValueError("Provide a complete translation of the report labels")
    for key, label in labels.items():
        template = expected[key]
        if isinstance(template, dict):
            validate_label_map(template, label, optional, prefix + key + ".")
        elif not isinstance(label, str) or not label.strip() or len(label) > 1024:
            raise ValueError(f"Invalid report label: {key}")


def reviewed_source(root):
    return dict(schema_version=1, branch=branch_name(root), fingerprint=work_fingerprint(root))


class View:
    def __init__(self, project, task, kind, ide_status="unverified", tasks=10, locale="en", snapshot=None):
        project = Path(project).resolve(strict=True)
        self.root = toplevel(project)
        if not self.root or not project.is_dir() or kind not in VIEWS or ide_status not in IDE_STATUSES:
            raise ValueError("A Git project and a supported view are required")
        self.kind = kind
        self.task = task
        self.ide_status = ide_status
        self.locale = locale
        if kind == "settings":
            check_language_tag(locale)
        self.phpstorm_request = self.root / BASE / settings.PHPSTORM_REQUEST
        self.directory = None
        if kind == "reflect":
            from reflect_collect import collect, dashboard, read_snapshot

            check_language_tag(locale)

            if not positive_number(tasks):
                raise ValueError("Reflect needs a positive task count")
            digest = read_snapshot(self.root, snapshot) if snapshot is not None else collect(self.root, tasks)
            self.reflect_data = dashboard(digest, locale)
        self.snapshot = None
        if kind == "reflect-proposals":
            from reflect_collect import read_snapshot, snapshot_path

            read_snapshot(self.root, snapshot)
            self.snapshot = snapshot
            self.directory = snapshot_path(self.root, snapshot).parent
            self.view_file = self.directory / f"ui-reflect-proposals-{snapshot}.json"
        if kind not in {"settings", "reflect", "reflect-proposals"}:
            if not task:
                raise ValueError("A task ID is required for this view")
            target = prepare(project, task, dry_run=True)
            self.directory = Path(target["directory"])
            if (target["task_id"] != task or not self.directory.is_relative_to(self.root / BASE / "reports")
                    or not self.directory.is_dir() or redirected(self.directory)):
                raise ValueError("The report must already exist in the current branch's Ready Check storage")
            self.view_file = self.directory / f"ui-{kind}.json"

    def path(self, name):
        if (not isinstance(name, str) or not name or "\\" in name or ":" in name
                or Path(name).is_absolute() or Path(name).as_posix() != name):
            raise ValueError("Expected a path relative to the report")
        current = self.directory
        for part in Path(name).parts:
            if part == "..":
                raise ValueError("The path must stay inside the report")
            current = current / part
            if redirected(current):
                raise ValueError("Report paths must use real files and directories")
        return current

    def prepare(self, name):
        if not self.directory:
            raise ValueError("This view reads existing project data without preparation")
        data = object_at(self.path(name))
        if self.kind in {"review", "qa-results"}:
            modes = ("standard", "comments-only", "text-review") if self.kind == "review" else ("standard", "comments-only")
            if data.get("mode", "standard") not in modes:
                raise ValueError("Unsupported review mode")
        if self.kind != "reflect-proposals" and not positive_number(data.get("round")):
            raise ValueError("A positive round is required")
        if self.kind == "reflect-proposals":
            if data.get("snapshot") != self.snapshot:
                raise ValueError("The proposals must reference this Reflect snapshot")
            for row in indexed(data.get("proposals"), r"P-\d{3,}").values():
                if (row.get("type") not in PROPOSAL_TYPES or not isinstance(row.get("title"), str) or
                    not row["title"].strip()):
                    raise ValueError("Every proposal needs a title and a supported type")
        elif self.kind == "requirements":
            criteria = indexed(data.get("criteria"), r"RC-\d{3,}")
            if not criteria or not positive_number(data.get("requirements_revision")):
                raise ValueError("A requirements revision and at least one criterion are required")
            for row in criteria.values():
                if not isinstance(row.get("title"), str) or not row["title"].strip() or row.get("clarity") not in {"DRAFT", "DEFINED"}:
                    raise ValueError("Every criterion needs a title and DRAFT or DEFINED clarity")
                if row["clarity"] == "DEFINED" and (not isinstance(row.get("expected"), str) or not row["expected"].strip()):
                    raise ValueError("A defined criterion needs an acceptance outcome")
                for key in ("expected", "context", "source", "verification"):
                    if key in row and not isinstance(row[key], str):
                        raise ValueError("Requirement details must be text")
        elif self.kind == "review":
            findings = indexed(data.get("findings"), r"F-\d{3,}")
            if any("fixable" in item and type(item["fixable"]) is not bool for item in findings.values()):
                raise ValueError("Each review finding's fixable field must be a boolean")
            if "reviewed_source" not in data:
                raise ValueError("The findings need the source snapshot captured before inspection.")
            if data.get("mode") == "text-review":
                for item in findings.values():
                    before, after = item.get("before"), item.get("after")
                    if (not isinstance(before, str) or not before.strip() or len(before) > 4000
                            or not isinstance(after, str) or len(after) > 4000 or before == after):
                        raise ValueError("A text suggestion needs an original excerpt and a different replacement")
            elif not positive_number(data.get("requirements_revision")):
                raise ValueError("The findings need the requirements revision reviewed.")
            for key in ("verdict", "results"):
                if key in data and (not isinstance(data[key], str) or not data[key].strip() or len(data[key]) > 20000):
                    raise ValueError("Review verdict and results must be non-empty text")
            if "results" in data and data.get("mode") != "comments-only":
                raise ValueError("Review results belong to No fixes mode")
        else:
            indexed(data.get("scenarios"), r"QA-\d{3,}")
        if self.kind == "qa-plan":
            if not all(positive_number(data.get(key)) for key in ("qa_plan_revision", "requirements_revision")):
                raise ValueError("Both the plan and requirements revisions are required")
            if data.get("qa_mode", "full") not in ("full", "smoke"):
                raise ValueError("QA mode must be full or smoke")
            for row in data["scenarios"]:
                if type(row.get("required")) is not bool:
                    raise ValueError("Every scenario must declare whether it is required")
                if row.get("recording_required") and not row.get("recording"):
                    raise ValueError("A mandatory recording requires a recording description")
        if self.kind == "qa-results":
            check_qa_labels(data)
        elif self.kind in LABEL_FILES:
            check_labels(data, LABEL_FILES[self.kind])

        data = {key: data[key] for key in (*COMMON, *VIEW_FIELDS[self.kind]) if key in data}
        row_key = {"requirements": "criteria", "review": "findings", "reflect-proposals": "proposals"}.get(self.kind, "scenarios")
        data[row_key] = [{key: row[key] for key in (*DETAILS, *ROW_FIELDS[self.kind]) if key in row}
                         for row in data[row_key]]
        if self.kind == "qa-results":
            for row in data[row_key]:
                row["artifacts"] = self.qa_artifacts(row.get("artifacts", []))

                if "log" in row and (not isinstance(row["log"], str) or len(row["log"]) > 4_000):
                    raise ValueError("A scenario log excerpt must be text of up to 4,000 characters")

        with migration_lock(self.directory):
            self.check_freshness(data, require_current_round=True)
            write_json(self.view_file, data, self.root)
        return self.current()

    def check_freshness(self, data, *, require_current_round=False):
        if self.kind == "review":
            if data.get("reviewed_source") != reviewed_source(self.root):
                raise ValueError("The review source snapshot is stale. Refresh the findings before using this view.")
            fields = [("round", "Round")]
            if data.get("mode") != "text-review":
                fields.insert(0, ("requirements_revision", "Requirements revision"))
        elif self.kind == "requirements":
            fields = [("requirements_revision", "Requirements revision"), ("round", "Round")]
        elif self.kind == "qa-plan":
            fields = [("requirements_revision", "Requirements revision"), ("qa_plan_revision", "QA plan revision")]
            if require_current_round:
                fields.append(("round", "Round"))
        elif self.kind == "qa-results" and require_current_round:
            fields = [("round", "Round")]
        else:
            return
        report = self.path("report.md")
        if not report.is_file():
            raise ValueError("Save the task report and its current revisions before opening this view.")
        text = report.read_text(encoding="utf-8-sig")
        for key, label in fields:
            revisions = re.findall(rf"^{label}:[ \t]*([1-9][0-9]*)[ \t]*$", text, re.MULTILINE)
            if len(revisions) != 1 or not positive_number(data.get(key)):
                raise ValueError(f"The task report and view must record the current {label}.")
            if revisions[0] != str(data[key]):
                raise ValueError(f"{label} changed. Refresh this view before using it.")

    def current(self, expected_revision=None, *, require_current_round=False):
        if self.kind == "reflect":
            data = self.reflect_data
        elif self.kind == "settings":
            data = settings_view.snapshot(self.root)
            data.update(locale=self.locale, ideStatus=self.ide_status)
            pending = settings.pending_phpstorm_request(self.root) if not data["phpstormMcp"] else None
            data["phpstormPending"] = bool(pending)
            if pending:
                data["phpstormRequestId"] = pending["request_id"]
        else:
            data = object_at(self.view_file)
            self.check_freshness(data, require_current_round=require_current_round)
        revision = identity(data)
        if expected_revision is not None and expected_revision != revision:
            raise ValueError("This view is out of date. Open the current round or revision.")
        return dict(view=self.kind, task=self.task, revision=revision, data=data)

    def artifact_path(self, name):
        path = self.path(name)
        if (not path.is_relative_to(self.directory / "evidence") or not path.is_file()
                or path.suffix.lower() not in ASSET_TYPES):
            raise ValueError("Expected a supported local evidence file")
        return path

    def qa_artifacts(self, rows):
        assets = []
        pairs = {}
        for row in rows:
            path = self.artifact_path(row["path"])
            asset = {key: row[key] for key in ("path", "title", "chapters") if key in row}
            if "comparison" in row:
                comparison = row["comparison"]
                if not isinstance(comparison, dict):
                    raise ValueError("A comparison needs an ID and a before or after side.")
                identifier, side = comparison.get("id"), comparison.get("side")
                if (not isinstance(identifier, str) or not re.fullmatch(r"[a-zA-Z0-9._-]{1,80}", identifier)
                        or side not in ("before", "after")):
                    raise ValueError("A comparison needs an ID and a before or after side.")
                pair = pairs.setdefault(identifier, {})
                if side in pair:
                    raise ValueError(f"Comparison {identifier} has more than one {side} item.")
                kind = ASSET_TYPES[path.suffix.lower()].split("/")[0]
                pair[side] = (path, kind)
                asset["comparison"] = {"id": identifier, "side": side}
            assets.append(asset)
        for identifier, pair in pairs.items():
            if pair.keys() != {"before", "after"}:
                raise ValueError(f"Comparison {identifier} needs both a before and an after item.")
            before, after = pair["before"], pair["after"]
            if before[0] == after[0] or before[1] != after[1] or before[1] not in {"image", "video"}:
                raise ValueError(f"Comparison {identifier} needs two distinct images or two distinct videos.")
        return assets

    def artifact(self, name, revision):
        if self.kind != "qa-results":
            raise ValueError("Artifacts belong to a QA results view")
        cases = self.current(revision, require_current_round=True)["data"]["scenarios"]
        if not any(asset["path"] == name for case in cases for asset in case.get("artifacts", [])):
            raise ValueError("Artifact is not listed in this round")
        path = self.artifact_path(name)
        return path, ASSET_TYPES[path.suffix.lower()]

    def decision(self, current=None):
        if self.kind == "reflect":
            return None
        current = current or self.current(require_current_round=self.kind == "qa-plan")
        if self.kind == "settings":
            pending = settings.pending_phpstorm_request(self.root)
            return pending if pending and pending["request_id"] == current["data"].get("phpstormRequestId") else None
        return self.read_decision(current["revision"])

    def read_decision(self, revision):
        path = self.decision_path(revision)
        if not path.exists():
            return None
        decision = object_at(path)
        if (decision["revision"] != revision or decision["view"] != self.kind
                or decision["task"] != self.task):
            return None
        if self.kind == "qa-results" and decision.get("action") != "triage":
            return dict(decision, actions=gallery_actions(decision))
        return decision

    def previous_gallery_decisions(self, current):
        prefix = "ui-qa-results-decision-"
        decisions = []
        for path in self.directory.glob(prefix + "*.json"):
            revision = path.stem.removeprefix(prefix)
            if revision == current["revision"] or not re.fullmatch(r"[a-f0-9]{64}", revision):
                continue
            decision = self.read_decision(revision)
            if decision:
                decisions.append(decision)
        return sorted(decisions, key=lambda decision: (decision["round"], decision["revision"]))

    def decision_path(self, revision):
        return self.directory / f"ui-{self.kind}-decision-{revision}.json"

    def submit(self, request):
        if self.kind == "reflect":
            raise ValueError("The Reflect overview is read-only")
        if not isinstance(request, dict):
            raise ValueError("Expected a decision object")
        if self.kind == "settings":
            return self.submit_settings(request)

        with migration_lock(self.directory):
            current = self.current(require_current_round=self.kind == "qa-plan" or
                                   (self.kind == "qa-results" and request.get("action") == "triage"))
            if self.kind in {"review", "qa-results"} and current["data"].get("mode") == "comments-only":
                raise ValueError("Comments-only reports do not accept fix decisions")
            if request.get("revision") != current["revision"]:
                raise ValueError("This view is out of date. Open the current round or revision.")
            decision = self.validate(request, current["data"])
            decision.update(view=self.kind, task=self.task, revision=current["revision"])
            if self.kind == "reflect-proposals":
                decision["snapshot"] = self.snapshot
            else:
                decision["round"] = current["data"]["round"]
            previous = self.decision(current)
            path = self.decision_path(current["revision"])
            if self.kind == "qa-results" and decision["action"] != "triage":
                return self.save_gallery_action(path, decision, previous)
            if self.kind == "review":
                decision["reviewed_source"] = current["data"]["reviewed_source"]
                if current["data"].get("mode") == "text-review":
                    decision["mode"] = "text-review"
                else:
                    decision["requirements_revision"] = current["data"]["requirements_revision"]
            if previous and previous != decision:
                raise ValueError("A decision already exists for this revision")
            if not previous:
                write_json(path, decision, self.root)
            return decision

    def apply_settings(self, request):
        if request.get("revision") != self.current()["revision"]:
            raise ValueError("Settings changed. Refresh the view.")
        phpstorm = request.get("phpstorm")
        if phpstorm not in (None, "connect", "disconnect"):
            raise ValueError("Unsupported PhpStorm action")
        settings_view.apply(self.root, request)
        if phpstorm:
            action = (dict(action="connect-phpstorm") if phpstorm == "connect" else
                      dict(action="set", key="phpstormMcp", value=False))
            return self.submit_settings(dict(action, revision=self.current()["revision"]))
        return self.current()

    def submit_settings(self, request):
        if request.get("action") == "apply":
            return self.apply_settings(request)
        if request.get("action") == "connect-phpstorm":
            migrate(self.root)
            ensure_excluded(self.root)
            with migration_lock(self.phpstorm_request.parent):
                current = self.current()
                if request.get("revision") != current["revision"]:
                    raise ValueError("Settings changed. Refresh the view.")
                if not current["data"]["phpstormMcp"] and not current["data"]["phpstormPending"]:
                    write_json(self.phpstorm_request, dict(view="settings", action="connect-phpstorm",
                                                          request_id=secrets.token_hex(16)), self.root)
            return self.current()
        current = self.current()
        if request.get("revision") != current["revision"]:
            raise ValueError("Settings changed. Refresh the view.")
        key = request.get("key")
        if request.get("action") != "set" or key not in settings_view.PREFERENCES:
            raise ValueError("Unsupported setting")
        value = request.get("value")
        if key == "phpstormMcp" and value is not False:
            raise ValueError("Use a connection request to enable PhpStorm from settings.")
        request_id = current["data"].get("phpstormRequestId") if key == "phpstormMcp" else None
        settings.store(key, value, self.root, phpstorm_request_id=request_id)
        return self.current()

    def save_gallery_action(self, path, decision, previous):
        additions = gallery_actions(decision)
        existing = {action["id"]: action for action in gallery_actions(previous or {})}
        for action in additions:
            if action["id"] in existing and existing[action["id"]] != action:
                raise ValueError("An action is already recorded for this scenario")
        combined = dict(existing)
        combined.update((action["id"], action) for action in additions)
        if combined != existing:
            record = {key: decision[key] for key in ("view", "task", "revision", "round")}
            write_json(path, dict(record, actions=list(combined.values())), self.root)
        return decision

    def validate(self, request, data):
        action = request.get("action")
        if self.kind == "requirements":
            criteria = indexed(data["criteria"], r"RC-\d{3,}")
            rows = indexed(request.get("rows"), r"RC-\d{3,}")
            additions = request.get("additions")
            if action != "decide" or not rows.keys() <= criteria.keys() or not isinstance(additions, list):
                raise ValueError("Choose current requirements or add requirements")
            choices = []
            for identifier, row in rows.items():
                choice = row.get("action")
                if choice not in {"accept", "reject", "edit"}:
                    raise ValueError("Choose accept, reject or edit for each selected requirement")
                reason = note(row.get("reason", ""))
                if choice != "reject" and reason:
                    raise ValueError("A reason applies only to a rejected requirement")
                item = dict(id=identifier, action=choice, reason=reason)
                if choice == "edit":
                    item.update(title=note(row.get("title"), True), expected=note(row.get("expected", "")))
                    if (item["title"], item["expected"]) == (criteria[identifier].get("title", "").strip(),
                                                             (criteria[identifier].get("expected") or "").strip()):
                        raise ValueError("Change the requirement text before sending an edit")
                choices.append(item)
            additions = [note(item, True) for item in additions]
            if not choices and not additions:
                raise ValueError("Choose or add at least one requirement")
            if not additions and all(row["action"] == "accept" for row in choices) and rows.keys() != criteria.keys():
                raise ValueError("Approve every requirement or request a change")
            return dict(action=action, rows=choices, additions=additions, requirements_revision=data["requirements_revision"])
        if self.kind == "qa-plan":
            decision = self.plan_decision(action, request, data)
            return dict(decision, qa_plan_revision=data["qa_plan_revision"],
                        requirements_revision=data["requirements_revision"])
        if self.kind == "qa-results":
            cases = indexed(data["scenarios"], r"QA-\d{3,}")
            if action == "triage":
                return self.qa_triage(request, cases)
            ids = request.get("selected")
            if action not in {"retest", "draft", "false-positive"} or not valid_ids(ids, cases) or not ids:
                raise ValueError("Select a result and a supported action")
            return dict(action=action, selected=ids, reason=note(request.get("reason", ""), action == "false-positive"))

        if self.kind == "reflect-proposals":
            return self.proposals_decision(action, request, data)

        findings = indexed(data["findings"], r"F-\d{3,}")
        rows = indexed(request.get("rows"), r"F-\d{3,}")
        if action != "triage" or not rows or not rows.keys() <= findings.keys():
            raise ValueError("Choose an action for one or more findings")
        if data.get("mode") == "text-review":
            if any(row.get("action") not in TEXT_REVIEW_ACTIONS for row in rows.values()):
                raise ValueError("Choose accept or reject for each selected text suggestion")
            return dict(action=action, rows=[dict(id=identifier, action=row["action"]) for identifier, row in rows.items()])
        decisions = []
        for identifier, row in rows.items():
            choice = row.get("action")
            if choice not in TRIAGE:
                raise ValueError("Unsupported review action")
            if choice == "fix" and not findings[identifier].get("fixable", True):
                raise ValueError(f"{identifier} is not available for a fix")
            decisions.append(dict(id=identifier, action=choice,
                                  reason=note(row.get("reason", ""), choice != "fix")))
            source = findings[identifier].get("source")
            if isinstance(source, str) and source:
                decisions[-1]["source"] = source
        return dict(action=action, rows=decisions)

    def qa_triage(self, request, cases):
        rows = indexed(request.get("rows"), r"QA-\d{3,}")

        if not rows or any(cases.get(key, {}).get("status") != "FAIL" for key in rows):
            raise ValueError("Choose an action for one or more failed scenarios")

        decisions = []

        for identifier, row in rows.items():
            choice = row.get("action")

            if choice not in QA_TRIAGE:
                raise ValueError("Unsupported QA action")

            required = choice in ("false-positive", "accept-risk")
            decisions.append(dict(id=identifier, action=choice, reason=note(row.get("reason", ""), required)))

        return dict(action="triage", rows=decisions)

    def proposals_decision(self, action, request, data):
        proposals = indexed(data["proposals"], r"P-\d{3,}")
        rows = indexed(request.get("rows"), r"P-\d{3,}")

        if action != "decide" or not rows.keys() <= proposals.keys():
            raise ValueError("Choose an action for current proposals")

        decided = []

        for identifier, row in rows.items():
            local, pr = row.get("local"), row.get("pr")

            if local not in ("project", "global", None) or type(pr) is not bool:
                raise ValueError("Unsupported proposal action")

            if local and proposals[identifier]["type"] == "ready-check-bug":
                raise ValueError(f"{identifier} can only be prepared as a PR")

            if local or pr:
                decided.append(dict(id=identifier, local=local, pr=pr))

        chosen = {row["id"] for row in decided}
        return dict(action=action, rows=decided, skipped=[key for key in proposals if key not in chosen])

    def plan_decision(self, action, request, data):
        cases = indexed(data["scenarios"], r"QA-\d{3,}")
        if action == "approve":
            selected, recordings = request.get("selected"), request.get("recordings")
            if not valid_ids(selected, cases) or not valid_ids(recordings, cases):
                raise ValueError("Scenario and recording selections must use current scenario IDs")
            required = {key for key, value in cases.items() if value["required"]}
            planned = {key for key in selected if cases[key].get("recording")}
            mandatory = {key for key in planned if cases[key].get("recording_required")}
            if not required <= set(selected) or not mandatory <= set(recordings) <= planned:
                raise ValueError("Select every required scenario and mandatory recording")
            decision = dict(action=action, selected=selected, recordings=recordings)
            if "declined_recordings" in request:
                declined = request["declined_recordings"]
                if not valid_ids(declined, planned - set(recordings)) or set(declined) != planned - set(recordings):
                    raise ValueError("Choose whether to record every selected scenario that proposes video")
                decision["declined_recordings"] = declined
            if "skip_reasons" in request:
                reasons = request["skip_reasons"]
                if not isinstance(reasons, dict) or not reasons.keys() <= cases.keys() - set(selected):
                    raise ValueError("Skip reasons must refer to skipped optional scenarios")
                decision["skip_reasons"] = {key: note(value, True) for key, value in reasons.items()}
            return decision
        if action == "revise":
            edits = request.get("edits", {})
            if not isinstance(edits, dict) or not edits.keys() <= cases.keys():
                raise ValueError("Edits must target current scenarios")
            revised = {key: note(value, True) for key, value in edits.items()}
            additions = note(request.get("additions", ""))
            charter = note(request["charter"]) if "charter" in request else None
            feedback = note(request["feedback"], True) if "feedback" in request else None
            if not revised and not additions and charter is None and feedback is None:
                raise ValueError("Enter at least one change")
            decision = dict(action=action, edits=revised, additions=additions, charter=charter)
            if feedback is not None:
                decision["feedback"] = feedback
            return decision
        if action == "cancel":
            return dict(action=action)
        raise ValueError("Choose a supported QA plan action")


def valid_ids(values, choices):
    return (isinstance(values, list) and all(isinstance(value, str) and value in choices for value in values)
            and len(values) == len(set(values)))


def gallery_actions(decision):
    if "actions" in decision:
        return decision["actions"]
    return [dict(id=f"{decision['action']}:{scenario}", action=decision["action"],
                 scenario=scenario, reason=decision.get("reason", ""))
            for scenario in decision.get("selected", [])]


def note(value, required=False):
    if not isinstance(value, str) or len(value) > 4_000 or required and not value.strip():
        raise ValueError("Enter a reason or note of up to 4,000 characters")
    return value.strip()
