import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

import project
import reports
import settings
import tasks
from qa_evidence import RECORDING, capture_attempt, recording_digest
from ui_state import View

KINDS = {"browser", "mobile", "desktop", "api", "cli", "ci"}
STATUSES = {"PASS", "FAIL", "INCOMPLETE", "NOT_RUN", "N/A"}
EXIT_CODES = {"PASS": 0, "FAIL": 1, "INCOMPLETE": 2}
WAIVED = {"false-positive", "accept-risk", "out-of-scope"}
PLAN = re.compile(r"qa-plan-round-(\d+)-rev-(\d+)\.md")
PLAN_MODE = re.compile(r"^<!-- QA mode: ([^\r\n]*?) -->[ \t]*\r?$", re.MULTILINE)


def has_text(value):
    return isinstance(value, str) and bool(value.strip())


def ids(values, prefix):
    if not isinstance(values, list) or any(
        not isinstance(value, str) or not re.fullmatch(prefix + r"-\d{3,}", value) for value in values
    ):
        raise ValueError(f"Expected an array of {prefix} IDs")
    if len(set(values)) != len(values):
        raise ValueError(f"Duplicate {prefix} ID")
    return set(values)


def by_id(items):
    if not isinstance(items, list) or any(not isinstance(item, dict) for item in items):
        raise ValueError("Expected an array of scenario or result objects")
    ids([item.get("id") for item in items], "QA")
    return {item["id"]: item for item in items}


def matching_recording(report, case, round_number, result):
    reference, attempt, outcome = result.get("recording"), result.get("attempt"), result.get("status")
    source_round = result.get("recorded_round", round_number)
    if (not has_text(reference) or type(attempt) is not int or attempt < 1 or outcome not in {"PASS", "FAIL"}
            or type(round_number) is not int or type(source_round) is not int or not 1 <= source_round <= round_number):
        return False
    if source_round < round_number and (outcome != "PASS" or not has_text(result.get("carry_over_reason"))):
        return False
    directory = f"evidence/round-{source_round}"
    prefix = directory + "/"
    selector = reference.removeprefix(prefix)
    if selector == reference or capture_attempt(case, selector) != attempt:
        return False
    clip = report / reference
    journal = report / directory / f"{case}-steps.md"
    try:
        if clip.resolve() != clip or journal.resolve() != journal or not journal.is_file():
            return False
        records = [entry for entry in RECORDING.finditer(journal.read_text(encoding="utf-8"))
                   if entry["attempt"] == str(attempt)]
        if {entry["outcome"] for entry in records} != {outcome}:
            return False
        digests = {entry["digest"] for entry in records if entry["video"] == selector}
        return bool(digests) and clip.is_file() and clip.stat().st_size > 0 and digests == {recording_digest(clip)}
    except (OSError, RuntimeError, ValueError):
        return False


def evidence_list(value):
    items = value if isinstance(value, list) else [value]

    return items if items and all(map(has_text, items)) else None


def file_stat(report, name):
    try:
        if Path(name).is_absolute():
            return None

        path = (report / name).resolve()
        stat = path.stat()

        if not path.is_relative_to(report.resolve()) or not path.is_file() or stat.st_size <= 0:
            return None

        return stat
    except (OSError, RuntimeError, ValueError):
        return None


def answers(record, answer):
    prompt = record.get("prompt")

    if not isinstance(prompt, str):
        return False

    return prompt.strip() == answer or any(line.strip() == f"A: {answer}" for line in prompt.splitlines())


def newer_revision(plan):
    match = PLAN.fullmatch(plan.name)

    if not match:
        return "The approved plan needs the qa-plan-round-<N>-rev-<R>.md name"

    try:
        for path in plan.parent.glob(f"qa-plan-round-{match[1]}-rev-*.md"):
            other = PLAN.fullmatch(path.name)

            if other and int(other[2]) > int(match[2]):
                return f"A newer plan revision exists: {path.name}"
    except OSError:
        return "Plan revisions are unreadable"

    return None


def task_records(report):
    try:
        top = project.toplevel(report)

        if not top:
            return "Not inside a Git project"

        if not settings.load(top)["captureTasks"]:
            return "Task capture is off"

        found = tasks.recent(top, reports.branch_name(top) or "no-branch", limit=1000)

        return found or "No task records for the branch"
    except (OSError, RuntimeError, ValueError, KeyError):
        return "Task records are unreadable"


def plan_mode_matches(path, mode):
    modes = PLAN_MODE.findall(path.read_text(encoding="utf-8-sig"))
    return (modes or ["full"]) == [mode]


