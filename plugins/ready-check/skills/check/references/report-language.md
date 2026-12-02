# Report language

Use the language of the current conversation for every human-facing report, plan and result, including
the saved Markdown and the local HTML. Use the user's own messages to resolve it. A slash command,
pasted log, ticket text, repository language, template or client locale alone is insufficient. If the
conversation leaves the language unclear, ask once with the native question tool before writing the
report and use the answer throughout. Honor an explicit language choice in this chat.

Fill templates in that language. Translate every visible title, section heading, list label, table
header, status, empty state, media caption and chart label. For example in a Ukrainian report, use
“Обсяг перевірки”, “Стан вимоги”, “Уточнено” and “Не вибрано” for check selection, clarity, defined and
not selected. Keep file paths, commands, identifiers and exact source or diagnostic quotes as code
where needed. Keep the task metadata keys and canonical values in the report template's hidden
comment and in machine-readable tool inputs. Keep commit and PR/MR drafts in English.

When updating a report written in another language, translate the complete visible report together.
Preserve prior evidence, IDs and metadata. Before sharing any version, check the heading, table
headers, statuses, links and generated labels for stray template or tool text.

## Write for the person making the decision

Put the behavior and its consequence first. Use a short title that names the action or problem. Use the same
wording in the widget input and Markdown. Explain a technical term when it matters to the decision. Put raw
output, commands, config keys and exact values in the steps or evidence so they are available for verification.
Preserve distinctions the requirement depends on, such as a missing value versus an empty list.

- **QA plan** names what to check, what should happen and why it matters. Then give runnable steps and the
  evidence to capture. Example wording is “When the setting is absent, the application should use no identifier.”
- **QA results** say what happened and what was expected in terms of visible behavior. On failure, name the
  consequence and point to the decisive evidence. Example wording is “The configured identifier was used.
  When the setting was absent, the application returned no identifier.” Keep exact return types and raw output
  in the log excerpt unless the type itself is the requirement.
- **Review** uses the Conventional Comments label and describes the problem in the title. State what triggers it,
  who or what it affects, and how the behavior should change. Point to the exact code that supports the finding.
  Example wording is “Saving a record clears its display name. Users who edit only the description lose the saved name.”
