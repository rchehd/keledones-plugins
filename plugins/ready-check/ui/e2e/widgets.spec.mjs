import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { execFileSync } from "node:child_process";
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

test("registered requirements and plan render actual criteria", async ({ inspector, mcp }) => {
  const tools = await mcp.listTools();
  expect(tools.find((tool) => tool.name === "show_requirements")._meta.ui.resourceUri).toContain("requirements");
  const requirements = await inspector.renderTool("show_requirements", forTask());
  expect(requirements.source).toBe("server");
  await expect(requirements.app().getByText("Зберегти запис форми")).toBeVisible();
  await requirements.app().locator("wa-details").evaluateAll((els) => els.forEach((e) => { e.open = true; }));
  await expect(requirements.app().getByRole("radio", { name: "Погодити", exact: true }).first()).toBeVisible();
  const plan = await inspector.renderTool("show_qa_plan", forTask());
  await expect(plan.app().getByText("Підготувати локальний сайт до перевірки форм")).toBeVisible();
  await expect(plan.app().getByText("Записати проходження форми")).toBeVisible();
});

test("review and QA results render current content", async ({ inspector }) => {
  const review = await inspector.renderTool("show_review_report", forTask());
  await expect(review.app().getByText("Оновлення падає на порожніх налаштуваннях форми")).toBeVisible();
  await expect(review.app().getByText("Виправити вибране")).toBeVisible();
  const qa = await inspector.renderTool("show_qa_report", forTask());
  await expect(qa.app().getByText("Очікуваний результат", { exact: true }).first()).toBeVisible();
  await expect(qa.app().getByText("Фактичний результат", { exact: true }).first()).toBeVisible();
});

test("QA evidence exposes the captured console output", async ({ inspector }) => {
  const qa = await inspector.renderTool("show_qa_report", forTask());
  await expect(qa.app().getByText("Вивід ddev drush deploy")).toBeVisible();
  await expect(qa.app().getByText("webform_integrations_update_9301").first()).toBeVisible();
});

test("reflect overview and proposals render without a task", async ({ inspector }) => {
  const overview = await inspector.renderTool("show_reflect_report", forSnapshot(true));
  await expect(overview.app().getByText("Статистика Ready Check")).toBeVisible();
  const proposals = await inspector.renderTool("show_reflect_proposals", forSnapshot(false));
  await expect(proposals.app().getByText("Перевіряти значення налаштувань у hook_update_N")).toBeVisible();
});

test("comments only review hides the fix controls", async ({ inspector }) => {
  const review = await inspector.renderTool("show_review_report", forTask(fixture.comments_task));
  await expect(review.app().getByText("Оновлення падає на порожніх налаштуваннях форми")).toBeVisible();
  await expect(review.app().getByText("Виправити вибране")).toHaveCount(0);
});
