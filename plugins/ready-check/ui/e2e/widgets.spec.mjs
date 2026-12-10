import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { execFileSync, spawnSync } from "node:child_process";
import { test, expect } from "sunpeak/test";

let directory;
let fixture;
test.beforeAll(() => {
  directory = mkdtempSync(join(tmpdir(), "ready-widget-e2e-"));
  fixture = JSON.parse(execFileSync("python3", ["-B", "e2e/fixture.py", directory], { encoding: "utf8" }));
});
test.afterAll(() => rmSync(directory, { recursive: true, force: true }));

const forTask = (id) => ({ project: fixture.project, task: id ?? fixture.task });
const forSnapshot = (locale) => locale
  ? { project: fixture.project, snapshot: fixture.snapshot, locale: fixture.locale }
  : { project: fixture.project, snapshot: fixture.snapshot };

test("registered requirements and plan render actual criteria", { tag: "@smoke" }, async ({ inspector, mcp }) => {
  const tools = await mcp.listTools();
  expect(tools.find((tool) => tool.name === "show_requirements")._meta.ui.resourceUri).toContain("requirements");
  const requirements = await inspector.renderTool("show_requirements", forTask());
  expect(requirements.source).toBe("server");
  await expect(requirements.app().getByText("Зберегти запис форми")).toBeVisible();
  await requirements.app().locator("wa-details").evaluateAll((els) => els.forEach((e) => { e.open = true; }));
  await expect(requirements.app().getByRole("radio", { name: "Погодити", exact: true }).first()).toBeVisible();
  const plan = await inspector.renderTool("show_qa_plan", forTask());
  await expect(plan.app().getByText("Підготувати локальний сайт до перевірки форм")).toBeVisible();
  const mode = plan.app().locator(".qa-plan-fact").filter({ hasText: "Режим QA" });
  await expect(mode.getByText("Full", { exact: true })).toBeVisible();
  await expect(plan.app().getByText("Записати проходження форми")).toBeVisible();
});

test("review and QA results render current content", { tag: "@smoke" }, async ({ inspector }) => {
  const review = await inspector.renderTool("show_review_report", forTask());
  await expect(review.app().getByText("Оновлення падає на порожніх налаштуваннях форми")).toBeVisible();
  await expect(review.app().getByText("Виправити вибране")).toBeVisible();
  const qa = await inspector.renderTool("show_qa_report", forTask());
  await expect(qa.app().getByText("Очікуваний результат", { exact: true }).first()).toBeVisible();
  await expect(qa.app().getByText("Фактичний результат", { exact: true }).first()).toBeVisible();
  await qa.app().locator("wa-details").evaluateAll((items) => items.forEach((item) => { item.open = true; }));
  await expect(qa.app().locator(".qa-media-tools > .copy-control").first()).toBeAttached();
});

const UI = { extensions: { "io.modelcontextprotocol/ui": { mimeTypes: ["text/html;profile=mcp-app"] } } };
const config = (...args) => execFileSync("python3", ["-B", "../scripts/ready-check.py", "config", ...args,
  "--project", fixture.project], { encoding: "utf8" });

// Talks to a fresh ui-mcp outside the inspector, which always declares widget support.
function rpc(capabilities, settings, calls) {
  const root = join(directory, `rpc-${Math.random().toString(36).slice(2)}`);
  mkdirSync(join(root, "data"), { recursive: true });
  if (settings) writeFileSync(join(root, "data", "settings.json"), JSON.stringify(settings));
  const env = Object.fromEntries(Object.entries(process.env)
    .filter(([key]) => !key.startsWith("READY_CHECK_") && !key.startsWith("CLAUDE_PLUGIN_OPTION_")));
  const messages = [{ method: "initialize", params: { protocolVersion: "2025-11-25", capabilities } }, ...calls]
    .map((call, id) => JSON.stringify({ jsonrpc: "2.0", id, ...call })).join("\n");
  const server = spawnSync("python3", ["-B", join(import.meta.dirname, "../../scripts/ready-check.py"), "ui-mcp"],
    { cwd: root, env: { ...env, READY_CHECK_DATA_DIR: join(root, "data") }, input: `${messages}\n`, encoding: "utf8" });
  return server.stdout.trim().split("\n").map((line) => JSON.parse(line).result).slice(1);
}

test("widgets setting off keeps the result in chat", { tag: "@smoke" }, async ({ mcp }) => {
  config("set", "widgets", "off");
  try {
    const shown = await mcp.callTool("show_qa_plan", forTask());
    expect(shown.content[0].text).toContain("No widget was shown: the widgets setting is off");
    expect(shown.structuredContent.widget).toBe(false);
  } finally {
    config("unset", "widgets");
  }
});

