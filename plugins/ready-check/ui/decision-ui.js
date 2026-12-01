export function node(tag, text, className) {
  const item = document.createElement(tag);
  if (text !== undefined) item.textContent = text;
  if (className) item.className = className;
  return item;
}

export function viewWords(translations, data) {
  if (data.labels) return data.labels;
  const language = document.documentElement.lang.toLowerCase().split("-")[0];
  return Object.hasOwn(translations, language) ? translations[language] : translations.en;
}

export function button(text, className) {
  const control = node("button", text, className);
  control.type = "button";
  return control;
}

export function indicator() {
  const chevron = node("span", undefined, "qa-chevron");
  chevron.setAttribute("aria-hidden", "true");
  return chevron;
}

export function radioChoices(name, label, options, selected, change) {
  const choices = node("fieldset", undefined, "review-decision");
  choices.setAttribute("aria-label", label);
  for (const [value, caption] of options) {
    const option = node("label");
    const input = node("input");
    input.type = "radio";
    input.name = name;
    input.value = value;
    input.checked = value === selected;
    option.append(input, node("span", caption));
    choices.append(option);
  }
  choices.addEventListener("change", (event) => change(event.target.value));
  return choices;
}

export async function showHandoff(footer, notice, words, message, send) {
  const sent = send && await send(message);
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

export async function sendDecisionToChat(footer, notice, words, view, request, send) {
  const message = `${words.chatHandoff}\nTask: ${view.task}\nRound: ${view.data.round}\nView revision: ${view.revision}\n${JSON.stringify(request)}`;
  await showHandoff(footer, notice, { sent: words.chatSent, manual: words.chatManual }, message, send);
}
