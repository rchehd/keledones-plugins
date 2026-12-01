import translations from "./qa-plan-labels.json";
import { button, indicator, node, radioChoices, sendDecisionToChat, showHandoff } from "./decision-ui.js";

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

function scenario(row, words, common, editable, saved, refresh) {
  const card = node("details", undefined, "review-finding qa-plan-scenario");
  card.dataset.required = String(row.required);
  const summary = node("summary");
  const mark = node("span", undefined, "review-severity");
  mark.setAttribute("aria-hidden", "true");
  const headline = node("span", undefined, "review-headline");
  headline.append(node("span", row.id, "review-id"));
  if (row.title) headline.append(" ", node("strong", row.title, "review-title"));
  const badge = node("span", words.needsDecision, "qa-plan-badge");
  badge.hidden = true;
  headline.append(" ", badge);
  const status = node("span", undefined, "review-choice");
  summary.append(mark, headline, status, indicator());

  const body = node("div", undefined, "review-body");
  const summaryBits = [common.scenarioKinds[row.kind], common.scenarioCategories[row.category], row.role,
    Array.isArray(row.requirements) ? row.requirements.join(", ") : row.requirements].filter(Boolean);
  if (summaryBits.length) body.append(node("p", summaryBits.join(" · "), "review-meta-line"));
  for (const [label, value] of [[words.risk, row.risk], [words.environment, row.environment],
    [words.preconditions, row.preconditions], [words.execution, row.execution], [words.testData, row.test_data],
    [words.cleanup, row.cleanup], [common.expected, row.expected], [words.evidence, row.evidence]]) fact(body, label, value);
  fact(body, words.steps, row.steps, true);
  if (row.required_reason) body.append(node("p", row.required_reason, "review-meta-line"));

  const approved = saved?.action === "approve";
  const decision = { id: row.id, run: !approved || saved.selected.includes(row.id),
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

export function renderQAPlan(container, value, common, workflow) {
  const { data } = value;
  const language = document.documentElement.lang.toLowerCase().split("-")[0];
  const words = Object.hasOwn(translations, language) ? translations[language] : translations.en;
  const panel = node("section", undefined, "qa-panel review-panel qa-plan-panel");
  const header = node("header", undefined, "review-header");
  const caption = `${common.round} ${data.round} · ${words.revision} ${data.qa_plan_revision} · ${words.scenarios} ${data.scenarios.length}`;
  header.append(node("h1", data.title || words.title), node("p", caption, "review-meta-line"));

  const details = node("section", undefined, "qa-plan-details");
  fact(details, common.presentation.coverage, data.coverage);
  fact(details, common.presentation.limitations, data.limitations);
  fact(details, words.charter, data.charter);
  const cases = node("section", undefined, "review-findings");
  cases.setAttribute("aria-label", words.scenarios);
  const editable = Boolean(workflow.save) && !value.decision;
  const rows = data.scenarios.map((row) => scenario(row, words, common, editable, value.decision, refresh));
  if (!rows.length) cases.append(node("p", words.empty, "review-meta-line"));
  cases.append(...rows.map(({ card }) => card));

  const footer = node("footer", undefined, "review-footer");
  const notice = node("p", "", "review-meta-line");
  notice.role = "status";
  const warning = node("p", "", "review-meta-line");
  const actions = node("div", undefined, "qa-plan-actions");
  const approve = button(words.approve, "review-submit");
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
    warning.replaceChildren();

    if (waiting.length) {
      warning.append(`${message} `);
      waiting.forEach((row, index) => {
        const jump = button(row.id, "qa-plan-jump");
        jump.addEventListener("click", () => rows.find(({ decision }) => decision === row).reveal());
        warning.append(index ? ", " : "", jump);
      });
    }

    for (const row of rows) {
      const needs = waiting.includes(row.decision);
      row.card.classList.toggle("needs-decision", needs);
      row.badge.hidden = !needs;
    }
    approve.disabled = !rows.length || waiting.length > 0;
    approve.textContent = selected.length ? `${words.approve} (${selected.length})` : words.approveSelection;
    send.disabled = !feedback.input.value.trim();
  }

  async function submit(request) {
    const controls = panel.querySelectorAll("button, input, textarea");
    for (const control of controls) control.disabled = true;
    notice.textContent = words.saving;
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
    send.addEventListener("click", () => void submit({ action: "revise", feedback: feedback.input.value.trim() }));
    actions.append(changes, approve, send);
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
