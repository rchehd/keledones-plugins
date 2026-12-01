import { radioChoices, sendDecisionToChat, showHandoff } from "./decision-ui.js";

const outcomes = {
  PASS: ["✓", "pass"],
  FAIL: ["×", "fail"],
  BLOCKED: ["!", "other"],
  INCOMPLETE: ["!", "other"],
  NOT_RUN: ["−", "other"],
  "N/A": ["−", "other"],
};

function element(tag, text, className) {
  const item = document.createElement(tag);
  if (text !== undefined && text !== null) item.textContent = text;
  if (className) item.className = className;
  return item;
}

function button(text, action, className) {
  const control = element("button", text, className);
  control.type = "button";
  control.addEventListener("click", action);
  return control;
}

function duration(value, locale) {
  if (typeof value === "string") return value;
  if (!Number.isFinite(value) || value < 0) return "";
  return new Intl.NumberFormat(locale, { style: "unit", unit: "second", unitDisplay: "narrow",
    maximumFractionDigits: 1 }).format(value);
}

function fact(label, value, className = "") {
  if (!value || (Array.isArray(value) && !value.length)) return null;
  const row = element("div", undefined, "qa-fact " + className);
  row.append(element("strong", label), element("p", Array.isArray(value) ? value.join(" · ") : value));
  return row;
}

function openAction(label, open, unavailable) {
  const status = element("p", unavailable, "qa-action-error");
  status.hidden = true;
  status.setAttribute("role", "status");
  const control = button(label, async () => {
    control.disabled = true;
    status.hidden = true;
    const opened = await open().catch(() => false);
    control.disabled = false;
    status.hidden = opened;
  }, "qa-action");
  return { control, status };
}

function openPreview(title, content, context, onClose) {
  const dialog = element("dialog", undefined, "qa-preview");
  const surface = element("div", undefined, "qa-preview-surface");
  const header = element("header", undefined, "qa-preview-header");
  const close = button(context.labels.presentation.close, () => dialog.close(), "qa-action");
  const body = element("div", undefined, "qa-preview-body");
  dialog.setAttribute("aria-label", title);
  const previousFocus = document.activeElement;
  header.append(element("h2", title), close);
  body.append(content);
  surface.append(header, body);
  dialog.append(surface);
  dialog.addEventListener("close", () => {
    onClose?.();
    for (const video of dialog.querySelectorAll("video")) video.pause();
    dialog.remove();
    if (previousFocus instanceof HTMLElement && previousFocus.isConnected) previousFocus.focus();
  }, { once: true });
  document.body.append(dialog);
  dialog.showModal();
  close.focus();
  return dialog;
}

function mediaError(container, context) {
  const message = element("p", context.labels.presentation.mediaError, "qa-media-error");
  message.role = "status";
  container.replaceChildren(message);
}

function screenshot(container, asset, title, context) {
  const image = element("img");
  image.alt = title;
  image.addEventListener("error", () => mediaError(container, context), { once: true });
  const frame = element("div", undefined, "qa-media-frame");
  const control = context.inPreview ? null : button(undefined, () => {
    const enlarged = element("img", undefined, "qa-preview-image");
    enlarged.src = image.src;
    enlarged.alt = title;
    openPreview(title, enlarged, context);
  }, "qa-image-control");
  if (control) {
    control.setAttribute("aria-label", title);
    control.disabled = true;
    image.addEventListener("load", () => { control.disabled = false; }, { once: true });
    control.append(image);
  }
  frame.append(control || image);
  container.append(frame);
  context.loadMedia(asset).then(({ url }) => {
    if (container.isConnected) image.src = url;
  }).catch(() => mediaError(container, context));
}

function chapterControls(asset, video) {
  const chapters = (Array.isArray(asset.chapters) ? asset.chapters : []).filter(
    (chapter) => Number.isFinite(chapter?.start) && chapter.start >= 0 && chapter.title,
  );
  const controls = element("div", undefined, "qa-chapters");
  for (const chapter of chapters) {
    const jump = button(chapter.title, () => { video.currentTime = Math.min(chapter.start, video.duration); }, "qa-action");
    jump.disabled = true;
    video.addEventListener("loadedmetadata", () => { jump.disabled = false; }, { once: true });
    controls.append(jump);
  }
  return controls;
}

