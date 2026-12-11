import translations from "./settings-labels.json";
import { button, node, radioChoices, showHandoff, viewWords } from "./decision-ui.js";
import { icon } from "./icons.js";

const CHOICES = { browser: ["ask", "visible", "background"], qaQuestions: ["always", "offer", "off"],
  qaVideo: ["failures-and-marked", "failures", "marked", "all"] };
const SWITCHES = ["remind", "captureTasks"];
const WRITING_CHOICES = { valeSource: ["auto", "project", "ready-check", "off"], valeStyle: ["google", "microsoft"] };

function settingRow(label, hint, control, kind = "") {
  const row = node("div", undefined, `settings-row ${kind}`.trim());
  const text = node("div", undefined, "settings-text");
  text.append(node("strong", label));
  if (hint) text.append(node("p", hint, "review-meta-line"));
  if (kind === "is-switch") row.append(control, text);
  else row.append(text);
  if (control && kind !== "is-switch") row.append(control);
  return row;
}

function group(title, rows, open = false) {
  const section = node("wa-details", undefined, "review-finding settings-group");
  section.open = open;
  const summary = node("span", title, "settings-group-title");
  summary.slot = "summary";
  const body = node("div", undefined, "settings-group-body");
  body.append(...rows);
  section.append(summary, body);
  return section;
}

function segmented(name, label, options, selected, change) {
  const choices = radioChoices(name, label, options, selected, change);
  choices.classList.add("settings-segmented");
  choices.querySelectorAll("wa-radio").forEach((option) => option.setAttribute("appearance", "button"));
  return choices;
}

function toggle(label, checked, change) {
  const control = node("wa-switch");
  control.checked = checked;
  control.append(node("span", label, "settings-sr"));
  control.addEventListener("change", () => change(control.checked));
  return control;
}

function iconButton(name, label, className) {
  const control = node("wa-button", undefined, className);
  control.setAttribute("appearance", "plain");
  control.setAttribute("size", "small");
  control.setAttribute("aria-label", label);
  control.title = label;
  control.append(icon(name));
  return control;
}

function textArea(value, label, rows = 3) {
  const area = node("textarea");
  area.value = value;
  area.rows = rows;
  area.setAttribute("aria-label", label);
  return area;
}

function mustBox(label, checked) {
  const box = node("wa-checkbox", label);
  box.checked = checked;
  return box;
}

