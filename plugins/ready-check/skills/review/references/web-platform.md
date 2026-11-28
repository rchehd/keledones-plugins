# Web platform changes

Use when a change affects HTML, CSS, client-side browser APIs or their user-visible behavior, including
framework components and templates that render to the web. Consult only the relevant topics of the published
[Modern Web Guidance](https://developer.chrome.com/docs/modern-web-guidance) (dialogs, forms, accessibility,
loading, Core Web Vitals) without installing another plugin or running an external CLI; when unavailable, use
platform documentation and record material uncertainty.

- Read the supported browsers from the project's policy, Browserslist, test matrix or task requirements, and
  record what each source establishes; a build target alone does not. Check the feature against them with
  [Baseline](https://web.dev/baseline) and MDN compatibility data. If targets are unknown, record the uncertainty
  and clarify it when it affects an acceptance condition.
- Inspect feature detection, progressive enhancement and fallbacks: does the required behavior still work, and
  does the change regress keyboard, focus, motion or loading in the affected flow? Cite the guide and code.
- Send runtime questions to QA with the browser or condition, user action and expected outcome (for example a
  dialog's keyboard dismissal and focus restoration, or an older-browser fallback scenario or labelled simulation).

Guide recommendations inform the review; block only on a demonstrated defect against the task or supported
environment under the normal rules.
