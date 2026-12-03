import translations from "./proposals-labels.json";
import { copyHeading } from "./copy.js";
import { button, node, showHandoff, viewWords } from "./decision-ui.js";

function choice(text, change) {
  const input = node("wa-checkbox", text);
  input.addEventListener("change", () => change(input.checked));
  return { option: input, input };
}

function proposal(row, index, words, editable, saved, changed) {
  const card = node("wa-details", undefined, "review-proposal");
  card.dataset.type = row.type;
  const head = node("span", undefined, "review-summary review-proposal-head");
  head.slot = "summary";
  const type = node("wa-badge", words.types[row.type], "review-proposal-type");
  type.setAttribute("appearance", "outlined");
  type.setAttribute("variant", row.type === "ready-check-bug" ? "warning" : "neutral");
  head.append(node("strong", `${index + 1}. ${row.title}`, "review-title"), type);
  card.append(head);
  if (row.case) {
    const text = node("p", undefined, "review-description");
    text.append(node("span", `${words.case}: `, "review-meta-line"), row.case);
    if (row.evidence) text.append(" ", node("span", `${words.evidence}: ${row.evidence}`, "review-meta-line"));
    card.append(text);
  }
  if (row.text) {
    const text = node("pre", row.text, "review-proposal-text");
    card.append(copyHeading(node("p", [words.item, row.target].filter(Boolean).join(" · "), "review-meta-line"), text), text);
  }
  const state = { id: row.id, local: null, pr: false };
  const controls = node("fieldset", undefined, "review-decision review-proposal-actions");
  controls.setAttribute("aria-label", words.decision);
  const skipped = node("span", words.skipped, "review-meta-line review-proposal-skip");
  const toggles = {};
  const refresh = () => {
    const none = !state.local && !state.pr;
    skipped.hidden = !none;
    card.dataset.decided = String(!none);
    changed();
  };
  const options = [];
  if (row.type !== "ready-check-bug") {
    for (const scope of ["project", "global"]) {
      toggles[scope] = choice(words[scope], (checked) => {
        state.local = checked ? scope : null;
        for (const other of Object.keys(toggles)) toggles[other].input.checked = state.local === other;
        refresh();
      });
      options.push(toggles[scope]);
    }
  }
  const pr = choice(words.pr, (checked) => {
    state.pr = checked;
    refresh();
  });
  options.push(pr);
  controls.append(...options.map(({ option }) => option), skipped);
  if (saved || !editable) {
    for (const { input } of options) input.disabled = true;
    for (const scope of Object.keys(toggles)) toggles[scope].input.checked = saved?.local === scope;
    pr.input.checked = Boolean(saved?.pr);
    skipped.hidden = Boolean(saved);
  }
  card.append(controls);
  return { card, state };
}

function describe(row) {
  return `${row.id}: ${[row.local, row.pr ? "PR" : ""].filter(Boolean).join(" + ")}`;
}

function handoff(saved, words) {
  const lines = [words.handoff, `Snapshot: ${saved.snapshot}`, `View revision: ${saved.revision}`];
  lines.push(...saved.rows.map(describe), `Skipped: ${saved.skipped.join(", ") || "—"}`);
  return lines.join("\n");
}

function chatMessage(view, rows, words) {
  const lines = [words.chatHandoff, `Snapshot: ${view.data.snapshot}`, `View revision: ${view.revision}`];
  return [...lines, JSON.stringify({ action: "decide", rows })].join("\n");
}

export function renderProposals(container, value, workflow) {
  const { data } = value;
  const words = viewWords(translations, data);
  const panel = node("section", undefined, "qa-panel review-panel");
  const header = node("header", undefined, "review-header");
  const heading = node("div", undefined, "review-heading");
  heading.append(node("h1", data.title || words.title));
  header.append(heading, node("p", `${words.proposals}: ${data.proposals.length}`, "review-meta-line"));
  const list = node("section", undefined, "review-findings");
  list.setAttribute("aria-label", words.proposals);
  const saved = new Map(value.decision?.rows.map((row) => [row.id, row]) || []);
  const editable = Boolean(workflow.save) && !value.decision;
  const footer = node("footer", undefined, "review-footer");
  const notice = node("p", "", "review-meta-line");
  notice.role = "status";
  const submit = button(words.save, "review-submit");
  submit.setAttribute("variant", "brand");
  submit.setAttribute("appearance", "accent");
  const rows = data.proposals.map((row, index) => proposal(row, index, words, editable, saved.get(row.id), refresh));
  list.append(...rows.map(({ card }) => card));
  panel.append(header, list, footer);
  container.append(panel);

  function decisions() {
    return rows.map(({ state }) => state).filter((row) => row.local || row.pr);
  }

  function refresh() {
    submit.textContent = `${words.save} (${decisions().length})`;
  }

  if (value.decision) {
    void showHandoff(footer, notice, words, handoff(value.decision, words));
  } else if (editable) {
    footer.append(node("p", words.note, "review-meta-line"), submit, notice);
    refresh();
    submit.addEventListener("click", async () => {
      const controls = list.querySelectorAll("input");
      for (const control of [submit, ...controls]) control.disabled = true;
      notice.textContent = words.saving;
      const payload = decisions().map(({ id, local, pr }) => ({ id, local, pr }));
      const decision = await workflow.save(payload);
      if (decision?.status === "CHAT_REQUIRED") {
        await showHandoff(footer, notice, { sent: words.chatSent, manual: words.chatManual }, chatMessage(value, payload, words), workflow.send);
        return;
      }
      if (!decision) {
        notice.textContent = words.failed;
        for (const control of [submit, ...controls]) control.disabled = false;
        return;
      }
      await showHandoff(footer, notice, words, handoff(decision, words), workflow.send);
    });
  } else {
    notice.textContent = words.chatOnly;
    footer.append(notice);
  }
}