export function renderSettings(main, value, workflow, status = "") {
  const words = viewWords(translations, value.data);
  const data = value.data;
  const editable = Boolean(workflow.save || workflow.viaChat);
  const changes = new Map();
  const templates = new Map();
  const ruleEdits = new Map();
  const additions = [];
  let profiles;
  let phpstorm;
  const panel = node("section", undefined, "qa-panel review-panel settings-panel");
  const heading = node("header", undefined, "review-header");
  heading.append(node("h1", words.title), node("p", words.intro, "review-meta-line"));
  const footer = node("footer", undefined, "review-footer");
  const notice = node("p", status, "review-meta-line");
  notice.role = "status";
  const pending = node("wa-badge", "0", "review-pending");
  pending.setAttribute("variant", "warning");
  pending.setAttribute("pill", "");
  pending.setAttribute("aria-label", words.unsaved);
  const save = button(words.save, "review-submit");
  save.setAttribute("variant", "brand");
  save.setAttribute("appearance", "accent");

  const addedRules = () => additions.filter((item) => item.area.value.trim());
  function refresh() {
    const count = changes.size + templates.size + ruleEdits.size + addedRules().length + (profiles ? 1 : 0) +
      (phpstorm ? 1 : 0);
    pending.textContent = String(count);
    pending.hidden = !count;
    save.disabled = !count;
  }

  function change(key, next) {
    if (next === data[key]) changes.delete(key);
    else changes.set(key, { key, value: next });
    refresh();
  }

  function choiceRows(choices) {
    return Object.entries(choices).map(([key, options]) => {
      const text = words.settings[key];
      return settingRow(text.label, text.hint, segmented(key, text.label,
        options.map((option) => [option, text[option]]), data[key], (next) => change(key, next)));
    });
  }

  const checks = choiceRows(CHOICES);
  const writing = choiceRows(WRITING_CHOICES);
  const config = words.settings.valeConfigPath;
  const configPath = node("wa-input");
  configPath.value = data.valeConfigPath;
  configPath.setAttribute("label", config.label);
  configPath.addEventListener("input", () => change("valeConfigPath", configPath.value.trim()));
  writing.push(settingRow(config.label, config.hint, configPath));

  const assistant = SWITCHES.map((key) => {
    const text = words.settings[key];
    return settingRow(text.label, text.hint, toggle(text.label, data[key], (next) => {
      if (next === data[key]) changes.delete(key);
      else changes.set(key, { key, value: next });
      refresh();
    }), "is-switch");
  });
  const install = words.settings.install;
  assistant.push(settingRow(install.label, install.hint, segmented("install", install.label,
    ["ask", "auto", "never"].map((option) => [option, install[option]]), data.install, (next) => {
      if (next === data.install) changes.delete("install");
      else changes.set("install", { key: "install", value: next });
      refresh();
    })));

  const templateRows = Object.entries(words.templates).map(([key, label]) => {
    const current = data.templates[key];
    const area = textArea(current.content, label, Math.min(8, Math.max(2, current.content.split("\n").length)));
    const now = node("p", `${words.templateNow} ${words.templateSources[current.source] ?? current.source}`,
      "review-meta-line");
    const reset = button(words.useDefault, "qa-action");
    reset.setAttribute("size", "small");
    reset.hidden = current.source !== "project";
    area.addEventListener("input", () => {
      if (area.value.trim() === current.content.trim() || !area.value.trim()) templates.delete(key);
      else templates.set(key, { key, content: area.value });
      refresh();
    });
    reset.addEventListener("click", () => {
      const resetting = !area.disabled;
      area.disabled = resetting;
      area.value = current.content;
      reset.textContent = resetting ? words.cancel : words.useDefault;
      now.textContent = resetting ? words.resetPending :
        `${words.templateNow} ${words.templateSources[current.source] ?? current.source}`;
      if (resetting) templates.set(key, { key, reset: true });
      else templates.delete(key);
      refresh();
    });
    const control = node("div", undefined, "settings-template");
    const meta = node("div", undefined, "settings-template-meta");
    meta.append(now, reset);
    control.append(area, meta);
    return settingRow(label, words.templateHint, control);
  });

  const ide = words.settings.phpstormMcp;
  const connected = Boolean(data.phpstormMcp || data.phpstormPending);
  const ideRow = settingRow(ide.label, data.phpstormPending ? ide.pending : ide.hint, toggle(ide.label, connected, (next) => {
    phpstorm = next === connected ? undefined : (next ? "connect" : "disconnect");
    refresh();
  }), "is-switch");

  const original = JSON.stringify(data.profiles);
  const chosen = new Map(data.profiles.map((item) => [item.profile, { ...item }]));
  const names = new Map(data.profileOptions.map((option) => [option.id, option]));
  const picker = node("wa-select", undefined, "settings-profiles");
  picker.multiple = true;
  picker.setAttribute("aria-label", words.profilesLabel);
  picker.setAttribute("with-clear", "");
  for (const option of [...data.profileOptions].sort((a, b) => a.name.localeCompare(b.name))) {
    const item = node("wa-option", option.name);
    item.value = option.id;
    picker.append(item);
  }
  picker.value = [...chosen.keys()];
  const runnerRows = node("div", undefined, "settings-runners");
  function profileRows() {
    runnerRows.replaceChildren(...[...chosen.values()].map((item) => {
      const name = names.get(item.profile)?.name ?? item.profile;
      const folder = node("wa-input", undefined, "settings-application");
      folder.setAttribute("label", words.application);
      folder.setAttribute("hint", words.applicationHint);
      folder.setAttribute("size", "small");
      folder.value = item.application;
      folder.placeholder = ".";
      folder.disabled = !editable;
      folder.addEventListener("input", () => {
        item.application = folder.value.trim() || ".";
        trackProfiles();
      });
      const runner = node("wa-select", undefined, "settings-runner");
      runner.setAttribute("label", words.runner);
      runner.setAttribute("hint", words.runnerHint);
      runner.setAttribute("size", "small");
      const fallback = names.get(item.profile)?.runner;
      for (const option of data.runners) {
        const entry = node("wa-option", option === fallback ? `${option} (${words.defaultMark})` : option);
        entry.value = option;
        runner.append(entry);
      }
      runner.value = item.runner;
      runner.disabled = !editable;
      runner.addEventListener("change", () => {
        item.runner = runner.value;
        trackProfiles();
      });
      const fields = node("div", undefined, "settings-profile-fields");
      fields.append(folder, runner);
      const row = node("div", undefined, "settings-row settings-profile");
      row.append(node("strong", name), fields);
      return row;
    }));
  }
  function trackProfiles() {
    const next = [...chosen.values()];
    profiles = next.length && JSON.stringify(next) !== original ? next : undefined;
    refresh();
  }
  picker.addEventListener("change", () => {
    const selected = new Set(picker.value);
    for (const id of [...chosen.keys()]) if (!selected.has(id)) chosen.delete(id);
    for (const id of selected) {
      if (!chosen.has(id)) chosen.set(id, { profile: id, runner: names.get(id)?.runner ?? "local", application: "." });
    }
    profileRows();
    trackProfiles();
  });
  profileRows();
  const profileGroup = [settingRow(words.profilesLabel, words.profilesHint, picker), runnerRows];

  const ruleList = node("div", undefined, "settings-rules");
  for (const rule of data.rules) {
    const row = node("div", undefined, "settings-row settings-rule");
    const text = node("div", undefined, "settings-text");
    const meta = [words.ruleSources[rule.source] ?? rule.source, rule.must ? words.mustShort : ""].filter(Boolean);
    text.append(node("strong", rule.text), node("p", meta.join(" · "), "review-meta-line"));
    row.append(text);
    if (rule.editable && editable) {
      const actions = node("div", undefined, "settings-rule-actions");
      const edit = iconButton("edit", words.edit, "settings-rule-edit");
      const remove = iconButton("remove", words.delete, "settings-rule-delete");
      const editor = node("div", undefined, "settings-rule-editor");
      const area = textArea(rule.text, words.edit, 2);
      const must = mustBox(words.mustRule, rule.must);
      editor.append(area, must);
      editor.hidden = true;
      const sync = () => {
        const next = area.value.trim();
        if (!editor.hidden && next && (next !== rule.text || must.checked !== rule.must)) {
          ruleEdits.set(rule, { action: "replace", source: rule.source, text: rule.text, new: next, must: must.checked });
        } else if (!row.classList.contains("is-removed")) {
          ruleEdits.delete(rule);
        }
        refresh();
      };
      area.addEventListener("input", sync);
      must.addEventListener("change", sync);
      edit.addEventListener("click", () => {
        editor.hidden = !editor.hidden;
        if (!editor.hidden) area.focus();
        sync();
      });
      remove.addEventListener("click", () => {
        const removed = row.classList.toggle("is-removed");
        remove.replaceChildren(icon(removed ? "undo" : "remove"));
        remove.title = removed ? words.restore : words.delete;
        remove.setAttribute("aria-label", remove.title);
        edit.disabled = removed;
        editor.hidden = true;
        if (removed) ruleEdits.set(rule, { action: "remove", source: rule.source, text: rule.text });
        else ruleEdits.delete(rule);
        refresh();
      });
      actions.append(edit, remove);
      row.append(actions, editor);
    }
    ruleList.append(row);
  }
  const ruleGroup = [ruleList];
  if (editable) {
    const addArea = node("div", undefined, "settings-rule-additions");
    const add = button(words.addRule, "qa-action");
    add.setAttribute("size", "small");
    add.addEventListener("click", () => {
      const item = node("div", undefined, "settings-row settings-rule");
      const area = textArea("", words.newRule, 2);
      const must = mustBox(words.mustRule, false);
      const remove = iconButton("remove", words.delete, "settings-rule-delete");
      const entry = { area, must };
      additions.push(entry);
      area.addEventListener("input", refresh);
      remove.addEventListener("click", () => {
        additions.splice(additions.indexOf(entry), 1);
        item.remove();
        refresh();
      });
      const editor = node("div", undefined, "settings-rule-editor");
      editor.append(area, must);
      const actions = node("div", undefined, "settings-rule-actions");
      actions.append(remove);
      item.append(node("strong", words.newRule), actions, editor);
      addArea.append(item);
      area.focus();
    });
    ruleGroup.push(addArea, add);
  }
  if (data.rules.some((rule) => !rule.editable)) ruleGroup.push(node("p", words.rulesHint, "review-meta-line"));

  const body = node("div", undefined, "review-findings settings-body");
  body.append(group(words.groups.checks, checks, true), group(words.groups.assistant, assistant),
    group(words.groups.writing, writing), group(words.groups.templates, templateRows),
    group(words.groups.profiles, profileGroup),
    group(words.groups.rules, ruleGroup), group(words.groups.integrations, [ideRow]));
  panel.append(heading, body);
  const controls = () => panel.querySelectorAll("wa-radio-group, wa-switch, wa-select, wa-checkbox, wa-button, wa-input, textarea");

  if (editable) {
    save.addEventListener("click", async () => {
      const added = addedRules().map((item) => ({ action: "add", new: item.area.value.trim(), must: item.must.checked }));
      const request = { changes: [...changes.values()], templates: [...templates.values()],
        rules: [...ruleEdits.values(), ...added], ...(profiles ? { profiles } : {}), ...(phpstorm ? { phpstorm } : {}) };
      const newProfiles = (profiles ?? []).filter((item) => !data.profiles.some((old) => old.profile === item.profile));
      controls().forEach((control) => { control.disabled = true; });
      save.disabled = true;
      notice.textContent = words.saving;
      const reply = workflow.save ? await workflow.save(request) : { status: "CHAT_REQUIRED" };
      if (reply?.data) {
        main.replaceChildren();
        renderSettings(main, { ...value, ...reply, handle: value.handle }, workflow, words.saved);
        const asks = [];
        if (request.phpstorm === "connect") asks.push(words.phpstormHandoff);
        if (newProfiles.length) {
          asks.push(`${words.profilesHandoff} ${newProfiles.map((item) =>
            `${item.profile}:${item.runner}:${item.application}`).join(", ")}`);
        }
        if (asks.length) await workflow.send(asks.join("\n"));
        return;
      }
      if (reply?.status === "CHAT_REQUIRED") {
        await showHandoff(footer, notice, words, `${words.changeHandoff}\n${JSON.stringify(request)}`, workflow.send);
        return;
      }
      controls().forEach((control) => { control.disabled = false; });
      notice.textContent = words.failed;
      refresh();
    });
    if (workflow.viaChat) footer.append(node("p", words.viaChat, "review-meta-line"));
    footer.append(notice, pending, save);
    refresh();
  } else {
    controls().forEach((control) => { control.disabled = true; });
  }
  panel.append(footer);
  main.append(panel);
}
