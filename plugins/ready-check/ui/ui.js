import { App, applyHostFonts, applyHostStyleVariables } from "@modelcontextprotocol/ext-apps";
import "@awesome.me/webawesome/dist/styles/webawesome.css";
import "@awesome.me/webawesome/dist/styles/themes/awesome.css";
import "./wa.js";
import "./ui.css";
import strings from "./qa-labels.json";
import { renderDashboard } from "./dashboard.js";
import { renderQA } from "./qa-view.js";
import { renderReview } from "./review-view.js";
import { renderQAPlan } from "./qa-plan-view.js";
import { renderRequirements } from "./requirements-view.js";
import { renderProposals } from "./proposals-view.js";
import { renderSettings } from "./settings-view.js";
import { chatWorkflow, decisionWorkflow, mergeLabels } from "./decision-ui.js";
import { icon } from "./icons.js";
import "./review.css";

// Claude's file pane blocks fetching data: URLs, which is how Web Awesome loads its own icons.
const ICON_URL = "data:image/svg+xml,";
const fetchUrl = window.fetch.bind(window);
window.fetch = (url, options) => (typeof url === "string" && url.startsWith(ICON_URL) ?
  Promise.resolve(new Response(decodeURIComponent(url.slice(ICON_URL.length)))) :
  fetchUrl(url, options));

const main = document.getElementById("ready-check");
const token = location.hash.slice(1);
// A saved report stays offline even when a file viewer frames it.
const bundled = document.getElementById("ready-check-report");
const app = !bundled && window.parent !== window
  ? new App({ name: "Ready Check", version: "1.0.0" })
  : null;
const systemColor = matchMedia("(prefers-color-scheme: dark)");

function labelsFor(locale) {
  const language = typeof locale === "string" ? locale.toLowerCase().split("-")[0] : "";
  return Object.hasOwn(strings, language) ? strings[language] : strings.en;
}

let labels = labelsFor(navigator.language);
let hostTheme;
let hostVariables = [];
let clearMedia = () => {};
let displayMode = "inline";
let displayModes = [];
let fullscreenControl;

function resetMedia() {
  const previews = [...document.querySelectorAll("dialog.qa-preview[open]")].reverse();
  for (const preview of previews) preview.close();
  clearMedia();
}

function paintMessage(text, error = false) {
  resetMedia();
  const message = document.createElement("p");
  message.className = error ? "status error" : "status";
  message.textContent = text;
  message.role = "status";
  main.replaceChildren(message);
  main.setAttribute("aria-busy", String(!error));
}

function assetUrl(asset, access, revision, download = false) {
  const params = new URLSearchParams({ name: asset.path, access, revision });
  if (download) params.set("download", "1");
  return "/asset?" + params;
}

async function appMedia(value, asset) {
  const handle = value.handle;
  const capabilities = app.getHostCapabilities();
  if (capabilities?.serverResources) {
    const uri = "ready-check-media://evidence/" + encodeURIComponent(handle) + "/" + encodeURIComponent(asset.path);
    const reply = await app.readServerResource({ uri }, { timeout: 10000 }).catch(() => null);
    const media = reply?.contents?.find((item) => item.uri === uri && item.blob);
    if (media) return media;
  }
  if (capabilities?.serverTools) {
    const { project, task, revision } = value;
    const args = { handle, path: asset.path, project, task, revision };
    const reply = await app.callServerTool({ name: "read_qa_media", arguments: args }, { timeout: 10000 }).catch(() => null);
    if (reply?.structuredContent?.blob) return reply.structuredContent;
  }
  throw new Error("QA media unavailable");
}

function clipBytes({ blob }) {
  return Uint8Array.from(atob(blob), (character) => character.charCodeAt(0));
}

function clipUrl(media) {
  return URL.createObjectURL(new Blob([clipBytes(media)], { type: media.mimeType }));
}

function mediaLoader(value, previews) {
  if (!app) return (asset) => Promise.resolve({ url: assetUrl(asset, token, value.revision) });
  const images = ["image/png", "image/jpeg", "image/webp", "image/gif"];
  const clips = ["video/webm", "video/mp4"];
  const urls = new Set();
  const pending = new Map();
  let current = true;
  clearMedia = () => {
    current = false;
    for (const url of urls) URL.revokeObjectURL(url);
    pending.clear();
  };
  async function load(asset) {
    const { mimeType, blob, truncated } = Object.hasOwn(previews, asset.path)
      ? previews[asset.path]
      : await appMedia(value, asset);
    if (!current || typeof blob !== "string") throw new Error("QA media unavailable");
    const dataUrl = () => "data:" + mimeType + ";base64," + blob;
    if (mimeType === "text/plain") return { url: dataUrl(), blob, mimeType, truncated };
    if (images.includes(mimeType)) return { url: dataUrl(), blob, mimeType, truncated };
    if (!clips.includes(mimeType)) throw new Error("Unsupported QA media type");
    const url = clipUrl({ blob, mimeType });
    urls.add(url);
    return { url, fallback: dataUrl, blob, mimeType, truncated };
  }
  return (asset) => {
    if (!pending.has(asset.path)) {
      pending.set(asset.path, load(asset).catch((error) => {
        pending.delete(asset.path);
        throw error;
      }));
    }
    return pending.get(asset.path);
  };
}

