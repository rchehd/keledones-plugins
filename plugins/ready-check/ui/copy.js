import { icon } from "./icons.js";

const WORDS = {
  en: { copy: "Copy", copied: "Copied", select: "Selected: press Ctrl+C" },
  uk: { copy: "Скопіювати", copied: "Скопійовано", select: "Виділено: натисніть Ctrl+C" },
  ru: { copy: "Скопировать", copied: "Скопировано", select: "Выделено: нажмите Ctrl+C" },
};

function words() {
  const language = document.documentElement.lang.toLowerCase().split("-")[0];
  return WORDS[language] ?? WORDS.en;
}

async function write(text) {
  try {
    const timeout = new Promise((_, reject) => { setTimeout(() => reject(new Error("timeout")), 1200); });
    await Promise.race([navigator.clipboard.writeText(text), timeout]);
    return true;
  } catch {
    const area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    Object.assign(area.style, { position: "fixed", opacity: "0", pointerEvents: "none" });
    document.body.append(area);
    area.select();
    try {
      return document.execCommand("copy");
    } catch {
      return false;
    } finally {
      area.remove();
    }
  }
}

function selectText(target) {
  if (target instanceof HTMLTextAreaElement) {
    target.select();
    return;
  }

  const range = document.createRange();
  range.selectNodeContents(target);
  const selection = window.getSelection();
  selection.removeAllRanges();
  selection.addRange(range);
}

// Copies the target's text; when the host blocks the clipboard, selects it for a manual copy.
export function copyButton(target, text = () => target.textContent) {
  const labels = words();
  const control = document.createElement("wa-button");
  control.className = "copy-control";
  control.setAttribute("appearance", "plain");
  control.setAttribute("size", "s");
  const show = (name, label) => {
    control.replaceChildren(icon(name));
    control.setAttribute("title", label);
    control.setAttribute("aria-label", label);
  };
  show("copy", labels.copy);
  control.addEventListener("click", async () => {
    if (await write(text())) show("check", labels.copied);
    else {
      selectText(target);
      control.setAttribute("title", labels.select);
    }
    setTimeout(() => show("copy", labels.copy), 1800);
  });
  return control;
}

// A block heading with the copy control at its end, placed above the copied block.
export function copyHeading(heading, target, text) {
  const row = document.createElement("div");
  row.className = "copy-heading";
  row.append(heading, copyButton(target, text));
  return row;
}
