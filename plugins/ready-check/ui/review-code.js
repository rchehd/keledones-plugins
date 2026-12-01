import highlighter from "highlight.js/lib/core";
import bash from "highlight.js/lib/languages/bash";
import css from "highlight.js/lib/languages/css";
import dart from "highlight.js/lib/languages/dart";
import go from "highlight.js/lib/languages/go";
import javascript from "highlight.js/lib/languages/javascript";
import json from "highlight.js/lib/languages/json";
import php from "highlight.js/lib/languages/php";
import python from "highlight.js/lib/languages/python";
import typescript from "highlight.js/lib/languages/typescript";
import xml from "highlight.js/lib/languages/xml";
import yaml from "highlight.js/lib/languages/yaml";

for (const [language, grammar] of Object.entries({ bash, css, dart, go, javascript, json, php, python, typescript, xml, yaml })) {
  highlighter.registerLanguage(language, grammar);
}

const languages = new Map(Object.entries({ cjs: "javascript", css: "css", dart: "dart", go: "go", html: "xml",
  js: "javascript", json: "json", jsx: "javascript", mjs: "javascript", php: "php", phtml: "php", py: "python",
  sh: "bash", ts: "typescript", tsx: "typescript", xml: "xml", yaml: "yaml", yml: "yaml" }));
const hunk = /^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@/;

function parseDiff(lines) {
  const hasHunks = lines.some((line) => hunk.test(line));
  if (!hasHunks && !lines.some((line) => /^[+-][ \t]/.test(line))) return null;

  let before = null;
  let after = null;
  const rows = [];
  for (const line of lines) {
    const header = line.match(hunk);
    if (header) {
      before = Number(header[1]);
      after = Number(header[2]);
      if (rows.length) rows.push({ kind: "hunk", text: "⋯", title: line });
      continue;
    }
    if (hasHunks && line.startsWith("diff --git ")) before = after = null;
    if (hasHunks && before === null) continue;
    if (line.startsWith("\\ No newline")) {
      rows.push({ kind: "hunk", text: line });
      continue;
    }

    const marker = line[0];
    const kind = marker === "+" ? "added" : marker === "-" ? "removed" : "context";
    const text = kind !== "context" || marker === " " ? line.slice(1) : line;
    rows.push({ kind, text, before: kind === "added" ? null : before, after: kind === "removed" ? null : after });
    if (before !== null && kind !== "added") before++;
    if (after !== null && kind !== "removed") after++;
  }
  return rows;
}

function splitRows(diff) {
  const before = [];
  const after = [];
  let removed = [];
  let added = [];
  function flush() {
    const count = Math.max(removed.length, added.length);
    for (let index = 0; index < count; index++) {
      before.push(removed[index] ?? null);
      after.push(added[index] ?? null);
    }
    removed = [];
    added = [];
  }
  for (const row of diff) {
    if (row.kind === "removed") removed.push(row);
    else if (row.kind === "added") added.push(row);
    else {
      flush();
      before.push(row);
      after.push(row);
    }
  }
  flush();
  return { before, after };
}

function codePane(rows, side, caption, language, withDiff) {
  const pre = document.createElement("pre");
  pre.tabIndex = 0;
  pre.setAttribute("aria-label", caption);
  const code = document.createElement("code");
  code.className = "review-code-content";
  for (const row of rows) {
    const line = document.createElement("span");
    line.className = "review-code-line";
    line.dataset.change = row?.kind ?? "empty";
    if (row?.title) line.title = row.title;
    if (withDiff) {
      const gutter = document.createElement("span");
      gutter.className = "review-code-gutter";
      const number = side ? row?.[side] : row?.after ?? row?.before;
      const sign = row?.kind === "added" ? "+" : row?.kind === "removed" ? "−" : "";
      gutter.textContent = `${number ?? ""}${sign ? " " + sign : "  "}`;
      gutter.setAttribute("aria-hidden", "true");
      line.append(gutter);
    }
    const content = document.createElement("span");
    const text = row?.text || "";
    if (language && row?.kind !== "hunk" && text.length <= 2048) {
      content.innerHTML = highlighter.highlight(text, { language, ignoreIllegals: true }).value;
    } else {
      content.textContent = text;
    }
    line.append(content, "\n");
    code.append(line);
  }
  pre.append(code);
  return pre;
}

export function reviewCode(snippet, file, words) {
  const code = document.createElement("div");
  code.className = "review-code";
  const language = languages.get(typeof file === "string" ? file.split(".").at(-1).toLowerCase() : "");
  const lines = snippet.replaceAll("\r\n", "\n").replace(/\n$/, "").split("\n");
  const diff = parseDiff(lines);
  const unified = codePane(diff ?? lines.map((text) => ({ text, kind: "context" })), "", words.snippet, language, Boolean(diff));
  code.append(unified);
  if (!diff) return code;

  unified.className = "review-code-unified";
  const split = document.createElement("div");
  split.className = "review-code-split";
  for (const [side, rows] of Object.entries(splitRows(diff))) {
    const pane = document.createElement("div");
    const label = document.createElement("div");
    label.className = "review-code-label";
    label.textContent = words[side];
    pane.append(label, codePane(rows, side, words[side], language, true));
    split.append(pane);
  }
  code.append(split);
  return code;
}