function relativeUrl(asset) {
  return asset.path.split("/").map(encodeURIComponent).join("/");
}

function savedMedia(value) {
  return async (asset) => {
    if (!Object.hasOwn(value.embeddedMedia ?? {}, asset.path)) return { url: relativeUrl(asset) };
    const media = value.embeddedMedia[asset.path];

    if (media.mimeType.startsWith("video/")) {
      return { ...media, url: clipUrl(media), bytes: () => clipBytes(media) };
    }

    return { ...media, url: "data:" + media.mimeType + ";base64," + media.blob };
  };
}

function savedUrl(value) {
  return (asset) => {
    const media = Object.hasOwn(value.embeddedMedia ?? {}, asset.path) && value.embeddedMedia[asset.path];
    return media && !media.truncated ? "data:" + media.mimeType + ";base64," + media.blob : relativeUrl(asset);
  };
}

function workflowFor(value, name, key) {
  return bundled ? chatWorkflow() : decisionWorkflow(app, value, name, key);
}

async function downloadAppArtifact(value, asset, loadMedia) {
  if (app.getHostCapabilities()?.downloadFile) {
    try {
      const source = await loadMedia(asset);
      if (source.blob && !source.truncated) {
        const reply = await app.downloadFile({ contents: [{ type: "resource", resource: {
          uri: "ready-check-media://evidence/" + encodeURIComponent(asset.path), mimeType: source.mimeType, blob: source.blob,
        } }] }, { timeout: 5000 });
        if (reply && !reply.isError) return true;
      }
    } catch { /* Continue with available report links. */ }
  }
  if (value.embeddedMedia) {
    if (!Object.hasOwn(value.embeddedMedia, asset.path)) return false;
    const { url } = await loadMedia(asset);
    const link = document.createElement("a");
    link.href = url;
    link.download = asset.path.split("/").at(-1);
    document.body.append(link);
    link.click();
    link.remove();
    return true;
  }
  let url;
  if (value.url) {
    const report = new URL(value.url);
    url = new URL(assetUrl(asset, report.hash.slice(1), value.revision, true), report).href;
  }
  if (app.getHostCapabilities()?.serverTools) {
    const reply = await app.callServerTool({ name: "get_qa_report_link",
      arguments: { handle: value.handle, path: asset.path } }, { timeout: 2500 }).catch(() => null);
    url = reply?.structuredContent?.url || url;
  }
  if (!url) return false;
  const decision = await app.openLink({ url }, { timeout: 2500 }).catch(() => null);
  return Boolean(decision && !decision.isError);
}

async function changeDisplayMode(mode) {
  if (displayMode === mode) return true;
  if (!displayModes.includes(mode)) return false;
  const reply = await app.requestDisplayMode({ mode }, { timeout: 1500 }).catch(() => null);
  if (reply?.mode === mode) { displayMode = mode; updateFullscreenControl(); }
  return reply?.mode === mode;
}

function updateFullscreenControl() {
  if (!fullscreenControl) return;
  fullscreenControl.hidden = !displayModes.includes("fullscreen") || !displayModes.includes("inline");
  const expanded = displayMode === "fullscreen";
  const text = expanded ? labels.media.exitFullscreen : labels.media.fullscreen;
  fullscreenControl.replaceChildren(icon(expanded ? "collapse" : "expand"));
  fullscreenControl.title = text;
  fullscreenControl.setAttribute("aria-label", text);
  fullscreenControl.setAttribute("aria-pressed", String(displayMode === "fullscreen"));
}

