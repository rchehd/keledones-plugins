import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { defineConfig } from "vite";
import { viteSingleFile } from "vite-plugin-singlefile";

const inputs = ["index.html", "ui.js", "ui.css", "qa-view.js", "qa-labels.json", "review-view.js", "review-code.js",
  "review.css", "review-labels.json", "decision-ui.js", "qa-plan-view.js", "qa-plan-labels.json", "requirements-view.js", "requirements-labels.json", "proposals-view.js", "proposals-labels.json",
  "dashboard.js", "dashboard.css", "vite.config.mjs", "package.json", "package-lock.json"];

function revisionTag() {
  return {
    name: "ready-check-ui-revision",
    transformIndexHtml() {
      const digest = createHash("sha256");
      for (const name of inputs) {
        const source = readFileSync(new URL(name, import.meta.url), "utf8").replaceAll("\r\n", "\n");
        digest.update(name).update("\0").update(source).update("\0");
      }
      return [{ tag: "meta", attrs: { name: "ready-check-ui-revision", content: digest.digest("hex") } }];
    },
  };
}

export default defineConfig({
  base: "./",
  publicDir: false,
  css: {
    postcss: {
      plugins: [{
        postcssPlugin: "ready-check-local-assets",
        AtRule: {
          import(rule) {
            if (/^(?:url\(\s*)?["']?(?:https?:)?\/\//i.test(rule.params)) rule.remove();
          },
        },
      }],
    },
  },
  plugins: [viteSingleFile(), revisionTag()],
  build: { license: { fileName: "THIRD_PARTY_NOTICES.md" } },
});