async function expandVideo(container, player, video, title, context) {
  const playing = !video.paused;
  let hostFullscreen = false;
  const dialog = openPreview(title, player, context, () => {
    const resume = !video.paused;
    if (container.isConnected) {
      container.append(player);
      if (resume) video.play().catch(() => {});
    }
    if (hostFullscreen) void context.changeDisplayMode("inline");
  });
  dialog.classList.add("qa-video-preview");
  if (playing) video.play().catch(() => {});
  hostFullscreen = await context.changeDisplayMode?.("fullscreen");
  if (hostFullscreen && !dialog.open) await context.changeDisplayMode("inline");
}

function videoPlayer(container, asset, title, source, context) {
  const player = element("div", undefined, "qa-player");
  const frame = element("div", undefined, "qa-media-frame");
  const video = element("video");
  video.controls = true;
  if (document.fullscreenEnabled === false) video.setAttribute("controlslist", "nofullscreen");
  video.playsInline = true;
  video.preload = "metadata";
  video.setAttribute("aria-label", title);
  video.addEventListener("error", () => {
    if (source.fallback && video.src === source.url) video.src = source.fallback();
    else mediaError(frame, context);
  });
  video.src = source.url;
  frame.append(video);
  if (document.fullscreenEnabled === false) {
    const label = context.labels.media.viewRecording;
    const expand = button(undefined, () => void expandVideo(container, player, video, title, context), "qa-action qa-expand-video");
    const icon = element("span", undefined, "qa-expand-video-icon");
    icon.setAttribute("aria-hidden", "true");
    expand.setAttribute("aria-label", label);
    expand.title = label;
    expand.append(icon);
    frame.append(expand);
  }
  player.append(frame, chapterControls(asset, video));
  container.replaceChildren(player);
  video.focus();
  video.play().catch(() => {});
}

function recording(container, asset, title, context) {
  const words = context.labels.presentation;
  const play = button(undefined, async () => {
    play.disabled = true;
    caption.textContent = words.loadingMedia;
    try {
      const source = await context.loadMedia(asset);
      if (container.isConnected) videoPlayer(container, asset, title, source, context);
    } catch {
      if (container.isConnected) mediaError(container, context);
    }
  }, "qa-play");
  const icon = element("span", "▶", "qa-play-icon");
  icon.setAttribute("aria-hidden", "true");
  const caption = element("span", words.play);
  play.append(icon, caption);
  const frame = element("div", undefined, "qa-media-frame");
  frame.append(play);
  container.append(frame);
}

function assetCard(asset, context) {
  const title = asset.title || context.labels.artifact;
  const figure = element("figure", undefined, "qa-media-item");
  const caption = element("figcaption");
  const captionTitle = element("span", undefined, "qa-media-caption");
  const isImage = /\.(png|jpe?g|webp|gif)$/i.test(asset.path);
  const isVideo = /\.(mp4|webm)$/i.test(asset.path);
  if (asset.comparison) {
    const side = asset.comparison.side;
    const phase = element("strong", context.labels.media[side], "qa-media-phase");
    phase.dataset.side = side;
    captionTitle.append(phase);
  }
  const text = element(!isImage && !isVideo && context.localAssetUrl ? "a" : "span", title);
  if (text instanceof HTMLAnchorElement) {
    text.href = context.localAssetUrl(asset);
    text.target = "_blank";
    text.rel = "noopener noreferrer";
  }
  captionTitle.append(text);
  caption.append(captionTitle);
  figure.append(caption);
  const label = context.labels.downloads.label;
  let download;
  let downloadStatus;
  if (context.localAssetUrl) {
    download = element("a", undefined, "qa-action");
    download.href = context.localAssetUrl(asset, true);
    download.download = asset.path.split("/").at(-1);
  } else {
    const action = openAction(undefined, () => context.downloadArtifact(asset), context.labels.staleEvidence);
    download = action.control;
    downloadStatus = action.status;
  }
  const icon = element("span", undefined, "qa-download-icon");
  icon.setAttribute("aria-hidden", "true");
  download.classList.add("qa-download");
  download.setAttribute("aria-label", label + " · " + title);
  download.title = label;
  download.append(icon);
  caption.append(download);
  if (isImage || isVideo) {
    const container = element("div", undefined, "qa-media-body");
    if (isImage) screenshot(container, asset, title, context);
    else recording(container, asset, title, context);
    figure.append(container);
  }
  if (downloadStatus) figure.append(downloadStatus);
  return figure;
}