test("clients without widget support get text-only tools", { tag: "@smoke" }, () => {
  const [listed, shown] = rpc({}, null, [{ method: "tools/list" },
    { method: "tools/call", params: { name: "show_qa_plan", arguments: forTask() } }]);
  expect(listed.tools.map((tool) => tool.name)).toEqual(["show_qa_report", "show_review_report", "show_qa_plan",
    "show_requirements", "show_reflect_report", "show_reflect_proposals", "show_settings"]);
  expect(listed.tools.filter((tool) => tool._meta)).toHaveLength(0);
  expect(shown.content[0].text).toContain("this client does not declare MCP Apps support");
});

test("widgets off in user settings hides widgets from a widget client", { tag: "@smoke" }, () => {
  const [hidden] = rpc(UI, { widgets: "off" }, [{ method: "tools/list" }]);
  expect(hidden.tools.filter((tool) => tool._meta)).toHaveLength(0);
  const [shown] = rpc(UI, null, [{ method: "tools/list" }]);
  expect(shown.tools.find((tool) => tool.name === "show_qa_plan")._meta.ui.resourceUri).toContain("qa-plan");
  expect(shown.tools.some((tool) => tool.name === "submit_qa_plan_decision")).toBe(true);
});

test("QA evidence exposes the captured console output", async ({ inspector }) => {
  const qa = await inspector.renderTool("show_qa_report", forTask());
  await expect(qa.app().getByText("Вивід ddev drush deploy")).toBeVisible();
  await expect(qa.app().getByText("webform_integrations_update_9301").first()).toBeVisible();
});

test("reflect overview and proposals render without a task", { tag: "@smoke" }, async ({ inspector }) => {
  const overview = await inspector.renderTool("show_reflect_report", forSnapshot(true));
  await expect(overview.app().getByText("Статистика Ready Check")).toBeVisible();
  const proposals = await inspector.renderTool("show_reflect_proposals", forSnapshot(false));
  await expect(proposals.app().getByText("Перевіряти значення налаштувань у hook_update_N")).toBeVisible();
});

test("comments only review hides the fix controls", async ({ inspector }) => {
  const review = await inspector.renderTool("show_review_report", forTask(fixture.comments_task));
  await expect(review.app().getByText("Оновлення падає на порожніх налаштуваннях форми")).toBeVisible();
  await expect(review.app().getByText("Виправити вибране")).toHaveCount(0);
  await expect(review.app().getByText("Повертаю на доопрацювання")).toBeVisible();
  await expect(review.app().getByRole("heading", { name: "Результати рев'ю" })).toBeVisible();
  await expect(review.app().locator(".review-results-text")).toContainText("Додати перевірку");
  const copy = review.app().locator("wa-button.review-results-copy");
  await copy.click();
  await expect(copy).toHaveAttribute("title", /Скопійовано|Ctrl\+C/);
});

const openAll = (app) => app.locator("wa-details").evaluateAll((items) => items.forEach((item) => { item.open = true; }));
const card = (app, id) => app.locator("wa-details").filter({ has: app.getByText(id, { exact: true }) }).first();

test("text review accepts and rejects individual changes", { tag: "@smoke" }, async ({ inspector }) => {
  const app = (await inspector.renderTool("show_review_report", forTask(fixture.text_review_task))).app();
  await expect(app.getByRole("heading", { name: "Рев’ю тексту" })).toBeVisible();
  await app.locator("wa-details.review-finding").evaluateAll((cards) => cards.forEach((card) => { card.open = true; }));
  const first = app.locator("wa-details.review-finding").filter({ hasText: "F-001" });
  const second = app.locator("wa-details.review-finding").filter({ hasText: "F-002" });
  await expect(first.getByText("Для початку вам необхідно відкрити меню.")).toBeVisible();
  await expect(first.getByText("Відкрийте меню.", { exact: true })).toBeVisible();
  await first.getByRole("radio", { name: "Прийняти", exact: true }).click();
  await second.getByRole("radio", { name: "Відхилити", exact: true }).click();
  await expect(app.getByText("Застосувати вибране (1)")).toBeVisible();
  await app.locator("wa-button.review-submit").click();
  await expect(app.locator(".review-footer")).toContainText(/збережено|передано в чат/i);
});

test("review fix all selects every fixable finding", async ({ inspector }) => {
  const app = (await inspector.renderTool("show_review_report", forTask())).app();
  await openAll(app);
  await expect(card(app, "F-003").getByRole("radio", { name: "Виправити", exact: true })).toHaveCount(0);
  await app.getByText("Виправити все").click();
  await expect(app.getByText("Виправити вибране (2)")).toBeVisible();
  await expect(app.locator(".review-pending")).toHaveText("1");
});

