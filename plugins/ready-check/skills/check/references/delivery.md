# Delivery details

Read when offering or creating a PR/MR.

## Discover delivery options

- A matching CLI needs a read-only authenticated lookup of the exact repository and candidate base: for GitHub
  `gh repo view <host>/<owner>/<repo> --json nameWithOwner,url,defaultBranchRef`; for GitLab the project and
  branch lookup via `glab api` on the configured host. PATH presence or authentication alone is insufficient. Do
  not print tokens or credential diagnostics.
- A GitHub/GitLab connector (found via the client's tool discovery) qualifies only if it can read the matching
  repository and base ref and exposes PR/MR creation. For a self-hosted remote verify the provider and host; a
  connector for another host or a read-only one does not qualify.
- Prefer the named validation target branch, confirmed on the destination; suggest the live default branch when
  the validated comparison also covers it. The tracking ref is usually the feature branch's remote counterpart.
  Source and target must differ and the PR/MR comparison must match the checked diff. If a requested branch
  changes the checked scope, update the affected validation before publication.

## Create the PR/MR

Creation requires the user's selection of the stated destination and operations. Before writes, check the local
files, source ref and target comparison for changes against the verified scope, and look up an existing PR/MR
for the same repository, source and target (reuse its link if it matches the verified changes). Stage and commit
only approved files; if task and unrelated changes cannot be separated safely, return the chat text and explain.
Push only the selected source ref to the approved repository with a normal push; when a remote has several push
URLs, address the approved one directly or return the chat text. Confirm the remote head and comparison match the
checked work, then create with explicit repository and branch arguments:
`gh pr create --repo <destination> --head <source> --base <target>` with `--title` and `--body-file`, or
`glab mr create --repo <destination> --source-branch <source> --target-branch <target> --push=false --yes` with
`--title` and `--description-file` where available. For a fork use the integration's head-repository syntax. A
connector's creation action gets the same repository, source, target, title and body. Verify the returned link
and record it with the branches and English text in the report.