function mediaGrid(assets, context) {
  const grid = element("div", undefined, "qa-media");
  for (const asset of assets) grid.append(assetCard(asset, context));
  return grid;
}

function comparisonPreview(items, context) {
  const preview = element("div", undefined, "qa-comparison-preview");
  const switcher = element("div", undefined, "qa-comparison-switch");
  switcher.setAttribute("role", "group");
  switcher.setAttribute("aria-label", context.labels.media.compare);
  const grid = mediaGrid(items, { ...context, inPreview: true });
  const cards = Array.from(grid.children);
  const controls = items.map((asset, index) => button(context.labels.media[asset.comparison.side],
    () => select(index), "qa-action"));
  function select(index) {
    for (const [position, control] of controls.entries()) {
      const selected = position === index;
      control.setAttribute("aria-pressed", String(selected));
      cards[position].dataset.selected = String(selected);
      if (!selected) cards[position].querySelector("video")?.pause();
    }
  }
  select(0);
  switcher.append(...controls);
  preview.append(switcher, grid);
  return preview;
}

function evidence(assets, context) {
  const blocks = element("div", undefined, "qa-evidence-blocks");
  const pairs = new Map();
  const standalone = [];
  for (const asset of assets) {
    if (asset.comparison) {
      const { id, side } = asset.comparison;
      if (!pairs.has(id)) pairs.set(id, new Map());
      pairs.get(id).set(side, asset);
    } else {
      standalone.push(asset);
    }
  }
  for (const pair of pairs.values()) {
    const items = [pair.get("before"), pair.get("after")].filter(Boolean);
    const group = element("div", undefined, "qa-comparison");
    group.append(mediaGrid(items, context));
    const title = context.labels.media.compare;
    group.append(button(title, () => {
      for (const video of group.querySelectorAll("video")) video.pause();
      openPreview(title, comparisonPreview(items, context), context);
    }, "qa-action qa-compare"));
    blocks.append(group);
  }
  if (standalone.length) blocks.append(mediaGrid(standalone, context));
  return blocks;
}

function nameOf(values, key) {
  const name = typeof key === "string" ? key.trim().toLowerCase() : "";
  return Object.hasOwn(values, name) ? values[name] : undefined;
}

const triageActions = ["fix", "retest", "false-positive", "accept-risk"];

function triageRow(result, context, triage) {
  const words = context.labels.decisions;
  const saved = triage.saved.get(result.id);
  const rowDecision = { id: result.id, action: saved?.action ?? "", reason: "" };
  const wrap = element("div", undefined, "qa-decision");
  const reason = element("textarea");
  reason.maxLength = 4000;
  reason.rows = 2;
  const explanation = element("label", words.reason, "review-reason");
  explanation.hidden = true;
  explanation.append(reason);
  const options = triageActions.map((action) => [action, words[action]]);
  const choices = radioChoices(result.id, words.decision, options, rowDecision.action, (action) => {
    rowDecision.action = action;
    explanation.hidden = action === "fix" || action === "retest";
    reason.required = !explanation.hidden;
    triage.changed();
  });
  reason.addEventListener("input", () => {
    rowDecision.reason = reason.value;
    triage.changed();
  });
  wrap.append(choices, explanation);
  if (!triage.editable) {
    for (const input of choices.querySelectorAll("input")) input.disabled = true;
    if (saved?.reason) wrap.replaceChildren(choices, element("p", saved.reason, "qa-note"));
  }
  triage.rows.push(rowDecision);
  return wrap;
}

function handoff(saved, words) {
  const rows = saved.rows.map((row) => `${row.id}: ${row.action}${row.reason ? " — " + row.reason : ""}`);
  return [words.handoff, `Task: ${saved.task}`, `Round: ${saved.round}`, `View revision: ${saved.revision}`, ...rows].join("\n");
}