test("review asks for a missing reason and reveals the finding", async ({ inspector }) => {
  const app = (await inspector.renderTool("show_review_report", forTask())).app();
  await openAll(app);
  await card(app, "F-001").getByRole("radio", { name: "Виправити", exact: true }).click();
  await card(app, "F-002").getByRole("radio", { name: "Поза межами задачі", exact: true }).click();
  const submit = app.locator("wa-button.review-submit");
  await expect(submit).toHaveText("Виправити вибране (1)");
  await expect(submit).toHaveAttribute("disabled", "");
  await expect(app.getByText("Вкажіть причину для:")).toBeVisible();
  await app.locator("wa-details").evaluateAll((items) => items.forEach((item) => { item.open = false; }));
  await app.locator("wa-button.decision-jump", { hasText: "F-002" }).click();
  const reason = card(app, "F-002").locator("textarea");
  await expect(reason).toBeFocused();
  await reason.fill("Окрема задача");
  await expect(submit).not.toHaveAttribute("disabled", "");
  await expect(app.getByText("Вкажіть причину для:")).toHaveCount(0);
});

test("review saves decisions and saved decisions stay read-only", async ({ inspector }) => {
  const app = (await inspector.renderTool("show_review_report", forTask(fixture.submit_task))).app();
  await app.getByText("Виправити все").click();
  await app.locator("wa-button.review-submit").click();
  await expect(app.locator(".review-footer")).toContainText(/збережено|чат/i);
  const saved = (await inspector.renderTool("show_review_report", forTask(fixture.decided_task))).app();
  await expect(saved.locator(".review-choice", { hasText: "Виправити" }).first()).toBeVisible();
  await expect(saved.getByText("Виправити все")).toHaveCount(0);
});

test("requirements need every criterion or a change before submitting", async ({ inspector }) => {
  const app = (await inspector.renderTool("show_requirements", forTask())).app();
  await openAll(app);
  const submit = app.locator("wa-button.review-submit");
  await card(app, "RC-001").getByRole("radio", { name: "Погодити", exact: true }).click();
  await expect(submit).toHaveAttribute("disabled", "");
  await card(app, "RC-003").getByRole("radio", { name: "Відхилити", exact: true }).click();
  await expect(submit).not.toHaveAttribute("disabled", "");
  await card(app, "RC-003").getByRole("radio", { name: "Без рішення", exact: true }).click();
  await app.getByText("Погодити всі").click();
  await expect(submit).not.toHaveAttribute("disabled", "");
  await expect(app.locator(".review-pending")).toBeHidden();
});

test("requirements additions are numbered and empty ones do not count", async ({ inspector }) => {
  const app = (await inspector.renderTool("show_requirements", forTask())).app();
  const submit = app.locator("wa-button.review-submit");
  await app.getByText("Додати вимогу").click();
  await expect(submit).toHaveAttribute("disabled", "");
  await app.getByText("Додати вимогу").click();
  await app.getByText("Додати вимогу").click();
  await app.locator(".requirements-addition-remove").first().click();
  await expect(app.locator(".requirements-addition .review-id")).toHaveText(["RC-004", "RC-005"]);
  await app.locator(".requirements-addition textarea").first().fill("Лист містить номер заявки");
  await expect(submit).not.toHaveAttribute("disabled", "");
});

test("requirements save and saved choices stay read-only", async ({ inspector }) => {
  const app = (await inspector.renderTool("show_requirements", forTask(fixture.submit_task))).app();
  await app.getByText("Погодити всі").click();
  await app.locator("wa-button.review-submit").click();
  await expect(app.locator(".review-footer")).toContainText("натисніть «Надіслати»");
  const saved = (await inspector.renderTool("show_requirements", forTask(fixture.decided_task))).app();
  await expect(saved.getByText("Погодити всі")).toHaveCount(0);
});

test("QA plan blocks approval until mandatory recordings are decided", async ({ inspector }) => {
  const app = (await inspector.renderTool("show_qa_plan", forTask())).app();
  const approve = app.locator("wa-button.review-submit").first();
  await expect(approve).toHaveAttribute("disabled", "");
  await app.locator("wa-button.decision-jump", { hasText: "QA-002" }).click();
  const recording = card(app, "QA-002");
  await recording.getByRole("radio", { name: "Без запису", exact: true }).click();
  await expect(app.getByText("Для цього сценарію запис обов’язковий.").last()).toBeVisible();
  await expect(approve).toHaveAttribute("disabled", "");
  await recording.getByRole("radio", { name: "Записувати", exact: true }).click();
  await expect(approve).not.toHaveAttribute("disabled", "");
  await card(app, "QA-003").getByRole("radio", { name: "Пропустити", exact: true }).click();
  await expect(approve).toContainText("(2)");
});

