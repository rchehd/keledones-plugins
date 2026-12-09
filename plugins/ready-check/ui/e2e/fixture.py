import importlib.util
import json
import os
import shutil
import subprocess
import sys
import zlib
from pathlib import Path

plugin = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(plugin / "scripts"))
from project import BASE, ensure_excluded, write_json
from reflect_collect import collect, snapshot_data, snapshot_path
import rules
import settings
from reports import prepare
from ui_state import View, reviewed_source

DRUSH_LOG = """$ ddev drush deploy
 [notice] Command: ddev drush deploy
 [success] Database updates complete.
 [notice] Update started: webform_integrations_update_9301
 [error]  TypeError: Drupal\\webform\\Entity\\Webform::setSettings(): Argument #1 ($settings)
          must be of type array, null given, called in
          /var/www/html/web/modules/custom/webform_integrations/webform_integrations.install on line 42
 [notice] Update failed: webform_integrations_update_9301
array(3) {
  ["states_empty_choices"]=> NULL
  ["handler"]=> string(11) "remote_post"
  ["enabled"]=> bool(false)
}
 [error]  Update aborted by: webform_integrations_update_9301
"""


SNIPPET = """@@ -38,8 +38,9 @@ function webform_integrations_update_9301() {
   $webform = Webform::load($id);
-  $settings = $webform->getSettings();
-  $webform->setSettings($settings);
+  $settings = $webform->getSettings() ?: [];
+  $settings += ['states_empty_choices' => FALSE];
+  $webform->setSettings($settings);
   $webform->save();
 }
"""


def png(path, color):
    def chunk(tag, body):
        data = tag + body
        return len(body).to_bytes(4) + data + zlib.crc32(data).to_bytes(4)

    width = height = 240
    raw = b"".join(b"\0" + bytes(color) * width for _ in range(height))
    header = width.to_bytes(4) + height.to_bytes(4) + b"\x08\x02\0\0\0"
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
                     + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def clip(path):
    source = "testsrc=size=320x180:rate=10:duration=4"
    command = ["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", source,
               "-c:v", "libvpx-vp9", "-b:v", "200k", str(path)]
    try:
        subprocess.run(command, check=True, capture_output=True)
    except (OSError, subprocess.CalledProcessError):
        return False
    return True