function triageFooter(panel, value, context, triage, failures) {
  const words = context.labels.decisions;
  const footer = element("footer", undefined, "qa-triage-footer");
  const notice = element("p", "", "qa-note");
  notice.role = "status";
  const submit = button(words.apply, undefined, "review-submit");
  const selected = () => triage.rows.filter((row) => row.action);
  const refresh = () => {
    const chosen = selected();
    notice.textContent = words.note.replace("{count}", chosen.length).replace("{total}", failures);
    submit.textContent = chosen.length ? `${words.apply} (${chosen.length})` : words.apply;
    submit.disabled = !chosen.length ||
      chosen.some((row) => (row.action === "false-positive" || row.action === "accept-risk") && !row.reason.trim());
  };
  triage.changed = refresh;
  panel.append(footer);

  if (value.decision) {
    void showHandoff(footer, notice, words, handoff(value.decision, words));
    return;
  }
  footer.append(notice, submit);
  refresh();
  submit.addEventListener("click", async () => {
    const controls = [submit, ...panel.querySelectorAll(".qa-decision input, .qa-decision textarea")];
    for (const control of controls) control.disabled = true;
    notice.textContent = words.saving;
    const rows = selected().map(({ id, action, reason }) => ({
      id, action, reason: action === "false-positive" || action === "accept-risk" ? reason.trim() : "",
    }));
    const decision = await context.workflow.save(rows);
    if (decision?.status === "CHAT_REQUIRED") {
      await sendDecisionToChat(footer, notice, words, value, { action: "triage", rows }, context.workflow.send);
      return;
    }
    if (!decision) {
      for (const control of controls) control.disabled = false;
      refresh();
      notice.textContent = words.failed;
      return;
    }
    await showHandoff(footer, notice, words, handoff(decision, words), context.workflow.send);
  });
}

function scenario(result, context, triage) {
  const { labels, locale } = context;
  const words = labels.presentation;
  const row = element("details", undefined, "qa-case");
  const [symbol, tone] = outcomes[result.status] ?? ["−", "other"];
  row.dataset.tone = tone;
  const summary = element("summary", undefined, "qa-case-summary");
  const icon = element("span", symbol, "qa-case-icon");
  icon.setAttribute("aria-hidden", "true");
  const title = element("span", undefined, "qa-case-title");
  title.append(element("span", result.title || result.id), element("small", result.id));
  const status = element("span", labels.statuses[result.status] || result.status, "qa-case-status");
  const time = element("span", duration(result.elapsed, locale), "qa-case-time");
  const chevron = element("span", undefined, "qa-chevron");
  chevron.setAttribute("aria-hidden", "true");
  const meta = element("span", undefined, "qa-case-meta");
  meta.append(status, time);
  summary.append(icon, title, meta, chevron);
  row.append(summary);

  const body = element("div", undefined, "qa-case-body");
  const tags = [
    nameOf(labels.scenarioKinds, result.kind), nameOf(labels.scenarioCategories, result.category), result.role,
  ].filter(Boolean);
  if (tags.length) body.append(element("p", tags.join(" · "), "qa-note"));
  for (const line of [fact(labels.expected, result.expected), fact(labels.actual, result.actual, "qa-observed")]) {
    if (line) body.append(line);
  }
  if (triage && result.status === "FAIL" && (triage.editable || triage.saved.has(result.id))) {
    body.append(triageRow(result, context, triage));
  }
  const assets = result.artifacts || [];
  if (assets.length) {
    const showEvidence = () => {
      if (!row.open) return;
      row.removeEventListener("toggle", showEvidence);
      media.replaceWith(evidence(assets, context));
    };
    const media = element("div");
    body.append(media);
    row.addEventListener("toggle", showEvidence);
  }
  if (Array.isArray(result.steps) && result.steps.length) {
    const steps = element("ol");
    for (const step of result.steps) steps.append(element("li", step));
    body.append(element("h3", words.steps), steps);
  } else if (typeof result.steps === "string" && result.steps.trim()) {
    body.append(element("h3", words.steps), element("p", result.steps));
  }
  if (typeof result.log === "string" && result.log.trim()) {
    body.append(element("h3", words.log), element("pre", result.log, "qa-log"));
  }
  if (result.location && context.localAssetUrl) body.append(element("code", result.location, "qa-location"));
  row.append(body);
  return row;
}

