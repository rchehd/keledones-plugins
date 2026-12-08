import translations from "./qa-plan-labels.json";
import { button, node, pendingRows, radioChoices, sendDecisionToChat, showHandoff, technicalDetails, viewWords } from "./decision-ui.js";

const riskKeys = { h: "high", m: "medium", l: "low" };
const qaModes = { full: "Full", smoke: "Smoke" };

function fact(body, label, value, ordered = false) {
  const items = (Array.isArray(value) ? value : [value]).filter((item) => typeof item === "string" && item.trim());
  if (!items.length) return;
  const block = node("div", undefined, "qa-plan-fact");
  block.append(node("h3", label));
  if (Array.isArray(value)) {
    const list = node(ordered ? "ol" : "ul");
    list.append(...items.map((item) => node("li", item)));
    block.append(list);
  } else {
    block.append(node("p", items[0]));
  }
  body.append(block);
}

function textField(caption) {
  const input = node("textarea");
  input.rows = 2;
  input.maxLength = 4000;
  const label = node("label", caption, "review-reason");
  label.append(input);
  return { label, input };
}

function scenario(row, words, editable, saved, refresh) {
  const card = node("wa-details", undefined, "review-finding qa-plan-scenario");
  card.open = true;
  card.dataset.required = String(row.required);
  const summary = node("span", undefined, "review-summary");
  summary.slot = "summary";
  const mark = node("span", undefined, "review-severity");
  mark.setAttribute("aria-hidden", "true");
  const headline = node("span", undefined, "review-headline");
  headline.append(node("span", row.id, "review-id"));
  if (row.title) headline.append(" ", node("strong", row.title, "review-title"));
  const badge = node("wa-badge", words.needsDecision, "qa-plan-badge");
  badge.setAttribute("variant", "warning");
  badge.setAttribute("appearance", "outlined");
  badge.hidden = true;
  headline.append(" ", badge);
  const status = node("span", undefined, "review-choice");
  summary.append(mark, headline, status);

  const body = node("div", undefined, "review-body");
  fact(body, words.expected, row.expected);
  fact(body, words.purpose, row.purpose || row.required_reason);
  fact(body, words.steps, row.steps, true);
  fact(body, words.evidence, row.evidence);
  const technical = node("div", undefined, "report-technical-body");
  const tags = new Set([words.scenarioKinds[row.kind], words.scenarioCategories[row.category], row.role].filter(Boolean));
  if (tags.size) technical.append(node("p", [...tags].join(" · "), "review-meta-line"));
  const risk = typeof row.risk === "string" ? row.risk.trim().toLowerCase() : "";
  const riskKey = Object.hasOwn(riskKeys, risk) ? riskKeys[risk] : risk;
  const riskLabel = Object.hasOwn(words.riskLevels, riskKey) ? words.riskLevels[riskKey] : row.risk;
  for (const [label, value] of [
    [words.risk, riskLabel], [words.requirements, row.requirements], [words.environment, row.environment],
    [words.preconditions, row.preconditions], [words.execution, row.execution], [words.testData, row.test_data],
    [words.cleanup, row.cleanup], [words.requiredReason, row.purpose && row.purpose !== row.required_reason && row.required_reason],
  ]) fact(technical, label, value);
  if (technical.childElementCount) {
    const block = technicalDetails(words.technicalDetails, technical);
    block.classList.add("qa-plan-fact");
    body.append(block);
  }

  const approved = saved?.action === "approve";
  const decision = { id: row.id, edit: "", run: !approved || saved.selected.includes(row.id),
    reason: approved ? saved.skip_reasons?.[row.id] || "" : "", video: "",
    recording: Boolean(row.recording), mandatoryVideo: Boolean(row.recording_required) };
  const recording = node("div", undefined, "qa-plan-recording");

  function update() {
    status.textContent = decision.run ? (row.required ? words.required : words.optional) : words.skip;
    recording.hidden = !decision.run;
  }

  if (editable && !row.required) {
    const reason = textField(words.reason);
    reason.label.hidden = true;
    reason.input.addEventListener("input", () => { decision.reason = reason.input.value; });
    const choices = radioChoices(`run-${row.id}`, words.scenarios, [["run", words.run], ["skip", words.skip]], "run", (value) => {
      decision.run = value === "run";
      reason.label.hidden = decision.run;
      update();
      refresh();
    });
    body.append(choices, reason.label);
  } else if (decision.reason) {
    body.append(node("p", decision.reason, "review-meta-line"));
  }

  if (row.recording) {
    fact(recording, words.recording, row.recording);
    fact(recording, words.recordingScope, row.recording_scope);
    if (row.recording_required) recording.append(node("p", words.mandatoryVideo, "review-meta-line"));
    if (editable) {
      recording.append(radioChoices(`video-${row.id}`, words.recording,
        [["yes", words.record], ["no", words.noRecording]], "", (value) => { decision.video = value; refresh(); }));
    } else if (approved) {
      recording.append(node("p", saved.recordings.includes(row.id) ? words.record : words.noRecording, "review-meta-line"));
    }
    body.append(recording);
  }

  if (editable) {
    const draft = [row.title, row.expected, ...(Array.isArray(row.steps) ? row.steps : [row.steps])]
      .filter((item) => typeof item === "string" && item.trim()).join("\n");
    const editor = textField(words.editHint);
    editor.input.rows = 4;
    editor.input.value = draft;
    editor.label.hidden = true;
    editor.input.addEventListener("input", () => {
      decision.edit = editor.input.value.trim() !== draft.trim() ? editor.input.value.trim() : "";
      refresh();
    });
    const open = button(words.editScenario, "qa-action qa-plan-edit");
    open.setAttribute("size", "small");
    open.addEventListener("click", () => {
      editor.label.hidden = !editor.label.hidden;
      if (!editor.label.hidden) editor.input.focus();
    });
    body.append(open, editor.label);
  } else if (saved?.action === "revise" && saved.edits?.[row.id]) {
    body.append(node("p", saved.edits[row.id], "review-meta-line"));
  }

  update();
  card.append(summary, body);

  function reveal() {
    card.open = true;
    recording.scrollIntoView({ block: "center" });
    recording.querySelector("input")?.focus({ preventScroll: true });
  }

  return { card, decision, badge, reveal };
}