def views(project, task, evidence, recorded):
    artifacts = [dict(path="evidence/console.log", title="Вивід ddev drush deploy"),
                 dict(path="evidence/before.png", title="Форма до правки", comparison=dict(id="C-1", side="before")),
                 dict(path="evidence/after.png", title="Форма після правки", comparison=dict(id="C-1", side="after"))]

    if recorded:
        artifacts.append(dict(path="evidence/clip.webm", title="Запис проходження сценарію"))

    return {
        "requirements": dict(round=1, requirements_revision=1, locale="uk", criteria=[
            dict(id="RC-001", title="Зберегти запис форми", clarity="DEFINED",
                 expected="Після надсилання форми запис видно у списку з поточною датою.",
                 context="Форма зворотного зв'язку на сторінці контактів.",
                 source="Опис задачі", verification="Браузерна перевірка"),
            dict(id="RC-002", title="Показати помилку валідації", clarity="DEFINED",
                 expected="Порожнє обов'язкове поле підсвічується, запис не створюється.",
                 verification="Браузерна перевірка"),
            dict(id="RC-003", title="Узгодити текст листа підтвердження", clarity="DRAFT",
                 context="Замовник ще не підтвердив формулювання.")]),
        "qa-plan": dict(round=1, requirements_revision=1, qa_plan_revision=1, locale="uk", scenarios=[
            dict(id="QA-001", title="Підготувати локальний сайт до перевірки форм", required=True,
                 expected="ddev drush deploy завершується без помилок, модуль webform_integrations увімкнений.",
                 why="Без розгорнутого оновлення решта сценаріїв не відтворює реальну поведінку.",
                 steps=["ddev drush deploy", "ddev drush pm:list --filter=webform_integrations"],
                 environment="ddev, локальний сайт", requirements=["RC-001"]),
            dict(id="QA-002", title="Надіслати форму з коректними даними", required=True,
                 expected="Запис з'являється у списку, користувач бачить повідомлення про успіх.",
                 recording="Записати проходження форми", recording_required=True, requirements=["RC-001"]),
            dict(id="QA-003", title="Надіслати форму з порожнім обов'язковим полем", required=False,
                 expected="Форма показує помилку валідації і не створює запис.", requirements=["RC-002"])]),
        "review": dict(round=1, requirements_revision=1, locale="uk", reviewed_source=reviewed_source(project),
                       status="FAIL", stats=dict(files_reviewed=7, additions=46, deletions=3),
                       checks=[dict(name="doctor", status="PASS"), dict(name="ruff", status="FAIL"),
                               dict(name="migrations", status="FAIL"), dict(name="bandit", status="NOT_RUN")],
                       findings=[
            dict(id="F-001", title="Оновлення падає на порожніх налаштуваннях форми", blocking=True, fixable=True,
                 file="web/modules/custom/webform_integrations/webform_integrations.install", line=42,
                 condition="Коли у форми ще немає ключа states_empty_choices.",
                 consequence="ddev drush deploy зупиняється, оновлення не застосовується.",
                 expected="Відсутні налаштування підставляються порожнім масивом.",
                 evidence="setSettings() отримує NULL замість масиву.", snippet=SNIPPET),
            dict(id="F-002", title="Повідомлення про помилку не перекладене", blocking=False, fixable=True,
                 file="web/modules/custom/webform_integrations/src/Form/SettingsForm.php", line=118,
                 consequence="Україномовний користувач бачить англійський текст."),
            dict(id="F-003", title="Немає тесту на порожні налаштування", blocking=False, fixable=False,
                 file="web/modules/custom/webform_integrations/tests/src/Kernel/UpdateTest.php", line=1,
                 consequence="Регресія повернеться непоміченою.")]),
        "qa-results": dict(round=1, locale="uk", scenarios=[
            dict(id="QA-001", title="Підготувати локальний сайт до перевірки форм", status="FAIL", elapsed=42,
                 expected="ddev drush deploy завершується без помилок.",
                 actual="Оновлення webform_integrations_update_9301 впало на TypeError.",
                 impact="Решту сценаріїв не можна виконати на цьому середовищі.",
                 artifacts=artifacts),
            dict(id="QA-002", title="Надіслати форму з коректними даними", status="BLOCKED", elapsed=0,
                 expected="Запис з'являється у списку.", actual="Не виконувався: середовище не готове."),
            dict(id="QA-003", title="Надіслати форму з порожнім обов'язковим полем", status="PASS", elapsed=18,
                 expected="Форма показує помилку валідації.", actual="Помилка показана, запис не створено.")]),
    }


def proposals(snapshot):
    return dict(snapshot=snapshot, locale="uk", title="Пропозиції покращень", proposals=[
        dict(id="P-001", type="review-item", title="Перевіряти значення налаштувань у hook_update_N",
             case="F-001 повторилася у двох задачах поспіль.", evidence="Звіти 2026-11-28 і 2026-12-02",
             target="Чеклист рев'ю", text="Переконайся, що hook_update_N не покладається на наявність ключа."),
        dict(id="P-002", type="qa-item", title="Запускати ddev drush deploy перед браузерними сценаріями",
             case="QA-001 блокував решту сценаріїв.", target="Чеклист QA"),
        dict(id="P-003", type="rule", title="Повідомлення для користувача завжди через t()",
             case="F-002 трапилася втретє."),
    ])