function render(value, meta, target = main) {
  if (target === main) resetMedia();
  const reflect = value.view === "reflect";
  const locale = typeof value.data.locale === "string" ? value.data.locale : (reflect ? navigator.language : "en");
  const defaults = labelsFor(locale);
  const custom = value.data.labels;
  labels = value.view === "qa-results" ? mergeLabels(defaults, custom) : defaults;
  document.documentElement.lang = locale;
  document.documentElement.classList.toggle("qa-evidence", !reflect || Boolean(app));
  target.replaceChildren();
  if (reflect && app) {
    const panel = document.createElement("section");
    panel.className = "qa-panel review-panel";
    const header = document.createElement("header");
    header.className = "review-header";
    const title = document.createElement("h1");
    title.textContent = value.data.title;
    const body = document.createElement("div");
    body.className = "dashboard-body";
    const heading = document.createElement("div");
    heading.className = "review-heading";
    heading.append(title);
    header.append(heading);
    panel.append(header, body);
    target.append(panel);
    renderDashboard(body, value.data);
  } else if (reflect) {
    const header = document.createElement("header");
    const title = document.createElement("h1");
    title.textContent = value.data.title;
    const summary = document.createElement("p");
    summary.className = "meta";
    summary.textContent = value.data.summary || "";
    header.append(title, summary);
    target.append(header);
    renderDashboard(target, value.data);
  } else if (value.view === "requirements") {
    renderRequirements(target, value, workflowFor(value, "submit_requirements_decision", "decision"));
  } else if (value.view === "review") {
    renderReview(target, value, workflowFor(value, "submit_review_decisions", "rows"));
  } else if (value.view === "reflect-proposals") {
    renderProposals(target, value, workflowFor(value, "submit_reflect_proposals", "rows"));
  } else if (value.view === "settings") {
    const workflow = decisionWorkflow(app, value, "submit_settings", "request");
    workflow.viaChat = Boolean(app) && !workflow.save;
    renderSettings(target, value, workflow);
  } else if (value.view === "qa-plan") {
    renderQAPlan(target, value, workflowFor(value, "submit_qa_plan_decision", "decision"));
  } else {
    const loadMedia = bundled ? savedMedia(value) : mediaLoader(value, { ...meta?.previews, ...value.embeddedMedia });
    const localAssetUrl = bundled ? savedUrl(value) :((asset, download) => assetUrl(asset, token, value.revision, download));
    renderQA(target, value, {
      labels, locale, loadMedia, changeDisplayMode, getDisplayMode: () => displayMode,
      workflow: workflowFor(value, "submit_qa_decisions", "rows"),
      localAssetUrl: !app && localAssetUrl,
      downloadArtifact: app && ((asset) => downloadAppArtifact(value, asset, loadMedia)),
    });
  }
  if (app) {
    fullscreenControl = document.createElement("button");
    fullscreenControl.type = "button";
    fullscreenControl.className = "widget-fullscreen";
    fullscreenControl.addEventListener("click", () => void changeDisplayMode(displayMode === "fullscreen" ? "inline" : "fullscreen"));
    const header = main.querySelector(".qa-header, .review-header");
    header?.classList.add("has-fullscreen");
    (header ?? main).append(fullscreenControl);
    updateFullscreenControl();
  }
  if (target === main) main.setAttribute("aria-busy", "false");
}

function openSaved() {
  const views = JSON.parse(bundled.textContent).views;
  if (!views?.length) throw new Error(labels.unavailable);
  main.replaceChildren();
  for (const value of views) {
    const section = document.createElement("section");
    section.className = "saved-view";
    main.append(section);
    render(value, undefined, section);
  }
  main.setAttribute("aria-busy", "false");
}

async function openLocal() {
  const response = await fetch("/state", { headers: { Authorization: "Bearer " + token } });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || labels.unavailable);
  render(result);
}

function applyTheme(context = {}) {
  hostTheme = context.theme ?? hostTheme;
  const dark = hostTheme ? hostTheme === "dark" : systemColor.matches;
  const root = document.documentElement;
  root.classList.toggle("wa-dark", dark);
  root.classList.toggle("wa-light", !dark);
  root.style.colorScheme = dark ? "dark" : "light";
  if (context.styles?.variables) {
    for (const variable of hostVariables) root.style.removeProperty(variable);
    applyHostStyleVariables(context.styles.variables, root);
    hostVariables = Object.keys(context.styles.variables);
  }
}

function applyHostChrome(context = {}) {
  if (context.styles?.css?.fonts) applyHostFonts(context.styles.css.fonts);
  if (context.safeAreaInsets) {
    const { top = 0, right = 0, bottom = 0, left = 0 } = context.safeAreaInsets;
    document.body.style.padding = `${top}px ${right}px ${bottom}px ${left}px`;
  }
}

async function openApp() {
  app.ontoolresult = ({ structuredContent, isError, content, _meta }) => {
    if (isError || !["requirements", "qa-results", "review", "qa-plan", "reflect", "reflect-proposals", "settings"].includes(structuredContent?.view)) {
      paintMessage(content?.find((item) => item.type === "text")?.text || labels.unavailable, true);
      return;
    }
    render(structuredContent, _meta);
  };
  app.onhostcontextchanged = (context) => {
    if (context.availableDisplayModes) displayModes = context.availableDisplayModes;
    if (context.displayMode) displayMode = context.displayMode;
    updateFullscreenControl();
    applyTheme(context);
    applyHostChrome(context);
  };
  app.onteardown = async () => {
    resetMedia();
    main.replaceChildren();
    return {};
  };
  await app.connect();
  displayModes = app.getHostContext()?.availableDisplayModes || [];
  displayMode = app.getHostContext()?.displayMode || "inline";
  updateFullscreenControl();
  applyTheme(app.getHostContext());
  applyHostChrome(app.getHostContext());
}

document.documentElement.lang = navigator.language;
document.documentElement.classList.toggle("qa-embedded", Boolean(app));
applyTheme();
systemColor.addEventListener("change", () => applyTheme());
paintMessage(labels.loading);
(app ? openApp() : bundled ? Promise.resolve().then(openSaved) : openLocal()).catch((error) => paintMessage(error.message || labels.unavailable, true));