def approval_check(report, approval, mode):
    plan = approval.get("plan") if isinstance(approval, dict) else None
    answer = approval.get("answer") if isinstance(approval, dict) else None
    stat = file_stat(report, plan) if has_text(plan) else None
    if stat and not plan_mode_matches(report / plan, mode):
        return "UNVERIFIED", "The QA mode must match the approved plan", None
    found = task_records(report)
    if isinstance(found, str) and mode == "full":
        return "SKIPPED", found, None

    if not has_text(plan) or not has_text(answer):
        return "UNVERIFIED", "The approval needs a plan file and the user's answer", None

    if not stat:
        return "UNVERIFIED", "The approved plan is not a non-empty file inside the report folder", None

    newer = newer_revision(report / plan)

    if newer:
        return "UNVERIFIED", newer, None
    if isinstance(found, str):
        return "SKIPPED", found, None

    answer, planned, times = answer.strip(), int(stat.st_mtime), []

    for record in found:
        try:
            # Records without an offset predate the offset format and are local time.
            moment = datetime.fromisoformat(record["ts"]).timestamp()

            if answers(record, answer) and moment >= planned:
                times.append(moment)
        except (KeyError, TypeError, ValueError, OverflowError, OSError):
            continue

    if not times:
        return "UNVERIFIED", "No recorded answer matches the approval after the plan was written", None

    return "VERIFIED", None, min(times)


def widget_approval_check(report, approval, round_number, mode, scenarios, results):
    try:
        revision = approval["decision_revision"]
        if not isinstance(revision, str) or not re.fullmatch(r"[a-f0-9]{64}", revision):
            raise ValueError("An approval from the widget needs its saved decision revision")
        view = View(report, report.name, "qa-plan")
        if view.directory != report:
            raise ValueError("The QA plan belongs to a different task directory")
        current = view.current(revision)
        data = current["data"]
        if data.get("qa_mode", "full") != mode:
            raise ValueError("The QA mode must match the approved plan")
        if type(round_number) is not int or round_number < data["round"]:
            raise ValueError("The saved QA plan approval belongs to a later round")
        name = f"qa-plan-round-{data['round']}-rev-{data['qa_plan_revision']}.md"
        plan = file_stat(report, name)
        saved = view.decision(current)
        proof = file_stat(report, view.decision_path(revision).name)
        if (approval.get("plan") != name or not plan or not saved or saved["action"] != "approve"
                or "declined_recordings" not in saved or not proof or proof.st_mtime < plan.st_mtime):
            raise ValueError("No matching approval from the widget exists for this plan")
        if not plan_mode_matches(report / name, mode):
            raise ValueError("The QA mode must match the approved Markdown plan")
        newer = newer_revision(report / name)
        if newer:
            raise ValueError(newer)
        planned = by_id(data["scenarios"])
        required = {key for key, row in planned.items() if row["required"]}
        if not required <= scenarios.keys() <= planned.keys():
            raise ValueError("QA gate scenarios must match the approved plan")
        for key, row in scenarios.items():
            if any(row.get(field, False) != planned[key].get(field, False) for field in ("required", "recording_required")):
                raise ValueError(f"{key} does not match the approved requirements for this scenario")
        if any(result.get("status") != "NOT_RUN" for key, result in results.items() if key not in saved["selected"]):
            raise ValueError("Unselected scenarios must remain NOT_RUN")
        return "VERIFIED", None, int(proof.st_mtime)
    except (OSError, ValueError, TypeError, KeyError) as error:
        return "UNVERIFIED", str(error), None


def waived_cases(report):
    try:
        rows = json.loads((report / "summary.json").read_text(encoding="utf-8")).get("dispositions", [])
    except (OSError, ValueError, AttributeError):
        return set()
    return {(row.get("id"), row.get("round")) for row in rows if isinstance(row, dict) and row.get("action") in WAIVED}


def evidence_problems(report, items, approved, carried):
    missing, early = False, False

    for name in items:
        stat = file_stat(report, name)

        if not stat:
            missing = True
        elif approved and not carried and int(stat.st_mtime) < approved:
            early = True

    return missing, early


