import translations from "./review-labels.json";
import { reviewCode } from "./review-code.js";
import { button, indicator, node, radioChoices, sendDecisionToChat, showHandoff } from "./decision-ui.js";

const severities = ["critical", "high", "medium", "low", "other"];
const actions = ["fix", "false-positive", "accept-risk", "out-of-scope"];
const stateIcons = { PASS: "✓", FAIL: "×", BLOCKED: "!", INCOMPLETE: "!" };

function severity(row) {
  const value = String(row.severity || "").toLowerCase();
  return severities.includes(value) ? value : "other";
}

function status(text, code) {
  const label = node("span", text, "review-status");
  label.dataset.state = code;
  return label;
}

function metadata(data, words, common) {
  const info = node("div", undefined, "review-meta");
  const { files_reviewed: files, additions, deletions } = data.stats || {};
  if (Number.isInteger(files) && files >= 0) {
    const metric = node("div", undefined, "review-metric");
    metric.append(node("span", words.files), node("strong", files));
    info.append(metric);
  }
  if ([additions, deletions].every((count) => Number.isInteger(count) && count >= 0)) {
    const metric = node("div", undefined, "review-metric");
    const count = node("strong", undefined, "review-lines");
    count.append(status("+" + additions, "PASS"), status("−" + deletions, "FAIL"));
    metric.append(node("span", words.changes), count);
    info.append(metric);
  }
  const checks = node("ul", undefined, "review-checks");
  for (const check of Array.isArray(data.checks) ? data.checks : []) {
    if (!check?.name || !check.status) continue;
    const entry = node("li");
    const state = status(stateIcons[check.status] || "−", check.status);
    state.title = common.statuses[check.status] || check.status;
    state.setAttribute("aria-label", state.title);
    entry.append(state, node("span", check.name));
    checks.append(entry);
  }
  const area = node("details", undefined, "review-metadata");
  if (!info.childElementCount && !checks.childElementCount) return area;
  const summary = node("summary");
  summary.append(node("span", checks.childElementCount ? words.checked : words.details), indicator());
  const body = node("div", undefined, "review-meta-body");
  if (checks.childElementCount) body.append(checks);
  if (info.childElementCount) body.append(info);
  area.append(summary, body);
  return area;
}

function finding(row, words, editable, changed, saved) {
  const card = node("details", undefined, "review-finding");
  const level = severity(row);
  card.dataset.severity = level;
  const summary = node("summary");
  const marker = node("span", undefined, "review-severity");
  marker.title = words.severity[level];
  marker.setAttribute("role", "img");
  marker.setAttribute("aria-label", words.severity[level]);
  const headline = node("span", undefined, "review-headline");
  headline.append(node("span", row.id, "review-id"));
  if (row.title) headline.append(" ", node("strong", row.title, "review-title"));
  const decision = node("span", undefined, "review-choice");
  decision.textContent = saved ? words[saved.action] : "";
  summary.append(marker, headline, decision, indicator());
  const body = node("div", undefined, "review-body");
  const context = node("p", [words.severity[level], row.source].filter(Boolean).join(" · "), "review-meta-line");
  if (row.file) context.append(" · ", node("code", row.file + (row.line ? `:${row.line}` : "")));
  body.append(context);
  if (row.description) body.append(node("p", row.description, "review-description"));
  if (typeof row.snippet === "string" && row.snippet.trim()) {
    body.append(node("h3", words.snippet), reviewCode(row.snippet, row.file, words));
  }
  if (saved?.reason) body.append(node("p", saved.reason, "review-description"));
  const rowDecision = { id: row.id, action: "", reason: "" };
  if (editable) {
    const reason = node("textarea");
    reason.maxLength = 4000;
    reason.rows = 2;
    const explanation = node("label", words.reason, "review-reason");
    explanation.hidden = true;
    explanation.append(reason);
    const options = actions.filter((action) => action !== "fix" || row.fixable !== false)
      .map((action) => [action, words[action]]);
    options.push(["", words.undecided]);
    const choices = radioChoices(row.id, words.decision, options, "", (action) => {
      rowDecision.action = action;
      explanation.hidden = !action || action === "fix";
      reason.required = !explanation.hidden;
      decision.textContent = action ? words[action] : "";
      if (!action) rowDecision.reason = reason.value = "";
      changed();
    });
    reason.addEventListener("input", () => {
      rowDecision.reason = reason.value;
      changed();
    });
    body.append(choices, explanation);
  }
  card.append(summary, body);
  return { card, rowDecision };
}