function handoff(saved, words) {
  const message = `${words.handoff}\nTask: ${saved.task}\nRound: ${saved.round}\nQA plan revision: ${saved.qa_plan_revision}\nDecision revision: ${saved.revision}\nAction: ${saved.action}`;
  return saved.action === "approve" ? `${message}\nRun: ${saved.selected.join(", ") || "—"}\nRecord: ${saved.recordings.join(", ") || "—"}` : message;
}

export function renderQAPlan(container, value, workflow) {
  const { data } = value;
  const words = viewWords(translations, data);
  const panel = node("section", undefined, "qa-panel review-panel qa-plan-panel");
  const header = node("header", undefined, "review-header");
  const caption = `${words.round} ${data.round} · ${words.revision} ${data.qa_plan_revision} · ${words.scenarios} ${data.scenarios.length}`;
  header.append(node("h1", data.title || words.title), node("p", caption, "review-meta-line"));

  const details = node("section", undefined, "qa-plan-details");
  fact(details, words.qaMode, qaModes[data.qa_mode ?? "full"]);
  fact(details, words.coverage, data.coverage);
  fact(details, words.limitations, data.limitations);
  fact(details, words.charter, data.charter);
  const cases = node("section", undefined, "review-findings");
  cases.setAttribute("aria-label", words.scenarios);
  const editable = Boolean(workflow.save) && !value.decision;
  const rows = data.scenarios.map((row) => scenario(row, words, editable, value.decision, refresh));
  if (!rows.length) cases.append(node("p", words.empty, "review-meta-line"));
  cases.append(...rows.map(({ card }) => card));

  const footer = node("footer", undefined, "review-footer");
  const notice = node("p", "", "review-meta-line");
  notice.role = "status";
  const warning = node("p", "", "review-meta-line");
  const actions = node("div", undefined, "qa-plan-actions");
  const approve = button(words.approve, "review-submit");
  approve.setAttribute("variant", "brand");
  approve.setAttribute("appearance", "accent");
  const pendingBadge = node("wa-badge", "0", "review-pending");
  pendingBadge.setAttribute("variant", "warning");
  pendingBadge.setAttribute("pill", "");
  pendingBadge.setAttribute("aria-label", words.undecided);
  const changes = button(words.revisions, "qa-action");
  const send = button(words.sendChanges, "review-submit");
  const feedback = textField(words.feedback);
  feedback.label.hidden = send.hidden = true;
  changes.setAttribute("aria-expanded", "false");

  function refresh() {
    const selected = rows.map(({ decision }) => decision).filter((row) => row.run);
    const pending = selected.filter((row) => row.recording && !row.video);
    const declined = selected.filter((row) => row.mandatoryVideo && row.video === "no");
    const waiting = declined.length ? declined : pending;
    const message = declined.length ? words.mandatoryVideo : words.missingConsent;
    pendingRows(warning, message, waiting.map((row) => ({ id: row.id, reveal: rows.find(({ decision }) => decision === row).reveal })));

    for (const row of rows) {
      const needs = waiting.includes(row.decision);
      row.card.classList.toggle("needs-decision", needs);
      row.badge.hidden = !needs;
    }
    pendingBadge.textContent = String(waiting.length);
    pendingBadge.hidden = !waiting.length;
    const edits = rows.filter(({ decision }) => decision.edit).length;
    approve.disabled = !rows.length || waiting.length > 0 || edits > 0;
    const approval = workflow.viaChat ? words.approveInChat : words.approve;
    approve.textContent = selected.length ? `${approval} (${selected.length})` : words.approveSelection;
    if (edits) send.hidden = false;
    else if (feedback.label.hidden) send.hidden = true;
    send.textContent = edits ? `${words.sendChanges} (${edits})` : words.sendChanges;
    send.disabled = !feedback.input.value.trim() && !edits;
  }

  async function submit(request) {
    const controls = panel.querySelectorAll("wa-button, wa-radio-group, input, textarea");
    for (const control of controls) control.disabled = true;
    notice.textContent = workflow.viaChat ? words.preparingChat : words.saving;
    const saved = await workflow.save(request);
    if (saved?.status === "CHAT_REQUIRED") {
      await sendDecisionToChat(footer, notice, words, value, request, workflow.send);
      return;
    }
    if (!saved) {
      notice.textContent = words.failed;
      for (const control of controls) control.disabled = false;
      refresh();
      return;
    }
    await showHandoff(footer, notice, words, handoff(saved, words), workflow.send);
  }

  if (editable) {
    changes.addEventListener("click", () => {
      const editing = feedback.label.hidden;
      feedback.label.hidden = send.hidden = !editing;
      approve.hidden = warning.hidden = editing;
      changes.textContent = editing ? words.closeChanges : words.revisions;
      changes.setAttribute("aria-expanded", String(editing));
      if (editing) feedback.input.focus();
    });
    feedback.input.addEventListener("input", refresh);
    approve.addEventListener("click", () => {
      const decisions = rows.map(({ decision }) => decision);
      const selected = decisions.filter((row) => row.run);
      void submit({ action: "approve", selected: selected.map((row) => row.id),
        recordings: selected.filter((row) => row.video === "yes").map((row) => row.id),
        declined_recordings: selected.filter((row) => row.video === "no").map((row) => row.id),
        skip_reasons: Object.fromEntries(decisions.filter((row) => !row.run && row.reason.trim())
          .map((row) => [row.id, row.reason.trim()])) });
    });
    send.addEventListener("click", () => {
      const edits = Object.fromEntries(rows.filter(({ decision }) => decision.edit).map(({ decision }) => [decision.id, decision.edit]));
      const text = feedback.input.value.trim();
      void submit({ action: "revise", ...(text ? { feedback: text } : {}), ...(Object.keys(edits).length ? { edits } : {}) });
    });
    actions.append(changes, pendingBadge, approve, send);
    if (workflow.viaChat) footer.append(node("p", words.viaChat, "review-meta-line"));
    footer.append(warning, feedback.label, actions, notice);
    refresh();
  } else if (value.decision) {
    const saved = value.decision;
    notice.textContent = { approve: words.approved, revise: words.changesSaved, cancel: words.cancelled }[saved.action];
    footer.append(notice);
    if (saved.feedback) footer.append(node("p", saved.feedback, "review-meta-line"));
  } else if (rows.length) {
    notice.textContent = words.chatOnly;
    footer.append(notice);
  }

  panel.append(header);
  if (details.childElementCount) panel.append(details);
  panel.append(cases, footer);
  container.append(panel);
}