def gate(data, report):
    if not isinstance(data, dict) or type(data.get("schema_version")) is not int or data["schema_version"] != 1:
        raise ValueError("Expected a QA gate object with schema_version 1")
    mode = data.get("qa_mode", "full")
    if mode not in ("full", "smoke"):
        raise ValueError("QA mode must be full or smoke")
    requirements = ids(data.get("requirements"), "RC")
    scenarios = by_id(data.get("scenarios"))
    results = by_id(data.get("results"))
    if not requirements or not scenarios:
        raise ValueError("A QA plan needs current requirements and scenarios")
    if mode == "smoke" and (len(scenarios) > 3 or any(row.get("required") is not True for row in scenarios.values())):
        raise ValueError("Smoke QA needs one to three required scenarios")
    if results.keys() - scenarios.keys():
        raise ValueError("Results must refer to scenarios in the approved plan")

    verified = data.get("verified_requirements", {})
    if not isinstance(verified, dict) or verified.keys() - requirements or not all(map(has_text, verified.values())):
        raise ValueError("Existing verification needs a current requirement ID and evidence reference")

    covered = set(verified)
    round_number = data.get("round")
    waived, waived_links, skipped_links, other_links = waived_cases(report), set(), set(), set()
    failures, pending, missing_recordings, cases = [], [], [], []
    missing_evidence, early_evidence = [], []
    proposed_approval = data.get("approval")
    if isinstance(proposed_approval, dict) and "decision_revision" in proposed_approval:
        approval, approval_reason, approved = widget_approval_check(report, proposed_approval, round_number, mode, scenarios, results)
    else:
        approval, approval_reason, approved = approval_check(report, proposed_approval, mode)

    for case_id, scenario in scenarios.items():
        kind, required = scenario.get("kind"), scenario.get("required")
        if not isinstance(kind, str) or kind not in KINDS or type(required) is not bool:
            raise ValueError(f"{case_id} needs a supported kind and a boolean required field")
        recording_required = scenario.get("recording_required", False)
        if type(recording_required) is not bool or recording_required and not required:
            raise ValueError(f"{case_id} needs a boolean recording_required field, true only for required cases")
        links = ids(scenario.get("requirements"), "RC")
        if links - requirements:
            raise ValueError(f"{case_id} refers to a requirement outside the current plan")

        result = results.get(case_id, {"status": "NOT_RUN"})
        status = result.get("status")
        if not isinstance(status, str) or status not in STATUSES:
            raise ValueError(f"{case_id} has an invalid result status")
        items = evidence_list(result.get("evidence"))

        if status in {"PASS", "FAIL"} and not items:
            raise ValueError(f"{case_id} needs an evidence reference for {status}")
        if status in {"INCOMPLETE", "N/A"} and not has_text(result.get("reason")):
            raise ValueError(f"{case_id} needs a reason for {status}")

        if status in {"PASS", "FAIL"}:
            recorded = result.get("recorded_round")
            carried = type(recorded) is int and type(round_number) is int and recorded < round_number
            missing, early = evidence_problems(report, items, approved, carried)

            if missing:
                missing_evidence.append(case_id)

            if early:
                early_evidence.append(case_id)

            if (missing or early) and status == "PASS":
                status = "INCOMPLETE"

        if recording_required and not matching_recording(report, case_id, round_number, result):
            missing_recordings.append(case_id)
            if status in {"PASS", "N/A"}:
                status = "INCOMPLETE"

        decided = status == "FAIL" and (case_id, result.get("recorded_round", round_number)) in waived

        if decided:
            waived_links.update(links)
        elif status == "NOT_RUN" and not required:
            skipped_links.update(links)
        elif status != "PASS":
            other_links.update(links)

        if status == "PASS":
            covered.update(links)
        elif decided:
            pass
        elif required and status == "FAIL":
            failures.append(case_id)
        elif required and (status in {"INCOMPLETE", "NOT_RUN"} or mode == "smoke"):
            pending.append(case_id)
        case = dict(id=case_id, kind=kind, required=required, status=status)
        cases.append(dict(case, waived=True) if decided else case)

    # An RC whose only scenarios the user skipped or waived is a user decision, not a gap.
    uncovered = sorted(requirements - covered - ((waived_links | skipped_links) - other_links))
    if failures:
        status = "FAIL"
    elif pending or (mode == "full" and uncovered):
        status = "INCOMPLETE"
    else:
        status = "PASS"

    if approval == "UNVERIFIED" and status == "PASS":
        status = "INCOMPLETE"

    output = dict(qa_mode=mode, status=status, can_proceed=status == "PASS",
                  failed_required=failures, pending_required=pending,
                  uncovered_requirements=uncovered, missing_required_recordings=missing_recordings,
                  missing_evidence=missing_evidence, evidence_before_approval=early_evidence,
                  approval_check=approval, scenarios=cases)

    if approval_reason:
        output["approval_reason"] = approval_reason

    return output


def main():
    parser = argparse.ArgumentParser(description="Evaluate QA coverage from the approved plan and current evidence.")
    parser.add_argument("--input", type=Path, required=True)
    args = parser.parse_args()
    output = dict(schema_version=1, action="qa-gate", status="INCOMPLETE", can_proceed=False)
    try:
        path = args.input.resolve()
        output.update(gate(json.loads(path.read_text(encoding="utf-8-sig")), path.parent))
    except (OSError, ValueError) as error:
        output["reason"] = str(error)
    print(json.dumps(output, indent=2))
    return EXIT_CODES[output["status"]]