def simulations(directory, task, comments_task, snapshot):
    overview = dict(project=str(directory), snapshot=snapshot, locale="uk")
    entries = {
        "show_requirements": ("Покажи вимоги", dict(project=str(directory), task=task)),
        "show_qa_plan": ("Покажи план QA", dict(project=str(directory), task=task)),
        "show_review_report": ("Покажи рев'ю", dict(project=str(directory), task=task)),
        "show_review_report-comments-only": ("Покажи рев'ю тільки з коментарями",
                                             dict(project=str(directory), task=comments_task)),
        "show_qa_report": ("Покажи результати QA", dict(project=str(directory), task=task)),
        "show_reflect_report": ("Покажи статистику Ready Check", overview),
        "show_reflect_proposals": ("Покажи пропозиції покращень",
                                   dict(project=str(directory), snapshot=snapshot)),
        "show_settings": ("Покажи налаштування Ready Check", dict(project=str(directory), locale="uk")),
    }
    target = directory / BASE / "simulations"
    target.mkdir(parents=True, exist_ok=True)
    for name, (message, arguments) in entries.items():
        payload = dict(tool=name.split("-")[0], userMessage=message, toolInput=arguments)
        (target / f"{name}.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return target


def server():
    spec = importlib.util.spec_from_file_location("ui_mcp", plugin / "scripts" / "ui-mcp.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def submitted(show, submit, arguments, field, value):
    opened = show(arguments)
    request = {"handle": opened["structuredContent"]["handle"], field: value}
    submit(request)
    return request, show(arguments)


def helper_simulations(target, project, task, decided, snapshot):
    # Embedded media keeps the in-process server from starting a local report server.
    os.environ["SSH_CONNECTION"] = "fixture"
    mcp = server()
    reports = mcp.ReportServer()
    arguments = dict(project=str(project), task=decided)
    entries = {
        "submit_requirements_decision": submitted(reports.show_requirements, reports.submit_requirements, arguments,
                                                  "decision", dict(action="decide", additions=[], rows=[
            dict(id="RC-001", action="accept"), dict(id="RC-002", action="accept"),
            dict(id="RC-003", action="reject", reason="Чекаємо формулювання від замовника.")])),
        "submit_qa_plan_decision": submitted(reports.show_plan, reports.submit_plan, arguments, "decision", dict(
            action="approve", selected=["QA-001", "QA-002", "QA-003"], recordings=["QA-002"],
            declined_recordings=[], skip_reasons={})),
        "submit_review_decisions": submitted(reports.show_review, reports.submit_review, arguments, "rows", [
            dict(id="F-001", action="fix"), dict(id="F-002", action="fix"),
            dict(id="F-003", action="accept-risk", reason="Тест додамо окремою задачею.")]),
        "submit_qa_decisions": submitted(reports.show, reports.submit_qa, arguments, "rows", [
            dict(id="QA-001", action="fix")]),
        "submit_reflect_proposals": submitted(reports.show_proposals, reports.submit_proposals,
                                              dict(project=str(project), snapshot=snapshot), "rows", [
            dict(id="P-001", local="project", pr=False), dict(id="P-002", local=None, pr=True),
            dict(id="P-003", local="global", pr=False)]),
    }
    for name, (request, shown) in entries.items():
        payload = dict(tool=name, userMessage="Стан віджета після збереження рішення", toolInput=request,
                       toolResult=shown)
        (target / f"{name}.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    shown = reports.show(dict(project=str(project), task=task))
    report = shown["structuredContent"]
    report.pop("embeddedMedia", None)
    view = View(project, task, "qa-results")
    assets = [asset["path"] for case in report["data"]["scenarios"] for asset in case.get("artifacts", [])]
    media = [dict(when=dict(path=name), result=mcp.result("QA evidence loaded.", reports.media(report["handle"], name)))
             for name in assets if not name.endswith(".log")]
    links = [dict(when=dict(path=name), result=mcp.result("Download", dict(url=view.artifact_path(name).as_uri())))
             for name in assets]
    for name, mocks, message in (("read_qa_media", media, "Результати QA: докази через read_qa_media"),
                                 ("get_qa_report_link", links, "Результати QA: завантаження через get_qa_report_link")):
        payload = dict(tool=name, userMessage=message, toolInput=dict(handle=report["handle"], path=assets[0]),
                       toolResult=shown, serverTools={name: mocks})
        (target / f"{name}.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def seed_task(project, name, evidence=None, qa_mode=None):
    task = prepare(project, name)
    folder = Path(task["directory"])
    (folder / "report.md").write_text("# Report\n\nRound: 1\nVerdict: BLOCKED\n"
                                      "Requirements revision: 1\nQA plan revision: 1\n", encoding="utf-8")
    marker = f"\n<!-- QA mode: {qa_mode} -->\n" if qa_mode else ""
    (folder / "qa-plan-round-1-rev-1.md").write_text("# Plan\n" + marker, encoding="utf-8")
    if evidence:
        shutil.copytree(evidence, folder / "evidence")
    else:
        evidence = folder / "evidence"
        evidence.mkdir(exist_ok=True)
        (evidence / "console.log").write_text(DRUSH_LOG, encoding="utf-8")
        png(evidence / "before.png", (214, 88, 88))
        png(evidence / "after.png", (88, 168, 120))
        clip(evidence / "clip.webm")
    recorded = (folder / "evidence" / "clip.webm").is_file()
    for kind, data in views(project, task["task_id"], folder / "evidence", recorded).items():
        if kind == "qa-plan" and qa_mode:
            data["qa_mode"] = qa_mode
            if qa_mode == "smoke":
                data["scenarios"] = [scenario for scenario in data["scenarios"] if scenario["required"]]
        path = folder / f"{kind}.json"
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        View(project, task["task_id"], kind).prepare(path.name)
    return task, folder / "evidence"


def seed_snapshot(project, snapshot, digest):
    snapshot_path(project, snapshot).parent.mkdir(parents=True, exist_ok=True)
    write_json(snapshot_path(project, snapshot), snapshot_data(digest, None, "uk"), project)
    proposals_file = snapshot_path(project, snapshot).parent / "proposals.json"
    proposals_file.write_text(json.dumps(proposals(snapshot), ensure_ascii=False), encoding="utf-8")
    View(project, None, "reflect-proposals", snapshot=snapshot).prepare(proposals_file.name)


project = Path(sys.argv[1]).resolve()
subprocess.run(["git", "init", "-q", "-b", "main"], cwd=project, check=True)
task, evidence = seed_task(project, "widget test")

comments = prepare(project, "widget test comments only")
comments_folder = Path(comments["directory"])
(comments_folder / "report.md").write_text("# Report\n\nRound: 1\nVerdict: BLOCKED\n"
                                           "Requirements revision: 1\n", encoding="utf-8")
review_only = dict(views(project, comments["task_id"], evidence, False)["review"], mode="comments-only",
                   verdict="Повертаю на доопрацювання",
                   results="**Виправити**\n\n1. **Оновлення падає на порожніх налаштуваннях (блокує).** Додати перевірку.")
(comments_folder / "review.json").write_text(json.dumps(review_only, ensure_ascii=False), encoding="utf-8")
View(project, comments["task_id"], "review").prepare("review.json")

text_review = prepare(project, "widget test text review")
text_review_folder = Path(text_review["directory"])
(text_review_folder / "report.md").write_text("# Text review\n\nRound: 1\n", encoding="utf-8")
proposed_edits = dict(round=1, mode="text-review", locale="uk", reviewed_source=reviewed_source(project), findings=[
    dict(id="F-001", title="Скоротити інструкцію", before="Для початку вам необхідно відкрити меню.",
         after="Відкрийте меню."),
    dict(id="F-002", title="Прибрати повтор", before="Потім повторіть цю операцію.", after=""),
])
(text_review_folder / "review.json").write_text(json.dumps(proposed_edits, ensure_ascii=False), encoding="utf-8")
View(project, text_review["task_id"], "review").prepare("review.json")

snapshot = "0" * 32
digest = collect(project, 10)
ensure_excluded(project)
seed_snapshot(project, snapshot, digest)
decided, _ = seed_task(project, "widget test decided", evidence)
seed_snapshot(project, "1" * 32, digest)
submit_task, _ = seed_task(project, "widget test submit", evidence, qa_mode="smoke")
seed_snapshot(project, "2" * 32, digest)

template = project / BASE / "templates/commit.txt"
template.parent.mkdir(exist_ok=True)
template.write_text("<Subject>\n", encoding="utf-8")
settings.store("browser", "background", project)
settings.store("commitTemplate", (BASE / "templates/commit.txt").as_posix(), project)
settings.store("profiles", [dict(profile="drupal", runner="ddev", application=".")], project)
rules.add("Кожен update hook має тест на порожні налаштування", project, must=True)
rules.add("Тексти інтерфейсу проходять через t()", project)

target = simulations(project, task["task_id"], comments["task_id"], snapshot)
helper_simulations(target, project, task["task_id"], decided["task_id"], "1" * 32)

print(json.dumps(dict(project=str(project), task=task["task_id"], comments_task=comments["task_id"],
                      text_review_task=text_review["task_id"],
                      decided_task=decided["task_id"], submit_task=submit_task["task_id"], snapshot=snapshot,
                      decided_snapshot="1" * 32, submit_snapshot="2" * 32, locale="uk", simulations=str(target)),
                 ensure_ascii=False))