test("requirements and QA plan scenarios can be edited", async ({ inspector }) => {
  const app = (await inspector.renderTool("show_requirements", forTask())).app();
  await openAll(app);
  const submit = app.locator("wa-button.review-submit");
  const first = card(app, "RC-001");
  await first.getByRole("radio", { name: "Змінити", exact: true }).click();
  const title = first.locator(".requirements-editor textarea").first();
  await expect(title).toBeVisible();
  await expect(submit).toHaveAttribute("disabled", "");
  await title.fill("Зберегти чернетку запису форми");
  await expect(submit).not.toHaveAttribute("disabled", "");
  const plan = (await inspector.renderTool("show_qa_plan", forTask())).app();
  await plan.locator(".qa-plan-edit").first().click();
  const text = plan.locator(".qa-plan-scenario textarea").first();
  await text.fill("Перевірити форму від імені редактора");
  await expect(plan.locator("wa-button", { hasText: "Надіслати зміни (1)" })).not.toHaveAttribute("disabled", "");
  await expect(plan.locator("wa-button.review-submit", { hasText: "Затвердити" })).toHaveAttribute("disabled", "");
});

test("QA plan change request needs text", async ({ inspector }) => {
  const app = (await inspector.renderTool("show_qa_plan", forTask())).app();
  await app.getByText("Запропонувати зміни").click();
  const send = app.getByText("Надіслати зміни");
  await expect(send).toBeVisible();
  await expect(app.locator("wa-button", { hasText: "Надіслати зміни" })).toHaveAttribute("disabled", "");
  await app.locator(".review-footer textarea").fill("Додати сценарій для адміністратора");
  await expect(app.locator("wa-button", { hasText: "Надіслати зміни" })).not.toHaveAttribute("disabled", "");
});

test("QA plan approval saves and saved plans stay read-only", { tag: "@smoke" }, async ({ inspector }) => {
  const app = (await inspector.renderTool("show_qa_plan", forTask(fixture.submit_task))).app();
  const mode = app.locator(".qa-plan-fact").filter({ hasText: "Режим QA" });
  await expect(mode.getByText("Smoke", { exact: true })).toBeVisible();
  await card(app, "QA-002").getByRole("radio", { name: "Записувати", exact: true }).click();
  await app.locator("wa-button.review-submit").first().click();
  await expect(app.locator(".review-footer")).toContainText(/збережено|чат|затверджено/i);
  const saved = (await inspector.renderTool("show_qa_plan", forTask(fixture.decided_task))).app();
  await expect(saved.getByText("План затверджено.")).toBeVisible();
});

test("QA triage asks for a missing reason", async ({ inspector }) => {
  const app = (await inspector.renderTool("show_qa_report", forTask())).app();
  const failed = app.locator('wa-details.qa-case[data-tone="fail"]').first();
  await failed.evaluate((item) => { item.open = true; });
  await failed.getByRole("radio", { name: "Прийняти ризик", exact: true }).click();
  const submit = app.locator(".qa-triage-footer wa-button.review-submit");
  await expect(submit).toHaveAttribute("disabled", "");
  await expect(app.getByText("Вкажіть причину для:")).toBeVisible();
  await failed.locator(".qa-decision textarea").fill("Відомий дефект середовища");
  await expect(submit).not.toHaveAttribute("disabled", "");
});

test("QA triage saves and saved triage stays read-only", async ({ inspector }) => {
  const app = (await inspector.renderTool("show_qa_report", forTask(fixture.submit_task))).app();
  const failed = app.locator('wa-details.qa-case[data-tone="fail"]').first();
  await failed.evaluate((item) => { item.open = true; });
  await failed.getByRole("radio", { name: "Виправити й перетестувати", exact: true }).click();
  await app.locator(".qa-triage-footer wa-button.review-submit").click();
  await expect(app.locator(".qa-triage-footer")).toContainText(/збережено|чат/i);
  const saved = (await inspector.renderTool("show_qa_report", forTask(fixture.decided_task))).app();
  await expect(saved.locator(".qa-triage-footer wa-button.review-submit")).toHaveCount(0);
});

