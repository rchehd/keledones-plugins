import { icon } from "./icons.js";
import { ClipPlayer } from "./clip-player.js";
import { playerControls } from "./player-controls.js";
import { copyButton, copyHeading } from "./copy.js";
import { pendingRows, radioChoices, revealRow, sendDecisionToChat, showHandoff, technicalDetails } from "./decision-ui.js";

const outcomes = {
  PASS: ["✓", "pass"],
  FAIL: ["×", "fail"],
  BLOCKED: ["!", "other"],
  INCOMPLETE: ["!", "other"],
  NOT_RUN: ["−", "other"],
  "N/A": ["−", "other"],
};
const variants = { PASS: "success", FAIL: "danger", BLOCKED: "danger" };

function statusBadge(text, status, className) {
  const badge = element("wa-badge", text, className);
  badge.setAttribute("appearance", "outlined");
  badge.setAttribute("variant", variants[status] ?? "neutral");
  return badge;
}

function element(tag, text, className) {
  const item = document.createElement(tag);
  if (text !== undefined && text !== null) item.textContent = text;
  if (className) item.className = className;
  return item;
}

const logTone = /^\s*\[(error|warning|success|notice)\]/i;

function terminal(pre, text) {
  pre.replaceChildren();
  text.split("\n").forEach((line, index) => {
    const row = element("span", undefined, "qa-log-line");
    if (line.startsWith("$ ")) row.append(element("span", "$", "qa-log-prompt"), line.slice(1));
    else row.append(line);
    const tone = logTone.exec(line);
    if (tone) row.dataset.tone = tone[1].toLowerCase();
    pre.append(index ? "\n" : "", row);
  });
  return pre;
}

