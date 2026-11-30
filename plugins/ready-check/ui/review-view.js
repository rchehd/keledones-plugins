import translations from "./review-labels.json";

const severities = ["critical", "high", "medium", "low", "other"];
const actions = ["fix", "false-positive", "accept-risk", "out-of-scope"];
const stateIcons = { PASS: "✓", FAIL: "×", BLOCKED: "!", INCOMPLETE: "!" };

function node(tag, text, className) {
  const item = document.createElement(tag);
  if (text !== undefined) item.textContent = text;
  if (className) item.className = className;
  return item;
}

function button(text, className) {
  const control = node("button", text, className);
  control.type = "button";
  return control;
}

function severity(row) {
  const value = String(row.severity || "").toLowerCase();
  return severities.includes(value) ? value : "other";
}

function status(text, code) {
  const label = node("span", text, "review-status");
  label.dataset.state = code;
  return label;
}

function indicator() {
  const chevron = node("span", undefined, "qa-chevron");
  chevron.setAttribute("aria-hidden", "true");
  return chevron;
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
    const snippet = node("pre");
    snippet.setAttribute("aria-label", words.snippet);
    const code = node("code");
    for (const line of row.snippet.split("\n")) {
      const item = node("span", line + "\n");
      if (line.startsWith("+") && !line.startsWith("+++")) item.dataset.change = "added";
      if (line.startsWith("-") && !line.startsWith("---")) item.dataset.change = "removed";
      code.append(item);
    }
    snippet.append(code);
    body.append(node("h3", words.snippet), snippet);
  }
  if (saved?.reason) body.append(node("p", saved.reason, "review-description"));
  const rowDecision = { id: row.id, action: "", reason: "" };
  if (editable) {
    const choices = node("label", words.decision, "review-decision");
    const select = node("select");
    for (const action of ["", ...actions]) {
      if (action === "fix" && row.fixable === false) continue;
      const option = node("option", action ? words[action] : words.undecided);
      option.value = action;
      select.append(option);
    }
    choices.append(select);
    const reason = node("textarea");
    reason.maxLength = 4000;
    reason.rows = 2;
    const explanation = node("label", words.reason, "review-reason");
    explanation.hidden = true;
    explanation.append(reason);
    select.addEventListener("change", () => {
      const action = select.value;
      rowDecision.action = action;
      explanation.hidden = !action || action === "fix";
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

  async function continueReview(decision, send) {
    const message = handoff(decision, words);
    const sent = send && await workflow.send(message);
    notice.textContent = sent ? words.sent : words.manual;
    footer.replaceChildren(notice);
    if (sent) return;
    const prompt = node("textarea", undefined, "review-message");
    prompt.value = message;
    prompt.readOnly = true;
    prompt.rows = 5;
    prompt.setAttribute("aria-label", words.manual);
    prompt.addEventListener("focus", () => prompt.select());
    footer.append(prompt);
  }

  if (value.decision) {
    void continueReview(value.decision, false);
  } else if (editable && rows.length) {
    footer.append(submit, notice);
    refresh();
    submit.addEventListener("click", async () => {
      const controls = findings.querySelectorAll("select, textarea");
      for (const control of [submit, ...controls]) control.disabled = true;
      notice.textContent = words.saving;
      const payload = decisions().map(({ id, action, reason }) => ({ id, action, reason: action === "fix" ? "" : reason.trim() }));
      const decision = await workflow.save(payload);
      if (!decision) {
        notice.textContent = words.failed;
        for (const control of controls) control.disabled = false;
        refresh();
        return;
      }
      await continueReview(decision, true);
    });
  } else if (rows.length) {
    notice.textContent = words.chatOnly;
    footer.append(notice);
  }
}