function handoff(saved, words) {
  const fixes = saved.rows.filter((row) => row.action === "fix").map((row) => row.id);
  return `${words.handoff}\nTask: ${saved.task}\nRound: ${saved.round}\nReview revision: ${saved.revision}\nFix: ${fixes.join(", ") || "—"}`;
}

export function renderReview(container, value, common, workflow) {
  const { data } = value;
  const language = document.documentElement.lang.toLowerCase().split("-")[0];
  const words = Object.hasOwn(translations, language) ? translations[language] : translations.en;
  const panel = node("section", undefined, "qa-panel review-panel");
  const header = node("header", undefined, "review-header");
  const title = node("div", undefined, "review-heading");
  title.append(node("h1", data.title || words.title));
  if (data.status) title.append(status(common.statuses[data.status] || data.status, data.status));
  header.append(title, node("p", `${common.round} ${data.round} · ${words.findings} ${data.findings.length}`, "review-meta-line"));
  panel.append(header);
  const overview = metadata(data, words, common);
  const findings = node("section", undefined, "review-findings");
  findings.setAttribute("aria-label", words.findings);
  const ordered = [...data.findings].sort((a, b) => severities.indexOf(severity(a)) - severities.indexOf(severity(b)));
  if (!ordered.length) findings.append(node("p", words.empty, "review-meta-line"));
  const saved = new Map(value.decision?.rows.map((row) => [row.id, row]) || []);
  const editable = Boolean(workflow.save) && !value.decision;
  const footer = node("footer", undefined, "review-footer");
  const notice = node("p", "", "review-meta-line");
  notice.role = "status";
  const submit = button(words.apply, "review-submit");
  const rows = ordered.map((row) => finding(row, words, editable, refresh, saved.get(row.id)));
  findings.append(...rows.map(({ card }) => card));
  panel.append(findings);
  if (overview.childElementCount) panel.append(overview);
  panel.append(footer);
  container.append(panel);

  function decisions() {
    return rows.map(({ rowDecision }) => rowDecision).filter((row) => row.action);
  }

  function refresh() {
    const selected = decisions();
    const fixes = selected.filter((row) => row.action === "fix").length;
    submit.textContent = fixes ? `${words.apply} (${fixes})` : selected.length ? words.save : words.apply;
    submit.disabled = !selected.length || selected.some((row) => row.action !== "fix" && !row.reason.trim());
  }

  if (value.decision) {
    void showHandoff(footer, notice, words, handoff(value.decision, words));
  } else if (editable && rows.length) {
    footer.append(submit, notice);
    refresh();
    submit.addEventListener("click", async () => {
      const controls = findings.querySelectorAll("input, textarea");
      for (const control of [submit, ...controls]) control.disabled = true;
      notice.textContent = words.saving;
      const payload = decisions().map(({ id, action, reason }) => ({ id, action, reason: action === "fix" ? "" : reason.trim() }));
      const decision = await workflow.save(payload);
      if (decision?.status === "CHAT_REQUIRED") {
        await sendDecisionToChat(footer, notice, words, value, { action: "triage", rows: payload }, workflow.send);
        return;
      }
      if (!decision) {
        notice.textContent = words.failed;
        for (const control of controls) control.disabled = false;
        refresh();
        return;
      }
      await showHandoff(footer, notice, words, handoff(decision, words), workflow.send);
    });
  } else if (rows.length) {
    notice.textContent = words.chatOnly;
    footer.append(notice);
  }
}