function overview(data, labels, locale, counts) {
  const words = labels.presentation;
  const metrics = element("dl", undefined, "qa-metrics");
  const measures = [
    [words.total, counts.total, ""],
    [labels.statuses.PASS, counts.PASS, "pass"],
    [labels.statuses.FAIL, counts.FAIL, "fail"],
  ];
  const elapsed = duration(data.duration_seconds, locale);
  if (elapsed) measures.push([words.duration, elapsed, ""]);
  for (const [label, value, tone] of measures) {
    const metric = element("div", undefined, "qa-metric");
    metric.dataset.tone = tone;
    metric.append(element("dt", label), element("dd", value));
    metrics.append(metric);
  }
  const bar = element("div", undefined, "qa-result-bar");
  bar.setAttribute("aria-hidden", "true");
  for (const [tone, count] of [["pass", counts.PASS], ["fail", counts.FAIL], ["other", counts.other]]) {
    if (!count) continue;
    const segment = element("span");
    segment.dataset.tone = tone;
    segment.style.flexGrow = count;
    bar.append(segment);
  }
  return [metrics, bar];
}

export function renderQA(container, value, context) {
  const data = value.data;
  const { labels, locale } = context;
  const words = labels.presentation;
  const panel = element("section", undefined, "qa-panel");
  const header = element("header", undefined, "qa-header");
  const identity = [data.environment, labels.round + " " + data.round].filter(Boolean);
  const title = element("div", undefined, "qa-heading");
  title.append(element("h1", data.title || labels.qaResults));
  if (data.status && labels.statuses[data.status]) {
    const verdict = element("span", labels.statuses[data.status], "qa-verdict");
    verdict.dataset.tone = outcomes[data.status]?.[1] || "other";
    title.append(verdict);
  }
  header.append(title, element("p", identity.join(" · "), "qa-note"));
  const counts = { total: data.scenarios.length, PASS: 0, FAIL: 0, other: 0 };
  for (const row of data.scenarios) {
    const bucket = row.status === "PASS" || row.status === "FAIL" ? row.status : "other";
    counts[bucket]++;
  }
  panel.append(header);
  panel.append(...overview(data, labels, locale, counts));
  const filters = element("div", undefined, "qa-filters");
  filters.setAttribute("role", "group");
  filters.setAttribute("aria-label", words.filter);
  const list = element("div", undefined, "qa-list");
  const saved = new Map(value.decision?.rows?.map((row) => [row.id, row]) ?? []);
  const editable = Boolean(context.workflow?.save) && !value.decision;
  const triage = counts.FAIL && (editable || saved.size) ? { saved, editable, rows: [], changed() {} } : null;
  const scenarios = data.scenarios.map((row) => ({ row, entry: scenario(row, context, triage) }));
  const firstFailure = scenarios.find(({ row }) => row.status === "FAIL");
  if (firstFailure) firstFailure.entry.open = true;
  for (const { entry } of scenarios) list.append(entry);
  const empty = element("p", words.empty, "qa-empty");
  empty.setAttribute("role", "status");
  list.append(empty);
  const options = [["all", words.all], ["PASS", labels.statuses.PASS], ["FAIL", labels.statuses.FAIL]];
  if (counts.other) options.push(["other", words.other]);
  const controls = new Map();
  function select(filter) {
    for (const [key, control] of controls) control.setAttribute("aria-pressed", String(key === filter));
    let count = 0;
    for (const { row, entry } of scenarios) {
      const status = row.status === "PASS" || row.status === "FAIL" ? row.status : "other";
      entry.hidden = filter !== "all" && filter !== status;
      if (entry.hidden) for (const video of entry.querySelectorAll("video")) video.pause();
      else count++;
    }
    empty.hidden = count > 0;
  }
  for (const [key, label] of options) {
    const control = button(label, () => select(key), "qa-filter");
    controls.set(key, control);
    filters.append(control);
  }
  select("all");
  panel.append(filters, list);
  if (triage) triageFooter(panel, value, context, triage, counts.FAIL);
  for (const [label, value] of [[words.coverage, data.coverage], [words.limitations, data.limitations]]) {
    const line = fact(label, value, "qa-footnote");
    if (line) panel.append(line);
  }
  container.append(panel);
}
