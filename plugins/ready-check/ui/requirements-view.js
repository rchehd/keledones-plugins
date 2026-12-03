import translations from "./requirements-labels.json";
import { button, node, radioChoices, sendDecisionToChat, showHandoff, technicalDetails, viewWords } from "./decision-ui.js";
import { icon } from "./icons.js";

// Display-only preview of the IDs the agent assigns to added requirements.
function nextIds(criteria) {
  const numbered = criteria.map((row) => /^(.*?)(\d+)$/.exec(row.id)).filter(Boolean);
  const last = numbered.at(-1);
  const prefix = last ? last[1] : "RC-";
  const width = last ? last[2].length : 3;
  const start = Math.max(0, ...numbered.map((match) => Number(match[2]))) + 1;
  return (index) => prefix + String(start + index).padStart(width, "0");
}

export function renderRequirements(main, value, workflow) {
  const words = viewWords(translations, value.data);
  const panel = node("section", undefined, "qa-panel review-panel");
  const heading = node("header", undefined, "review-header");
  heading.append(node("h1", value.data.title || words.title),
    node("p", `${words.revision} ${value.data.requirements_revision} · ${words.count} ${value.data.criteria.length}`, "review-meta-line"),
    node("p", words.intro, "review-meta-line"));
  panel.append(heading);
  const list = node("section", undefined, "review-findings");
  const saved = new Map((value.decision?.rows || []).map((row) => [row.id, row]));
  const editable = Boolean(workflow.save) && !value.decision;
  const choices = [];
  const additions = [];
  const footer = node("footer", undefined, "review-footer");
  const notice = node("p", "", "review-meta-line");
  notice.role = "status";
  const submit = button(words.submit, "review-submit");
  submit.setAttribute("variant", "brand");
  submit.setAttribute("appearance", "accent");
  const pending = node("wa-badge", "0", "review-pending");
  pending.setAttribute("variant", "warning");
  pending.setAttribute("pill", "");
  pending.setAttribute("aria-label", words.undecided);
  function refresh() {
    const selected = choices.filter((choice) => choice.action);
    pending.textContent = String(choices.length - selected.length);
    pending.hidden = selected.length === choices.length;
    const edited = (choice) => choice.action === "edit" && choice.title.trim() &&
      (choice.title.trim() !== choice.original.title || choice.expected.trim() !== choice.original.expected);
    const invalid = selected.some((choice) => choice.action === "edit" && !edited(choice));
    const changed = selected.some((choice) => choice.action === "reject" || edited(choice)) ||
      additions.some((input) => input.value.trim());
    submit.disabled = invalid || !(changed || selected.length === choices.length && selected.length > 0);
  }
  for (const criterion of value.data.criteria) {
    const card = node("wa-details", undefined, "review-finding");
    const summary = node("span", undefined, "review-summary");
    summary.slot = "summary";
    const title = node("span", undefined, "review-headline");
    title.append(node("span", criterion.id, "review-id"), " ", node("strong", criterion.title, "review-title"));
    const clarity = node("wa-badge", words[criterion.clarity], "review-clarity");
    clarity.setAttribute("appearance", "outlined");
    clarity.setAttribute("variant", "neutral");
    summary.append(title, clarity);
    const header = node("div", undefined, "review-body");
    if (criterion.expected) header.append(node("strong", words.expected), node("p", criterion.expected));
    const body = node("div", undefined, "report-technical-body");
    for (const key of ["context", "source", "verification"]) {
      if (criterion[key]) body.append(node("strong", words[key]), node("p", criterion[key]));
    }
    if (body.childElementCount) header.append(technicalDetails(words.details, body, "strong"));
    const choice = { id: criterion.id, action: "", reason: "", title: criterion.title, expected: criterion.expected || "" };
    choice.original = { title: choice.title.trim(), expected: choice.expected.trim() };
    choices.push(choice);
    if (editable) {
      const reason = node("textarea");
      reason.maxLength = 4000;
      reason.rows = 2;
      const reasonLabel = node("label", words.reason, "review-reason");
      reasonLabel.hidden = true;
      reasonLabel.append(reason);
      const editor = node("div", undefined, "requirements-editor");
      editor.hidden = true;
      for (const [key, caption] of [["title", words.editTitle], ["expected", words.expected]]) {
        const field = node("textarea");
        field.maxLength = 4000;
        field.rows = key === "title" ? 1 : 2;
        field.value = choice[key];
        field.addEventListener("input", () => { choice[key] = field.value; refresh(); });
        const label = node("label", caption, "review-reason");
        label.append(field);
        editor.append(label);
      }
      const options = [["accept", words.accept], ["edit", words.edit], ["reject", words.reject], ["", words.undecided]];
      choice.group = radioChoices(criterion.id, criterion.id, options, "", (action) => {
        choice.action = action;
        reasonLabel.hidden = action !== "reject";
        editor.hidden = action !== "edit";
        refresh();
      });
      reason.addEventListener("input", () => { choice.reason = reason.value; });
      header.append(choice.group, reasonLabel, editor);
    } else if (saved.has(criterion.id)) {
      const item = saved.get(criterion.id);
      const detail = item.action === "edit" ? [item.title, item.expected].filter(Boolean).join(" — ") : item.reason;
      header.append(node("p", words[item.action] + (detail ? `: ${detail}` : ""), "review-meta-line"));
    }
    card.append(summary, header);
    list.append(card);
  }
  panel.append(list);
  if (editable) {
    const approveAll = button(words.approveAll, "qa-action");
    approveAll.addEventListener("click", () => {
      for (const choice of choices) {
        choice.group.value = "accept";
        choice.group.dispatchEvent(new Event("change", { bubbles: true }));
      }
    });
    const additionArea = node("div", undefined, "requirements-additions");
    const idFor = nextIds(value.data.criteria);
    const renumber = () => additionArea.querySelectorAll(".review-id").forEach((id, index) => { id.textContent = idFor(index); });
    const add = button(words.add, "qa-action");
    add.addEventListener("click", () => {
      const item = node("div", undefined, "requirements-addition");
      const head = node("div", undefined, "requirements-addition-head");
      const title = node("span", undefined, "review-headline");
      title.append(node("span", idFor(additions.length), "review-id"), " ", node("strong", words.addition, "review-title"));
      const remove = node("wa-button", undefined, "requirements-addition-remove");
      remove.setAttribute("appearance", "plain");
      remove.setAttribute("size", "small");
      remove.setAttribute("aria-label", words.remove);
      remove.title = words.remove;
      remove.append(icon("remove"));
      const input = node("textarea");
      input.maxLength = 4000;
      input.rows = 2;
      input.setAttribute("aria-label", words.addition);
      additions.push(input);
      input.addEventListener("input", refresh);
      remove.addEventListener("click", () => {
        additions.splice(additions.indexOf(input), 1);
        item.remove();
        renumber();
        refresh();
      });
      head.append(title, remove);
      item.append(head, input);
      additionArea.append(item);
      input.focus();
    });
    submit.addEventListener("click", async () => {
      const request = { action: "decide", rows: choices.filter((choice) => choice.action).map((choice) => ({
        id: choice.id, action: choice.action, reason: choice.action === "reject" ? choice.reason.trim() : "",
        ...(choice.action === "edit" ? { title: choice.title.trim(), expected: choice.expected.trim() } : {}) })),
      additions: additions.map((input) => input.value.trim()).filter(Boolean) };
      const controls = panel.querySelectorAll("wa-button, wa-radio-group, input, textarea");
      controls.forEach((control) => { control.disabled = true; });
      notice.textContent = workflow.viaChat ? words.preparingChat : words.saving;
      const decision = await workflow.save(request);
      if (decision?.status === "CHAT_REQUIRED") {
        await sendDecisionToChat(footer, notice, words, value, request, workflow.send);
      } else if (decision?.action === "decide") {
        const message = `${words.handoff}\nTask: ${value.task}\nRound: ${value.data.round}\nView revision: ${value.revision}\n${JSON.stringify(request)}`;
        await showHandoff(footer, notice, words, message, workflow.send);
      } else {
        controls.forEach((control) => { control.disabled = false; });
        notice.textContent = words.failed;
        refresh();
      }
    });
    const actions = node("div", undefined, "review-actions");
    actions.append(approveAll, add);
    footer.append(additionArea, actions);
    if (workflow.viaChat) footer.append(node("p", words.viaChat, "review-meta-line"));
    footer.append(pending, submit, notice);
    refresh();
  } else if (value.decision) {
    const message = `${words.handoff}\nTask: ${value.task}\nRound: ${value.data.round}\nView revision: ${value.revision}\n${JSON.stringify(value.decision)}`;
    void showHandoff(footer, notice, words, message);
  }
  panel.append(footer);
  main.append(panel);
}
