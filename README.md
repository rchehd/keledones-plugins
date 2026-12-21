<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/logo-dark.svg">
    <img src="assets/logo.svg" alt="Keledones" width="120">
  </picture>
</p>

# Keledones

Plugins for AI coding agents (Claude Code, Codex, Cursor). This repository is the catalog: the root holds one catalog
per client, and each plugin's source lives in its own repository.

`plugins/*` are release copies. A release in a plugin repository opens a pull request here that replaces the copy and
updates the catalogs. Do not edit plugin files in this repository by hand; change the plugin in its source repository.

| Plugin | Source | Description | Clients |
| --- | --- | --- | --- |
| Ready Check · Review & QA (`ready`) | [rchehd/ready-check](https://github.com/rchehd/ready-check) | Checks task requirements through static analysis, code review and behavioral QA. Drafts PRs and task comments on request. | Claude Code, Codex, Cursor |
| Keledones themes (`keledones-themes`) | [rchehd/keledones-themes](https://github.com/rchehd/keledones-themes) | Looks for the Claude app: Keledones and Graphite, switched with `/look` | Claude Code (desktop and mobile app) |
| Gnothi · AI Work Profile (`gnothi`) | [rchehd/gnothi](https://github.com/rchehd/gnothi) | A private portrait of how you work with AI, from agent sessions and ordinary chats | Claude Code, Codex, Cursor |

## Install

Claude Code:

```sh
claude plugin marketplace add rchehd/keledones-plugins
claude plugin install ready@keledones
claude plugin install keledones-themes@keledones
claude plugin install gnothi@keledones
```

Codex:

```sh
codex plugin marketplace add rchehd/keledones-plugins
codex plugin add ready@keledones
codex plugin add gnothi@keledones
```

Then open `/hooks` in Codex and trust the plugin's three hooks; Codex runs them only after that and may ask
again after each plugin update.

Cursor: **Customize → From GitHub Repository** with `rchehd/keledones-plugins`, or a team admin adds it under
**Dashboard → Plugins & MCPs → Add Marketplace → Import from Repo**.

For local development, pass the path of this checkout to your client.

### Install an individual plugin

Download the ZIP you want from the releases of the plugin's repository:
[Ready Check](https://github.com/rchehd/ready-check/releases), [Gnothi](https://github.com/rchehd/gnothi/releases) or
[Keledones themes](https://github.com/rchehd/keledones-themes/releases). Each ZIP contains one plugin folder.

- **Claude Desktop**. Upload the ZIP from **Customize → Plugins**. Keledones Themes applies the looks in the Claude app.
  [Claude plugin installation](https://support.claude.com/en/articles/13837440-use-plugins-in-claude)
- **Claude Code CLI**. Extract the ZIP and start Claude Code with `claude --plugin-dir /path/to/plugin-folder`.
- **Codex**. Extract Ready Check or Gnothi and add that folder to your personal local marketplace. Select the plugin
  in the Plugins Directory. Trust Ready Check's hooks from `/hooks` after installation.
  [Codex local plugin setup](https://developers.openai.com/plugins/build/plugins#install-a-local-plugin-manually)
- **Cursor**. Extract the `ready-check` or `gnothi` folder into `~/.cursor/plugins/local/` and reload Cursor.
  You can also load the extracted folder for a CLI session with `agent --plugin-dir /path/to/plugin-folder`.
  [Cursor local plugin setup](https://cursor.com/docs/plugins)

## CI and releases

Pull requests that are ready for review run the catalog checks. Plugin tests run in each plugin repository.

To release a plugin, push a version tag such as `v0.2.12` in its repository. The tag must equal `v` plus the manifest
version. The plugin workflow tests it, publishes the ZIP on its own GitHub Releases and opens a pull request into `develop`
here (`release/<plugin>-v<version>`) that replaces `plugins/<folder>` with the package and updates the catalogs. The
workflow needs a `MARKETPLACE_TOKEN` secret in the plugin repository: a token with write access to this repository.

Merging `develop` into `main` publishes the plugins. When a pull request is merged into `main`, the **Release** workflow creates a `<plugin>-v<version>` release here with the pull
request description as notes. A catalog entry without a `version` produces no release.

## Layout

| Path | Purpose |
| --- | --- |
| `.claude-plugin/marketplace.json` | Claude Code catalog |
| `.agents/plugins/marketplace.json` | Codex catalog |
| `.cursor-plugin/marketplace.json` | Cursor catalog |
| `plugins/<name>/` | Release copy of one plugin, updated by pull requests from its repository |
| `.github/workflows/catalog.yml` | Catalog checks |
| `.github/workflows/ci.yml` | Catalog checks for pull requests and manual runs |
| `.github/workflows/release.yml` | GitHub release for each plugin updated by a merged pull request |

## Add a plugin

1. Create the plugin in its own repository with a manifest for each client it supports: `.claude-plugin/plugin.json`,
   `.codex-plugin/plugin.json`, `.cursor-plugin/plugin.json`.
2. Copy the release workflow, `.github/scripts/build-package.py` and the `MARKETPLACE_TOKEN` secret from an existing
   plugin repository, and set the workflow's `FOLDER` to the plugin's folder name here.
3. Push a tag `v<version>`. The workflow opens the pull request that adds the plugin and its catalog entries.
4. Run `python3 -B scripts/validate-catalog.py` and `python3 -B -m unittest discover -s tests` before merging.

Users get an update when the plugin raises `version` in its manifests.
