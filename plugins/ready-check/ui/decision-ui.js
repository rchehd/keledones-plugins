import { copyHeading } from "./copy.js";

export function node(tag, text, className) {
  const item = document.createElement(tag);
  if (text !== undefined) item.textContent = text;
  if (className) item.className = className;
  return item;
}

export function viewWords(translations, data) {
  const language = document.documentElement.lang.toLowerCase().split("-")[0];
  const defaults = Object.hasOwn(translations, language) ? translations[language] : translations.en;
  return mergeLabels(defaults, data.labels);
}

export function mergeLabels(defaults, custom) {
  const labels = { ...defaults, ...custom };
  for (const [key, value] of Object.entries(custom ?? {})) {
    if (typeof value === "object" && value) labels[key] = { ...defaults[key], ...value };
  }
  return labels;
}

export function button(text, className) {
  const control = node("wa-button", text, className);
  control.setAttribute("appearance", "outlined");
  control.setAttribute("variant", "neutral");
  control.setAttribute("type", "button");
  return control;
}

export function technicalDetails(label, body, heading = "h3") {
  const section = node("div", undefined, "report-technical");
  section.append(node(heading, label), body);
  return section;
}

// Lists the rows still blocking submission as links that reveal each row.
export function pendingRows(target, message, rows) {
  target.replaceChildren();
  if (!rows.length) return;
  target.append(`${message} `);
  rows.forEach((row, index) => {
    const jump = button(row.id, "decision-jump");
    jump.setAttribute("appearance", "plain");
    jump.setAttribute("variant", "brand");
    jump.setAttribute("size", "s");
    jump.addEventListener("click", () => row.reveal());
    target.append(index ? ", " : "", jump);
  });
}

export async function revealRow(card, field) {
  card.open = true;
  await card.updateComplete;
  (field ?? card).scrollIntoView({ block: "center" });
  field?.focus();
}

export function radioChoices(name, label, options, selected, change) {
  const choices = node("wa-radio-group", undefined, "review-decision");
  choices.setAttribute("label", label);
  choices.setAttribute("name", name);
  choices.setAttribute("orientation", "horizontal");
  choices.setAttribute("value", selected);
  for (const [value, caption] of options) {
    const option = node("wa-radio", caption);
    option.setAttribute("value", value);
    choices.append(option);
  }
  choices.addEventListener("change", () => change(choices.value));
  return choices;
}

export function decisionWorkflow(app, view, name, key) {
  const canSave = Boolean(view.handle && app?.getHostCapabilities()?.serverTools);
  const viaChat = Boolean(app && view.task && view.revision && !canSave);
  return {
    viaChat,
    save: (canSave || viaChat) && (async (payload) => {
      if (viaChat) return { status: "CHAT_REQUIRED" };
      const request = { name, arguments: { handle: view.handle, [key]: payload } };
      const reply = await app.callServerTool(request, { timeout: 10000 }).catch((error) =>
        error?.code === -32601 ? { structuredContent: { status: "CHAT_REQUIRED" } } : null);
      return reply?.isError ? null : reply?.structuredContent;
    }),
    send: async (text) => {
      const reply = await app.sendMessage({ role: "user", content: [{ type: "text", text }] },
        { timeout: 5000 }).catch(() => null);
      return Boolean(reply && !reply.isError);
    },
  };
}

// A saved report page cannot reach the agent, so its decisions are copied into the chat by hand.
export function chatWorkflow() {
  return { viaChat: true, save: async () => ({ status: "CHAT_REQUIRED" }), send: null };
}

export async function showHandoff(footer, notice, words, message, send) {
  const handedOff = send && await send(message);
  notice.textContent = handedOff ? words.sent : words.manual;
  footer.replaceChildren(notice);
  if (handedOff) return;
  const prompt = node("textarea", undefined, "review-message");
  prompt.value = message;
  prompt.readOnly = true;
  prompt.rows = 5;
  prompt.setAttribute("aria-label", words.manual);
  prompt.addEventListener("focus", () => {
    prompt.select();
    prompt.scrollTop = 0;
  });
  footer.replaceChildren(copyHeading(notice, prompt, () => message), prompt);
  if (send) prompt.focus();
}

export async function sendDecisionToChat(footer, notice, words, view, request, send) {
  const message = `${words.chatHandoff}\nTask: ${view.task}\nRound: ${view.data.round}\nView revision: ${view.revision}\n${JSON.stringify(request)}`;
  await showHandoff(footer, notice, { sent: words.chatSent, manual: words.chatManual }, message, send);
}