function button(text, action, className) {
  const control = element("wa-button", text, className);
  control.setAttribute("appearance", "plain");
  control.setAttribute("type", "button");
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
    for (const video of dialog.querySelectorAll("video, qa-clip")) video.pause();
    dialog.remove();
    if (previousFocus instanceof HTMLElement && previousFocus.isConnected) previousFocus.focus();
  }, { once: true });
  document.body.append(dialog);
  dialog.showModal();
  void close.updateComplete.then(() => close.focus());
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
  const lightbox = element("wa-lightbox");
  const item = element("wa-lightbox-item");
  item.append(image);
  lightbox.append(item);
  frame.append(lightbox);
  container.append(frame);
  context.loadMedia(asset).then(({ url }) => {
    if (!container.isConnected) return;
    image.src = url;
    item.src = url;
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
  hostFullscreen = context.getDisplayMode?.() !== "fullscreen" && await context.changeDisplayMode?.("fullscreen");
  if (hostFullscreen && !dialog.open) await context.changeDisplayMode("inline");
}

function playerFrame(container, asset, title, media, context) {
  const player = element("div", undefined, "qa-player");
  const frame = element("div", undefined, "qa-media-frame");
  const label = context.labels.media.viewRecording;
  const expand = button(undefined, () => {
    if (document.fullscreenElement) void document.exitFullscreen();
    else if (document.fullscreenEnabled) void frame.requestFullscreen();
    else void expandVideo(container, player, media, title, context);
  }, "qa-action qa-expand-video");
  expand.setAttribute("aria-label", label);
  expand.title = label;
  expand.append(icon("expand"));
  const { control: download } = downloadControl(asset, title, context);
  download.append(context.labels.downloads.label);
  const words = { ...context.labels.media, play: context.labels.presentation.play };
  frame.append(media, playerControls(media, words, download), expand);
  player.append(frame, chapterControls(asset, media));
  container.replaceChildren(player);
  return frame;
}

async function canvasPlayer(container, asset, title, source, context) {
  const clip = new ClipPlayer();
  await clip.load(source.bytes());
  if (!container.isConnected) return;
  playerFrame(container, asset, title, clip, context);
  clip.dispatchEvent(new Event("loadedmetadata"));
  clip.play();
}

function videoPlayer(container, asset, title, source, context) {
  const video = element("video");
  video.playsInline = true;
  video.preload = "metadata";
  video.setAttribute("aria-label", title);
  video.addEventListener("error", () => {
    if (source.fallback && video.src === source.url) video.src = source.fallback();
    else if (source.bytes) canvasPlayer(container, asset, title, source, context).catch(() => mediaError(frame, context));
    else mediaError(frame, context);
  });
  video.src = source.url;
  const frame = playerFrame(container, asset, title, video, context);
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

function downloadControl(asset, title, context) {
  const label = context.labels.downloads.label;
  let download;
  let status;
  if (context.localAssetUrl) {
    download = element("wa-button", undefined, "qa-action");
    download.setAttribute("appearance", "plain");
    download.setAttribute("href", context.localAssetUrl(asset, true));
    download.setAttribute("download", asset.path.split("/").at(-1));
  } else {
    const action = openAction(undefined, () => context.downloadArtifact(asset), context.labels.staleEvidence);
    download = action.control;
    status = action.status;
  }
  const glyph = icon("download");
  download.classList.add("qa-download");
  download.setAttribute("aria-label", label + " · " + title);
  download.title = label;
  download.append(glyph);

  return { control: download, status };
}

function assetCard(asset, context) {
  const title = asset.title || context.labels.artifact;
  const figure = element("figure", undefined, "qa-media-item");
  const caption = element("figcaption");
  const captionTitle = element("span", undefined, "qa-media-caption");
  const isImage = /\.(png|jpe?g|webp|gif)$/i.test(asset.path);
  const isVideo = /\.(mp4|webm)$/i.test(asset.path);
  const isText = /\.(txt|log)$/i.test(asset.path);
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
  const { control: download, status: downloadStatus } = downloadControl(asset, title, context);
  const tools = element("span", undefined, "qa-media-tools");
  tools.append(download);
  caption.append(tools);
  if (isImage || isVideo) {
    const container = element("div", undefined, "qa-media-body");
    if (isImage) screenshot(container, asset, title, context);
    else recording(container, asset, title, context);
    figure.append(container);
  }
  if (isText) {
    const excerpt = element("pre", context.labels.presentation.loadingMedia, "qa-log");
    const status = element("p", "", "qa-note");
    tools.prepend(copyButton(excerpt));
    figure.append(excerpt, status);
    context.loadMedia(asset).then(async (source) => {
      let bytes;
      let truncated = source.truncated;
      if (source.blob) bytes = Uint8Array.from(atob(source.blob), (character) => character.charCodeAt(0));
      else {
        const response = await fetch(source.url, { headers: { Range: "bytes=0-32000" } });
        if (!response.ok || !response.body) throw new Error("Unavailable");
        const reader = response.body.getReader();
        const chunks = [];
        let length = 0;
        while (length < 32001) {
          const { value, done } = await reader.read();
          if (done) break;
          const chunk = value.subarray(0, 32001 - length);
          chunks.push(chunk);
          length += chunk.length;
        }
        await reader.cancel();
        bytes = new Uint8Array(length);
        let offset = 0;
        for (const chunk of chunks) { bytes.set(chunk, offset); offset += chunk.length; }
        truncated = length > 32000;
        bytes = bytes.subarray(0, 32000);
      }
      terminal(excerpt, new TextDecoder().decode(bytes));
      if (truncated) status.textContent = context.labels.presentation.excerptTruncated;
    }).catch(() => { excerpt.textContent = context.labels.presentation.mediaError; });
  }
  if (downloadStatus) figure.append(downloadStatus);
  return figure;
}

function mediaGrid(assets, context) {
  const grid = element("div", undefined, "qa-media");
  for (const asset of assets) grid.append(assetCard(asset, context));
  return grid;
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
    if (items.length < 2) {
      group.append(mediaGrid(items, context));
      blocks.append(group);
      continue;
    }
    const slider = element("wa-comparison", undefined, "qa-comparison-view");
    const captions = element("div", undefined, "qa-comparison-captions");
    for (const side of ["before", "after"]) {
      const asset = pair.get(side);
      const title = asset.title || context.labels.artifact;
      const img = element("img");
      img.setAttribute("slot", side);
      img.alt = title;
      slider.append(img);
      context.loadMedia(asset).then(({ url }) => {
        if (slider.isConnected) img.src = url;
      }).catch(() => mediaError(group, context));
      const caption = element("span", undefined, "qa-media-caption");
      const phase = element("strong", context.labels.media[side], "qa-media-phase");
      phase.dataset.side = side;
      caption.append(phase, title);
      const { control, status } = downloadControl(asset, title, context);
      const row = element("div", undefined, "qa-comparison-caption");
      row.append(caption, control);
      captions.append(row);
      if (status) captions.append(status);
    }
    const handle = icon("drag");
    handle.setAttribute("slot", "handle");
    slider.append(handle);
    group.append(slider, captions);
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
  rowDecision.card = () => wrap.closest("wa-details.qa-case");
  rowDecision.reveal = () => revealRow(rowDecision.card(), reason);
  if (!triage.editable) {
    choices.disabled = true;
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
  submit.setAttribute("variant", "brand");
  submit.setAttribute("appearance", "accent");
  const warning = element("p", "", "qa-note");
  const selected = () => triage.rows.filter((row) => row.action);
  const refresh = () => {
    const chosen = selected();
    const missing = chosen.filter((row) => (row.action === "false-positive" || row.action === "accept-risk") && !row.reason.trim());
    notice.textContent = words.note.replace("{count}", chosen.length).replace("{total}", failures);
    submit.textContent = chosen.length ? `${words.apply} (${chosen.length})` : words.apply;
    submit.disabled = !chosen.length || missing.length > 0;
    pendingRows(warning, words.reasonMissing, missing);
    for (const row of triage.rows) row.card()?.classList.toggle("needs-decision", missing.includes(row));
  };
  triage.changed = refresh;
  panel.append(footer);

  if (value.decision) {
    void showHandoff(footer, notice, words, handoff(value.decision, words));
    return;
  }
  if (context.workflow.viaChat) footer.append(element("p", context.labels.viaChat, "qa-note"));
  footer.append(warning, notice, submit);
  refresh();
  submit.addEventListener("click", async () => {
    const controls = [submit, ...panel.querySelectorAll(".qa-decision wa-radio-group, .qa-decision input, .qa-decision textarea")];
    for (const control of controls) control.disabled = true;
    notice.textContent = context.workflow.viaChat ? context.labels.preparingChat : words.saving;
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
  const row = element("wa-details", undefined, "qa-case");
  const [symbol, tone] = outcomes[result.status] ?? ["−", "other"];
  row.dataset.tone = tone;
  const summary = element("span", undefined, "qa-case-summary");
  summary.slot = "summary";
  const icon = element("span", symbol, "qa-case-icon");
  icon.setAttribute("aria-hidden", "true");
  const title = element("span", undefined, "qa-case-title");
  title.append(element("span", result.title || result.id), element("small", result.id));
  const status = statusBadge(labels.statuses[result.status] || result.status, result.status, "qa-case-status");
  const time = element("span", duration(result.elapsed, locale), "qa-case-time");
  const meta = element("span", undefined, "qa-case-meta");
  meta.append(status, time);
  summary.append(icon, title, meta);
  row.append(summary);

  const body = element("div", undefined, "qa-case-body");
  for (const line of [
    fact(labels.expected, result.expected), fact(labels.actual, result.actual, "qa-observed"), fact(words.impact, result.impact),
  ]) {
    if (line) body.append(line);
  }
  if (triage && result.status === "FAIL" && (triage.editable || triage.saved.has(result.id))) {
    body.append(triageRow(result, context, triage));
  }
  const assets = result.artifacts || [];
  if (assets.length) {
    const showEvidence = () => {
      row.removeEventListener("wa-after-show", showEvidence);
      media.replaceWith(evidence(assets, context));
    };
    const media = element("div");
    body.append(media);
    row.addEventListener("wa-after-show", showEvidence);
  }
  const technical = element("div", undefined, "report-technical-body");
  const tags = new Set([
    nameOf(labels.scenarioKinds, result.kind), nameOf(labels.scenarioCategories, result.category), result.role,
  ].filter(Boolean));
  if (tags.size) technical.append(element("p", [...tags].join(" · "), "qa-note"));
  if (Array.isArray(result.steps) && result.steps.length) {
    const steps = element("ol");
    for (const step of result.steps) steps.append(element("li", step));
    technical.append(element("h3", words.steps), steps);
  } else if (typeof result.steps === "string" && result.steps.trim()) {
    technical.append(element("h3", words.steps), element("p", result.steps));
  }
  if (typeof result.log === "string" && result.log.trim()) {
    const log = terminal(element("pre", undefined, "qa-log"), result.log);
    technical.append(copyHeading(element("h3", words.log), log, () => result.log), log);
  }
  if (result.location && context.localAssetUrl) technical.append(element("code", result.location, "qa-location"));
  if (technical.childElementCount) body.append(technicalDetails(words.technicalDetails, technical));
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
    title.append(statusBadge(labels.statuses[data.status], data.status, "qa-verdict"));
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
  const editable = Boolean(context.workflow?.save) && !value.decision && data.mode !== "comments-only";
  const triage = data.mode !== "comments-only" && counts.FAIL && (editable || saved.size) ? { saved, editable, rows: [], changed() {} } : null;
  const scenarios = data.scenarios.map((row) => ({ row, entry: scenario(row, context, triage) }));
  const firstFailure = scenarios.find(({ row }) => row.status === "FAIL");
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
      if (entry.hidden) for (const video of entry.querySelectorAll("video, qa-clip")) video.pause();
      else count++;
    }
    empty.hidden = count > 0;
  }
  for (const [key, label] of options) {
    const control = button(label, () => select(key), "qa-filter");
    control.setAttribute("appearance", "outlined");
    control.setAttribute("size", "s");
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
  if (firstFailure) void firstFailure.entry.updateComplete.then(() => { firstFailure.entry.open = true; });
}
