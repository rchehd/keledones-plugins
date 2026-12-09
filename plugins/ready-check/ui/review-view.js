import translations from "./review-labels.json";
import { reviewCode } from "./review-code.js";
import { copyButton, copyHeading } from "./copy.js";
import { button, node, pendingRows, radioChoices, revealRow, sendDecisionToChat, showHandoff, viewWords } from "./decision-ui.js";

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

function metadata(data, words) {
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
    state.title = words.statuses[check.status] || check.status;
    state.setAttribute("aria-label", state.title);
    entry.append(state, node("span", check.name));
    checks.append(entry);
  }
  const area = node("wa-details", undefined, "review-metadata");
  if (!info.childElementCount && !checks.childElementCount) return area;
  area.setAttribute("summary", checks.childElementCount ? words.checked : words.details);
  const body = node("div", undefined, "review-meta-body");
  if (checks.childElementCount) body.append(checks);
  if (info.childElementCount) body.append(info);
  area.append(body);
  return area;
}

function finding(row, words, editable, changed, saved, textReview) {
  const card = node("wa-details", undefined, "review-finding");
  const level = severity(row);
  card.dataset.severity = level;
  const summary = node("span", undefined, "review-summary");
  summary.slot = "summary";
  const marker = node("span", undefined, "review-severity");
  marker.title = words.severity[level];
  marker.setAttribute("role", "img");
  marker.setAttribute("aria-label", words.severity[level]);
  const headline = node("span", undefined, "review-headline");
  headline.append(node("span", row.id, "review-id"));
  if (row.title) headline.append(" ", node("strong", row.title, "review-title"));
  if (row.blocking === true) {
    const blocking = node("wa-badge", words.blocking, "review-blocking");
    blocking.setAttribute("variant", "danger");
    blocking.setAttribute("appearance", "outlined");
    headline.append(blocking);
  }
  const decision = node("span", undefined, "review-choice");
  decision.textContent = saved ? words[saved.action] : "";
  summary.append(marker, headline, decision);
  const body = node("div", undefined, "review-body");
  if (row.description) body.append(node("p", row.description, "review-description"));
  if (textReview) {
    for (const [label, text] of [[words.before, row.before], [words.after, row.after || words.remove]]) {
      const section = node("div");
      section.append(node("h3", label), node("pre", text, "review-text-excerpt"));
      body.append(section);
    }
  }
  for (const [label, text] of [[words.trigger, row.trigger], [words.impact, row.impact], [words.expected, row.expected]]) {
    if (text) {
      const section = node("div");
      section.append(node("h3", label), node("p", text, "review-description"));
      body.append(section);
    }
  }
  const technical = node("div", undefined, "report-technical-body");
  const context = node("p", [words.severity[level], row.source].filter(Boolean).join(" · "), "review-meta-line");
  if (row.file) {
    const location = row.file + (row.line ? `:${row.line}` : "");
    const code = node("code", location);
    context.append(" · ", code, " ", copyButton(code, () => location));
  }
  technical.append(context);
  if (typeof row.snippet === "string" && row.snippet.trim()) {
    const snippet = reviewCode(row.snippet, row.file, words);
    technical.append(copyHeading(node("h3", words.snippet), snippet, () => row.snippet), snippet);
  }
  body.append(technical);
  if (saved?.reason) body.append(node("p", saved.reason, "review-description"));
  const rowDecision = { id: row.id, action: "", reason: "", fixable: row.fixable !== false };
  if (editable) {
    const reason = node("textarea");
    reason.maxLength = 4000;
    reason.rows = 2;
    const explanation = node("label", words.reason, "review-reason");
    explanation.hidden = true;
    explanation.append(reason);
    const options = (textReview ? ["accept", "reject"] : actions.filter((action) => action !== "fix" || row.fixable !== false))
      .map((action) => [action, words[action]]);
    options.push(["", words.undecided]);
    const choices = radioChoices(row.id, words.decision, options, "", (action) => {
      rowDecision.action = action;
      explanation.hidden = textReview || !action || action === "fix";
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
    rowDecision.choose = (action) => {
      choices.value = action;
      choices.dispatchEvent(new Event("change", { bubbles: true }));
    };
    rowDecision.reveal = () => revealRow(card, reason);
  }
  card.append(summary, body);
  return { card, rowDecision };
}

function handoff(saved, words) {
  if (saved.mode === "text-review") {
    const accepted = saved.rows.filter((row) => row.action === "accept").map((row) => row.id);
    const rejected = saved.rows.filter((row) => row.action === "reject").map((row) => row.id);
    return `${words.handoff}\nTask: ${saved.task}\nRound: ${saved.round}\nReview revision: ${saved.revision}\nAccepted: ${accepted.join(", ") || "—"}\nRejected: ${rejected.join(", ") || "—"}`;
  }
  const fixes = saved.rows.filter((row) => row.action === "fix").map((row) => row.id);
  return `${words.handoff}\nTask: ${saved.task}\nRound: ${saved.round}\nReview revision: ${saved.revision}\nFix: ${fixes.join(", ") || "—"}`;
}

function reviewResults(text, words) {
  const section = node("section", undefined, "review-results");
  const head = node("div", undefined, "review-results-head");
  const body = node("pre", text, "review-results-text");
  const copy = copyButton(body, () => text);
  copy.classList.add("review-results-copy");
  head.append(node("h2", words.results), copy);
  section.append(head, body);
  return section;
}

export function renderReview(container, value, workflow) {
  const { data } = value;
  const textReview = data.mode === "text-review";
  const labels = viewWords(translations, data);
  const words = textReview ? { ...labels, ...labels.textReview } : labels;
  const panel = node("section", undefined, "qa-panel review-panel");
  const header = node("header", undefined, "review-header");
  const title = node("div", undefined, "review-heading");
  title.append(node("h1", data.title || words.title));
  if (data.status) title.append(status(words.statuses[data.status] || data.status, data.status));
  if (data.verdict) title.append(node("strong", data.verdict, "review-verdict"));
  header.append(title, node("p", `${words.round} ${data.round} · ${words.findings} ${data.findings.length}`, "review-meta-line"));
  panel.append(header);
  const overview = metadata(data, words);
  const findings = node("section", undefined, "review-findings");
  findings.setAttribute("aria-label", words.findings);
  const ordered = [...data.findings].sort((a, b) => severities.indexOf(severity(a)) - severities.indexOf(severity(b)));
  if (!ordered.length) findings.append(node("p", words.empty, "review-meta-line"));
  const saved = new Map(value.decision?.rows.map((row) => [row.id, row]) || []);
  const editable = Boolean(workflow.save) && !value.decision && data.mode !== "comments-only";
  const footer = node("footer", undefined, "review-footer");
  const notice = node("p", "", "review-meta-line");
  notice.role = "status";
  const submit = button(words.apply, "review-submit");
  submit.setAttribute("variant", "brand");
  submit.setAttribute("appearance", "accent");
  const fixAll = button(words.fixAll, "qa-action review-fix-all");
  const warning = node("p", "", "review-meta-line");
  const pending = node("wa-badge", "0", "review-pending");
  pending.setAttribute("variant", "warning");
  pending.setAttribute("pill", "");
  pending.setAttribute("aria-label", words.undecided);
  const rows = ordered.map((row) => finding(row, words, editable, refresh, saved.get(row.id), textReview));
  findings.append(...rows.map(({ card }) => card));
  if (overview.childElementCount) findings.append(overview);
  panel.append(findings);
  if (data.mode === "comments-only" && data.results) panel.append(reviewResults(data.results, words));
  panel.append(footer);
  container.append(panel);

  function decisions() {
    return rows.map(({ rowDecision }) => rowDecision).filter((row) => row.action);
  }

  function refresh() {
    const selected = decisions();
    pending.textContent = String(rows.length - selected.length);
    pending.hidden = selected.length === rows.length;
    const fixes = selected.filter((row) => row.action === (textReview ? "accept" : "fix")).length;
    const missing = textReview ? [] : selected.filter((row) => row.action !== "fix" && !row.reason.trim());
    submit.textContent = fixes ? `${words.apply} (${fixes})` : selected.length ? words.save : words.apply;
    submit.disabled = !selected.length || missing.length > 0;
    pendingRows(warning, words.reasonMissing, missing);
    for (const { card, rowDecision } of rows) card.classList.toggle("needs-decision", missing.includes(rowDecision));
    fixAll.hidden = textReview || !rows.some(({ rowDecision }) => rowDecision.fixable);
  }

  if (data.mode === "comments-only") {
    return;
  } else if (value.decision) {
    void showHandoff(footer, notice, words, handoff(value.decision, words));
  } else if (editable && rows.length) {
    if (workflow.viaChat) footer.append(node("p", words.viaChat, "review-meta-line"));
    fixAll.addEventListener("click", () => {
      for (const { rowDecision } of rows) if (rowDecision.fixable) rowDecision.choose("fix");
    });
    footer.append(warning, fixAll, pending, submit, notice);
    refresh();
    submit.addEventListener("click", async () => {
      const controls = findings.querySelectorAll("wa-radio-group, input, textarea");
      for (const control of [submit, ...controls]) control.disabled = true;
      notice.textContent = workflow.viaChat ? words.preparingChat : words.saving;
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
