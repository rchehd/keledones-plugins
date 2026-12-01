import { App, applyHostStyleVariables } from "@modelcontextprotocol/ext-apps";
import "@awesome.me/webawesome/dist/styles/webawesome.css";
import "@awesome.me/webawesome/dist/styles/themes/awesome.css";
import "./ui.css";
import strings from "./qa-labels.json";
import { renderDashboard } from "./dashboard.js";
import { renderQA } from "./qa-view.js";
import { renderReview } from "./review-view.js";
import { renderQAPlan } from "./qa-plan-view.js";
import { renderProposals } from "./proposals-view.js";
import "./review.css";

const main = document.getElementById("ready-check");
const token = location.hash.slice(1);
const app = window.parent !== window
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

async function appMedia(handle, asset) {
  const capabilities = app.getHostCapabilities();
  if (capabilities?.serverResources) {
    const uri = "ready-check-media://evidence/" + encodeURIComponent(handle) + "/" + encodeURIComponent(asset.path);
    const reply = await app.readServerResource({ uri }, { timeout: 10000 }).catch(() => null);
    const media = reply?.contents?.find((item) => item.uri === uri && item.blob);
    if (media) return media;
  }
  if (capabilities?.serverTools) {
    const reply = await app.callServerTool({ name: "read_qa_media", arguments: { handle, path: asset.path } },
      { timeout: 10000 }).catch(() => null);
    if (reply?.structuredContent?.blob) return reply.structuredContent;
  }
  throw new Error("QA media unavailable");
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
    const { mimeType, blob } = Object.hasOwn(previews, asset.path)
      ? previews[asset.path]
      : await appMedia(value.handle, asset);
    if (!current || typeof blob !== "string") throw new Error("QA media unavailable");
    const dataUrl = () => "data:" + mimeType + ";base64," + blob;
    if (images.includes(mimeType)) return { url: dataUrl() };
    if (!clips.includes(mimeType)) throw new Error("Unsupported QA media type");
    const bytes = Uint8Array.from(atob(blob), (character) => character.charCodeAt(0));
    const url = URL.createObjectURL(new Blob([bytes], { type: mimeType }));
    urls.add(url);
    return { url, fallback: dataUrl };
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

async function downloadAppArtifact(value, asset, loadMedia) {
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

function decisionWorkflow(value, name, key) {
  return {
    save: value.handle && app?.getHostCapabilities()?.serverTools && (async (payload) => {
      const request = { name, arguments: { handle: value.handle, [key]: payload } };
      const reply = await app.callServerTool(request, { timeout: 10000 }).catch(() => null);
      return reply?.structuredContent;
    }),
    send: async (text) => {
      const reply = await app.sendMessage({ role: "user", content: [{ type: "text", text }] },
        { timeout: 5000 }).catch(() => null);
      return Boolean(reply && !reply.isError);
    },
  };
}

async function changeDisplayMode(mode) {
  if (!app?.getHostContext()?.availableDisplayModes?.includes(mode)) return false;
  const reply = await app.requestDisplayMode({ mode }, { timeout: 1500 }).catch(() => null);
  return reply?.mode === mode;
}

function render(value, meta) {
  resetMedia();
  const reflect = value.view === "reflect";
  const locale = typeof value.data.locale === "string" ? value.data.locale : (reflect ? navigator.language : "en");
  const defaults = labelsFor(locale);
  const custom = value.data.labels;
  labels = reflect ? defaults : { ...defaults, ...custom };
  document.documentElement.lang = locale;
  document.documentElement.classList.toggle("qa-evidence", !reflect || Boolean(app));
  main.replaceChildren();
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
    main.append(panel);
    renderDashboard(body, value.data);
  } else if (reflect) {
    const header = document.createElement("header");
    const title = document.createElement("h1");
    title.textContent = value.data.title;
    const summary = document.createElement("p");
    summary.className = "meta";
    summary.textContent = value.data.summary || "";
    header.append(title, summary);
    main.append(header);
    renderDashboard(main, value.data);
  } else if (value.view === "review") {
    renderReview(main, value, labels, decisionWorkflow(value, "submit_review_decisions", "rows"));
  } else if (value.view === "reflect-proposals") {
    renderProposals(main, value, labels, decisionWorkflow(value, "submit_reflect_proposals", "rows"));
  } else if (value.view === "qa-plan") {
    renderQAPlan(main, value, labels, decisionWorkflow(value, "submit_qa_plan_decision", "decision"));
  } else {
    const loadMedia = mediaLoader(value, value.embeddedMedia ?? meta?.previews ?? {});
    renderQA(main, value, {
      labels, locale, loadMedia, changeDisplayMode,
      workflow: decisionWorkflow(value, "submit_qa_decisions", "rows"),
      localAssetUrl: !app && ((asset, download) => assetUrl(asset, token, value.revision, download)),
      downloadArtifact: app && ((asset) => downloadAppArtifact(value, asset, loadMedia)),
    });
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

async function openApp() {
  app.ontoolresult = ({ structuredContent, isError, content, _meta }) => {
    if (isError || !["qa-results", "review", "qa-plan", "reflect", "reflect-proposals"].includes(structuredContent?.view)) {
      paintMessage(content?.find((item) => item.type === "text")?.text || labels.unavailable, true);
      return;
    }
    render(structuredContent, _meta);
  };
  app.onhostcontextchanged = (context) => applyTheme(context);
  app.onteardown = async () => {
    resetMedia();
    main.replaceChildren();
    return {};
  };
  await app.connect();
  applyTheme(app.getHostContext());
}

document.documentElement.lang = navigator.language;
document.documentElement.classList.toggle("qa-embedded", Boolean(app));
applyTheme();
systemColor.addEventListener("change", () => applyTheme());
paintMessage(labels.loading);
(app ? openApp() : openLocal()).catch((error) => paintMessage(error.message || labels.unavailable, true));