test("proposals count choices, save, and saved choices stay read-only", async ({ inspector }) => {
  const app = (await inspector.renderTool("show_reflect_proposals",
    { project: fixture.project, snapshot: fixture.submit_snapshot })).app();
  const submit = app.locator("wa-button.review-submit");
  await expect(submit).toContainText("(0)");
  await openAll(app);
  const proposal = (title) => app.locator("wa-details.review-proposal").filter({ hasText: title });
  await proposal("Перевіряти значення налаштувань").getByText("Внести в проєкт").click();
  await proposal("Запускати ddev drush deploy").getByText("Підготувати PR").click();
  await expect(submit).toContainText("(2)");
  await submit.click();
  await expect(app.locator(".review-footer")).toContainText(/збережено|чат/i);
  const saved = (await inspector.renderTool("show_reflect_proposals",
    { project: fixture.project, snapshot: fixture.decided_snapshot })).app();
  await expect(saved.locator("wa-button.review-submit")).toHaveCount(0);
});

test("settings edit preferences, templates, rules and profiles", { tag: "@smoke" }, async ({ inspector }) => {
  const app = (await inspector.renderTool("show_settings", { project: fixture.project, locale: "uk" })).app();
  await expect(app.getByRole("heading", { name: "Налаштування Ready Check" })).toBeVisible();
  const groups = app.locator("wa-details.settings-group");
  await expect(groups).toHaveCount(7);
  await expect(app.getByText("Написання текстів", { exact: true })).toBeVisible();
  await groups.evaluateAll((items) => items.forEach((item) => { item.open = true; }));
  const save = app.locator("wa-button.review-submit");
  await expect(save).toHaveAttribute("disabled");
  await app.locator(".settings-row").filter({ hasText: "Пропонувати перевірку після задачі" }).locator("wa-switch").click();
  const video = app.locator(".settings-row").filter({ hasText: "Запис відео QA" });
  await expect(video.getByRole("radio", { name: "Падіння й відмічені" })).toBeChecked();
  const review = app.locator(".settings-row").filter({ hasText: "Результати рев'ю" }).locator("textarea");
  await expect(review).toHaveValue(/\*\*Static analysis\*\*/);
  await app.locator(".settings-row").filter({ hasText: "Повідомлення коміту" }).locator("textarea").fill("Fix: <subject>");
  const rule = app.locator(".settings-rule").filter({ hasText: "Тексти інтерфейсу проходять через t()" });
  await rule.locator(".settings-rule-delete").click();
  await app.getByText("Додати правило").click();
  await app.locator(".settings-rule-additions textarea").fill("Кожен сервіс має інтерфейс");
  const valeSource = app.locator(".settings-row").filter({ hasText: "Правила Vale" });
  const valeStyle = app.locator(".settings-row").filter({ hasText: "Англійський стиль" });
  const valeConfig = app.locator('wa-input[label="Шлях до конфігу Vale"]');
  await valeSource.getByRole("radio", { name: "Проєкт", exact: true }).click();
  await valeStyle.getByRole("radio", { name: "Microsoft", exact: true }).click();
  await valeConfig.evaluate((input) => {
    input.value = "docs/.vale.ini";
    input.dispatchEvent(new Event("input"));
  });
  await expect(app.locator(".review-pending")).toHaveText("7");
  await save.click();
  await expect(app.locator(".review-footer")).toContainText("Налаштування збережено.");
  await app.locator("wa-details.settings-group").evaluateAll((items) => items.forEach((item) => { item.open = true; }));
  await expect(valeSource.getByRole("radio", { name: "Проєкт", exact: true })).toBeChecked();
  await expect(valeStyle.getByRole("radio", { name: "Microsoft", exact: true })).toBeChecked();
  await expect(valeConfig).toHaveJSProperty("value", "docs/.vale.ini");
  await expect(app.getByText("Кожен сервіс має інтерфейс")).toBeVisible();
  await expect(app.getByText("Тексти інтерфейсу проходять через t()")).toHaveCount(0);
  await expect(app.locator(".settings-row").filter({ hasText: "Повідомлення коміту" }).locator("textarea"))
    .toHaveValue("Fix: <subject>\n");
  const profile = app.locator(".settings-profile").filter({ hasText: "Drupal" });
  await expect(profile.locator("wa-input.settings-application")).toHaveAttribute("label", "Папка застосунку");
  await expect(profile.locator("wa-select.settings-runner")).toHaveAttribute("label", "Раннер");
  await profile.locator("wa-input.settings-application").evaluate((input) => {
    input.value = "missing-folder";
    input.dispatchEvent(new Event("input"));
  });
  await expect(app.locator(".review-pending")).toHaveText("1");
  await save.click();
  await expect(app.locator(".review-footer")).toContainText("Не вдалося зберегти");
});
