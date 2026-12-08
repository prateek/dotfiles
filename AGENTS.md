# Agent Notes

This is the repo-specific contract for coding agents working in Prateek's dotfiles repo. Keep this file lean. Put repeatable maintenance workflow in the `code-gardening` skill, and keep deep topic guidance in the focused docs it points to.

## Repo Map

- `home/`: chezmoi source state. `.chezmoiroot` points here, so files materialize into `$HOME`.
- `home/.chezmoidata/`: committed structured data for package groups, machine types, the agent CLI catalogue (`agents.toml`, selected per machine by `agent_clis`), secrets, license targets, and template inputs.
- `home/.chezmoiscripts/`: idempotent setup run by `chezmoi apply`.
- `home/.chezmoitemplates/`: shared templates, including Brewfile, macOS defaults, and plist merge helpers.
- `.agents/`: repo-local agent surface for this checkout. Keep repo-specific guidance in root `AGENTS.md`; keep repo-local skills and tool adapters under `.agents/`.
- `home/dot_agents/`: chezmoi-managed machine agent surface. Machine-wide `AGENTS.md`, docs, and workflow conventions materialize under `~/.agents`.
- `agent-marketplace/`: portable machine-wide skill publishing project with its own justfile. It is sorted by origin: `vendor/` holds the one APM manifest, lock, and committed cache that serve all plugins; `src/` holds authored skills, patches, and overlays; `marketplace.toml` holds the catalog and each plugin's version, manifest, and selections. It sits outside the chezmoi source root.
- `src/<name>/`: authored programs installed onto `PATH`, each with its own build manifest and tests, which chezmoi builds or links from `home/` ([ADR 0063](docs/adr/0063-authored-programs-live-in-src.md)). `src/orcactl/` is the first; its chezmoi build arrives with the cutover in its [plan](docs/plans/orcactl-plan.md), and the [layout plan](docs/plans/repo-layout-plan.md) sequences the other moves.
- `home/dot_claude/`: chezmoi-managed Claude config for this machine. Claude reads the
  machine-wide instructions through `~/AGENTS.md` (`home/symlink_AGENTS.md`), not a
  `CLAUDE.md`; [Agent Surfaces](docs/references/chezmoi-architecture.md#agent-surfaces)
  has the loading rules.
- `home/dot_codex/`: chezmoi-managed Codex config for this machine.
- `scripts/`: focused helpers for packages, macOS/app config, Tart, traces, audits, and hooks.
- `docs/index.md`: router to current guidance and open plans. `docs/inventory.md` is the generated list of every doc; `docs/retired.md` is the ledger of docs that left the tree.
- `docs/document-lifecycle.md`: frontmatter contract, statuses, retirement rule, and validator rules for `docs/`.
- `docs/plans/`: non-trivial repo change plans.
- `docs/references/`: current operator-facing architecture and reference docs.
- `docs/runbooks/`: current step-by-step operational procedures.
- `docs/research/`: source-backed investigations and background reports.
- `docs/adr/`: architectural decisions.

Chezmoi is the ongoing command surface: prefer `chezmoi apply`, `chezmoi status`, `chezmoi diff`, `chezmoi verify`, `chezmoi managed`, and `chezmoi unmanaged` over adding a wrapper.

Keep repo-local and machine-level agent state separate. Files that define how agents work in this dotfiles checkout stay at the repo root or under repo-root `.agents/`. Machine-wide configuration stays under `home/` so chezmoi materializes it into `$HOME`. The portable `agent-marketplace/` publishing project is the exception: consumers materialize its built artifact.

This repo is public, so place content by audience. Portable config and the plumbing that consumes work content live here, and name the employer only as DAYJOB. Employer content, such as Slack maps, work skills, internal hosts, and the work repo's URL, lives in the work overlay. That is Prateek's user directory in the work repo, with doc fragments in `agents/docs/` and skills as plugins in its `agent-plugins/` marketplace. Secret values go to 1Password. The dormant `dotfiles-private` repo holds only work content too sensitive for the work repo. Read [ADR 0039](docs/adr/0039-work-overlay-in-work-repo.md) before adding work content.

Use the `agent-skill-management` skill for changes to `agent-marketplace/`,
apply-time skill/plugin render scripts, Codex or Claude rendered plugin
activation, and the related docs (`docs/references/agent-marketplace.md`,
`docs/adr/0023-apm-agent-marketplace-packaging.md`, `docs/adr/0025-shared-apm-acquisition.md`). Packages build as plugins and materialize into
`~/.agents/plugins` (the only skill projection; `~/.agents/skills` survives as
an empty stub for Codex runtime skills); do not commit source copies under
`home/dot_agents/skills`, `home/dot_claude/skills`, or
`home/dot_agents/plugins`.

Prefer upstream maintainers' repositories and native marketplaces over curated
mirrors or third-party aggregators for skills and plugins. Use the upstream
plugin when its catalog and activation controls support the client; keep local
adapters for compatibility needs and intentional customizations.

## Docs And Decisions

For substantial document creation, implementation planning, or revision that
changes what a reader should do, the pinned authoring owner is the checkout's
[doc-coauthoring skill](agent-marketplace/src/core/skills/doc-coauthoring/SKILL.md).
Resolve conflicting declarations using the client's instruction precedence; if
none wins, report the conflict and leave authoring pending. Read the selected
entrypoint and wait for its complete result. On a failed read, stop tool use and
report the declared path with authoring pending. Then follow that copy, resolving each
reference from the file that links it. Repository formats and document ownership
remain local.

When creating plans or ADRs, updating documented progress, settling research,
or completing documented work, read the checkout's
[document-lifecycle skill](agent-marketplace/src/core/skills/document-lifecycle/SKILL.md).
Its contract owns the shared rules; [Document Lifecycle](docs/document-lifecycle.md)
owns this repo's paths, commands, and exceptions. Use this checkout's version
when an installed plugin differs.

[docs/index.md](docs/index.md) routes to current guidance and open plans.
`just docs-inventory` regenerates [docs/inventory.md](docs/inventory.md);
`just docs-due` lists docs needing a decision. Validate changes with
`just test-docs-lifecycle`.

Repo terms live in [GLOSSARY.md](GLOSSARY.md); add a term there when a session
settles one. `README.md` stays user-facing and tiny. Keep durable repo conventions
here or in focused docs, and one-off session notes in the task report.
Disposable experiments belong in ignored scratch directories; retain useful
findings in the appropriate document and remove resolved experiment scaffolding.

## Common Commands

- Preview managed state: `chezmoi diff`, `chezmoi status`, `chezmoi apply --dry-run --verbose --exclude=scripts`.
- Render package input: `scripts/packages/render-brewfile --machine-type <type>` (ci/personal/homelab/work).
- Package/app audits: `scripts/audit/brew-inventory.sh`, `scripts/audit/brewfile-usage.sh`, `scripts/audit/app-inventory.sh`.
- Fresh-shell checks: `scripts/audit/zsh-fresh-shells.zsh verify` and `bench`.
- Docs lifecycle checks: `just test-docs-lifecycle` for the local diff and `DOCS_LIFECYCLE_BASE=origin/master just test-docs-lifecycle` for a full branch check. `just docs-inventory` after frontmatter changes; `just docs-due` for docs needing a decision.
- Task runner: `just` at the repo root and in `agent-marketplace/`. `just --list` is the current index of recipes.
- Test index: `tests/README.md`.
- Tart local install lane: `docs/runbooks/tart-mini-validation.md`.
- Worktree workflow: `home/dot_agents/docs/worktrees.md`.
- Git/commit workflow: `home/dot_agents/docs/git.md`.
- Landing: use the published `land-changes` skill with [dotfiles landing guidance](docs/runbooks/dotfiles-landing.md) for local checks and the post-landing chezmoi preview.
- New-machine bootstrap (agent-assisted): if the machine will run AI agents,
  also onboard it into the session archive — add `wiki_host_alias` under its
  `[machines.host.<hostname>]` layer in `home/.chezmoidata/machines.toml`
  (unique, non-empty; `<hostname>` is the `LocalHostName`, which apply pins
  as `HostName`), `chezmoi apply`, and after its first successful sync
  add the alias to `health/expected-hosts` in `prateek/wiki-agent-sessions`.
  Full steps: the `agent-session-wiki` skill (utils-agent package).

## Chezmoi And App Config

- Keep app config readable at the native target path under `home/` when possible.
- Choose app-config checks using the [useful-test criteria](#validation).
- Apply-time hooks that consult expensive external state (brew, mise, launchctl) snapshot it once at startup and reconcile against the snapshot, tracking their own mutations in-memory; never re-query per item. See `scripts/packages/reconcile-fork-installs`.
- Nested preference plists use a desired-plist fragment at `home/.chezmoitemplates/<bundle-id>.plist.tmpl` driven by a 3-line `modify_` stub through the shared merge engine.
- Plist fragments are Go templates. If a plist value contains literal `{{` or `}}`, escape it, as with Moom geometry strings.
- Non-plist payloads that should not be templated stay under `home/.chezmoiassets/` and load via `include`, not `includeTemplate`.
- Do not reintroduce `home/.chezmoidata/apps/*.toml`; that mechanism was retired with `bin/dotfiles`.
- Gate optional app config in `home/.chezmoiignore`. Do not render empty placeholder config for absent apps.
- When config or agent guidance differs by machine, decide it at apply: add a flat feature to `machines.toml`, read it through `features.tmpl`, and render only that machine's branch. Do not ship every branch with a runtime probe for the agent or script to choose. Keep a runtime check only for state apply cannot know, as `devbox_orca_tunnel` does for the box name. `slack_playbook` is the worked example.
- Secret-backed configs and licenses are private templates under `home/`, driven by `home/.chezmoidata/secrets.toml` and `licenses.toml`; store only obfuscated `op://` refs.
- Raw app captures live under `${XDG_STATE_HOME:-~/.local/state}/dotfiles/captures/`, not in the repo.
- Mac App Store entries are opt-in with `DOTFILES_INSTALL_MAS_APPS=true`.
- Setapp-managed apps install from `setapp_apps` in `packages.toml`: `run_after_22-setapp-apps` downloads each app's vendor archive from Setapp's store API and unpacks it (Setapp's XPC install service rejects third-party callers; see [ADR 0024](docs/adr/0024-setapp-subscription-app-installs.md)). Names must match the Setapp catalogue exactly. The hook installs and never uninstalls, and skips with a warning until Setapp is installed; apps license on first launch. Do not add config for a Setapp app that is not in `setapp_apps`.
- Chrome extension settings are not snapshotted from user profiles. Prefer Chrome Sync or extension-native export.

## Shell Startup

Shell load order:

```text
zshenv -> zprofile -> zshrc -> init.sh -> zinit-init.zsh -> lib/*.zsh -> extra/*.zsh
```

- An env var that must reach **every** shell — including inherited-`ZDOTDIR` ones (agent tool-shells, `make` children, nested subshells) — belongs in `$ZDOTDIR/.zshenv` (`home/dot_config/zsh/dot_zshenv.tmpl`), not `$HOME/.zshenv`. zsh reads exactly one `.zshenv`, chosen at startup by whether `ZDOTDIR` is set: unset reads `$HOME/.zshenv`, set reads `$ZDOTDIR/.zshenv`. `$HOME/.zshenv` (`home/dot_zshenv.tmpl`) is a thin bootstrap that sets `ZDOTDIR` and sources `$ZDOTDIR/.zshenv`, so the unset path lands the same env.
- Verify env-var placement in both startup paths with any inherited value cleared, so the shell must re-derive it: `env -u VAR zsh -c 'echo $VAR'` (set `ZDOTDIR`) and `env -u VAR -u ZDOTDIR zsh -c 'echo $VAR'` (unset) must both print it. A parent that already exports `VAR` masks a wrong placement.
- Keep baseline `PATH` entries in `zprofile`'s `path=(...)` array, not ad hoc `export PATH=...` snippets in `zshrc`.
- Keep host-local shell secrets and env overlays in `$HOME/.zprofile.local` or `$HOME/.zshrc.local`; they are sourced by managed zsh startup and ignored by chezmoi.
- Prefer explicit directories like `$HOME/go/bin` over indirect env vars like `$GOPATH/bin` for shell PATH setup.
- When startup only needs mise shims, add `$HOME/.local/share/mise/shims` to `zprofile` instead of running `mise activate --shims` on every shell.
- Reserve `zshrc` PATH mutations for interactive or late overlays only.
- Prefer autoloaded wrappers for optional or conflicting CLIs instead of source-time aliases.
- For zoxide, prefer lazy wrappers plus `zoxide init zsh --cmd j`; keep `zi` reserved for zinit.
- Avoid source-time command substitutions such as `$(brew --prefix)`. Prefer `HOMEBREW_PREFIX`, `whence -p`, or resolution at call time.
- Guard shell widgets and key-binding scripts behind `[[ -o zle ]]`.
- Use a real PTY login shell for shell widget/keymap debugging; `zsh -ic` can lie about ZLE.
- Synthetic shell harnesses must set `DOTFILES_SKIP_LAUNCHCTL_SYNC=1`.
- If syncing `PATH` into `launchctl`, compare against `launchctl getenv PATH`, not a persistent cache file.

## Validation

When adding, migrating, replacing, or removing tests, read [tests/README.md](tests/README.md)
for framework/seam selection, fixture isolation, execution lanes, and focused checks.
Use `testing-philosophy` for test design and omission decisions, and Matt Pocock's
`tdd` skill for test-first work.

- A useful test protects a named caller-visible guarantee, catches a plausible regression, and survives a behavior-preserving rewrite. Agree its public seam before adding coverage; reuse existing agreement.
- Exercise real repo behavior with independent expected examples. Preserve transformation, ownership, security, and meaningful failure assertions when consolidating tests.
- Account for every removed or replaced assertion with retained coverage or an explicit cost tradeoff. Never weaken a test to make it pass.
- For regressions, observe the intended failure before fixing it. Run the smallest relevant checks, inspect their output, and assert expected errors.
- Docs/config-only changes use render, parse, or link checks appropriate to their risk. The tests index and `.github/workflows` describe current execution lanes.
- CI does not boot a full macOS VM. Tart and native app adoption are separate local validation lanes.

## Dependency And Tooling Gotchas

- Disable optional tool telemetry, usage analytics, tracking and crash uploads when installing, configuring or evaluating tools. Check version-matched controls before first launch, neutralize inherited opt-ins, and verify the effective settings. Record any reporting that cannot be disabled; do not treat a generic opt-out variable as proof. Website requests and local diagnostic logs are separate from tool telemetry.
- Python imports must be declared in `pyproject.toml`; add stubs and build-system dependency mirrors when typecheck/build rules need them.
- When testing, evaluating, or selecting a specific CLI version, prefer mise (`mise use`, `mise link`, or a repo-owned `mise run <tool>:use` task) over swapping Homebrew/npm/cargo/pipx installs. Use ignored `mise.local.toml` for per-worktree experiments; commit durable machine-wide selections under `home/dot_config/mise/`.
- For skill-creator eval review (the human-review HTML over an iteration directory), default to `scripts/eval-review.py`. Use the canonical skill viewer (`generate_review.py`) only if the user explicitly asks for it.
- After editing a skill, validate it. Frontmatter/parser drift has bitten this repo before.
- A cask marked `auto_updates` never moves through `brew bundle`, which only installs, so its bundle stays at whatever version the machine was set up with while the app self-updates its own internals. The app's version string reports the newer layer and hides the split; check `brew list --cask --versions` and reach for `brew upgrade --cask --greedy <name>` when a feature lives in the bundle. Obsidian's CLI is the worked example (`run_after_13-obsidian-cli.sh.tmpl`).
- If CI says to run the build file generator and provides a diff, apply that diff exactly when local generation is blocked by auth/network/private module issues.
- Use `git diff --check` before handoff on non-trivial docs or code changes.
