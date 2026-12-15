---
status: current
doc_type: reference
summary: "Dotfiles source-state architecture and validation entrypoints."
created: 2026-04-27
updated: 2026-12-15
related:
  - ../index.md
  - ../adr/0006-chezmoi-migration-prototype.md
  - ../adr/0021-shared-plist-verification.md
  - ../adr/0030-touchid-sudo.md
  - chezmoi-hook-lifecycle.md
status_detail: "Current architecture reference. Historical migration detail lives in ADRs and git history."
---

# Chezmoi Architecture

This document describes the steady-state dotfiles architecture. It is not a
migration log. Use [ADR 0006](../adr/0006-chezmoi-migration-prototype.md) for the
decision record and git history for implementation archaeology. Source-state
terms (`home/`, bootstrap, `.chezmoidata/`, captures) are defined in the
[glossary](../../GLOSSARY.md#chezmoi-source-state). Day-to-day chezmoi
commands, rollback, the Homebrew tuning variables, and readable `op://`
reference handling live in the
[chezmoi-management skill](../../.agents/skills/chezmoi-management/SKILL.md)
and its references.

## Operating Model

- The canonical checkout is `~/dotfiles`.
- Chezmoi owns home-directory source state from `home/`; `.chezmoiroot` points
  there, so paths under `home/` materialize into `$HOME`.
- Chezmoi is the ongoing command surface: use `chezmoi diff`, `chezmoi status`,
  `chezmoi verify`, and `chezmoi apply`.
- Repo-local agent files stay at the repo root or under `.agents/`.
- Machine-level agent config lives under `home/dot_agents/`, `home/dot_codex/`
  (personal/homelab only, gated on the `codex` package group), and
  `home/dot_claude/`.
- Local observations, captures, accounts, app runtime state, and machine-only
  overrides stay out of git.
- Per-machine identity lives only in the rendered
  `~/.config/chezmoi/chezmoi.toml`: the resolved `dotfiles_dir`,
  `[data.machines_local]` overrides, the work overlay's repo and branch, and
  readable `[data.secrets.refs]`. `.chezmoiignore` keeps that file unmanaged
  and `chezmoi init` carries those blocks across a re-render. The work
  overlay identity and readable `op://` refs are the items that never reach
  this public repo; host layers in `home/.chezmoidata/machines.toml` are
  keyed by hostname and are committed by design.

## Source Layout

```text
home/
  .chezmoi.toml.tmpl          # first-machine prompts and local data defaults
  .chezmoidata/               # committed structured desired state
  .chezmoiassets/             # non-template payloads consumed by templates
  .chezmoiscripts/            # idempotent apply-time setup
  .chezmoitemplates/          # shared templates and plist merge fragments
  dot_agents/                 # ~/.agents machine-wide agent surface
  dot_codex/                  # ~/.codex Codex config (personal/homelab only)
  dot_claude/                 # ~/.claude machine-wide Claude config
  dot_config/                 # XDG config targets
  Library/                    # macOS app config targets
src/<name>/                   # authored programs installed onto PATH, each with its own manifest and tests (ADR 0063)
scripts/                      # checkout-run machinery: hooks, reconcilers, audits, VM, trace tooling
tests/                        # focused regression tests
docs/                         # lifecycle-tracked docs and ADRs
```

Use one `home/Library/` tree. Apply `private_` to the specific files or
directories that need private permissions; do not create a separate
`private_Library/` source root.

## Bootstrap And Apply

Bootstrap is:

```sh
xcode-select --install
sh -c "$(curl -fsLS get.chezmoi.io)" -- init --apply --source ~/dotfiles prateek
```

There is no durable `install.sh` or `bootstrap.sh`.

Chezmoi scripts under `home/.chezmoiscripts/` handle package installation,
mise runtime setup, selected macOS defaults, and
post-apply verification. Use `run_once_before_` for prerequisites and
`run_onchange_after_` for work that should rerun when the rendered script
changes.

Scripts must be idempotent. A rerun should converge or report a clear blocker.

- Scripts resolve paths from explicit XDG variables with their defaults
  (`${XDG_STATE_HOME:-$HOME/.local/state}`), from `.chezmoi.sourceDir`, or
  from the rendered `dotfiles_dir` value. None infers the repo from the
  process working directory.
- A script that needs secrets, a GUI session, a TCC grant, or administrator
  access is gated by the layered machine facts. When the gate is open but the
  prerequisite is missing, it stops or warns with the exact manual step (the
  apply preflight's keychain command, `launchctl bootstrap gui/$(id -u)
  <plist>`), never a guess.
- A dependency that is only a repository comes in as a `git-repo` external
  declared in `home/.chezmoitemplates/externals.toml.tmpl`, which
  `home/.chezmoiexternal.toml.tmpl` renders, not through a script's
  `git clone`. zinit and the work overlay arrive that way. chezmoi only
  clones them; `run_before_06-refresh-externals` pulls each one at the start
  of every apply. A plain `chezmoi apply` therefore checks every external for
  updates, and every target rendered later in the same run sees the pulled
  checkout.
- A failed pull warns, names the external and the commit the apply keeps, and
  lets the apply finish: offline or off VPN you get a complete apply against
  the checkout already on disk, and the next online apply picks up the
  update. chezmoi's own refresh is not used because a failed `git pull`
  there aborts the whole apply, and because chezmoi applies targets in path
  order, so `~/.claude`, `~/.codex`, and `~/.cursor` would render from the
  overlay as it was before the pull.
- Anything read at template time from an external stays out of
  `.chezmoiignore`, `.chezmoiexternal`, and `.chezmoidata`. chezmoi renders
  those once, before any script or external runs, so a gate on an external's
  files lags one apply behind. Gate on the feature, and have an after-script
  warn about what the checkout lacks, as `run_after_42-pi-gateway-links` does
  for Pi's gateway links.
- The work overlay can track a file elsewhere in the work repo instead of
  copying it: it commits a relative symlink and lists the target's directory
  in its `sparse-paths` file, which `run_after_36a-work-overlay-sparse` adds
  to the checkout. Pi's gateway `models.json` arrives that way. Pi's links on
  the laptop never point into the clone, which every apply pulls: they point
  at reviewed copies under `$XDG_STATE_HOME/dotfiles/pi-gateway`, which
  `run_after_42-pi-gateway-links` refreshes through
  `scripts/pi/reviewed-gateway-copies.mjs`. A tracked `models.json` is copied
  only when every provider matches the entry in the overlay's `reviewed.json`
  field for field apart from its models, and each model sets only display,
  pricing, and limit fields. So a model added upstream arrives on the next
  apply, while a changed, added, removed, or renamed provider, or a model that
  sets its own endpoint or headers, keeps the last reviewed copy until
  `reviewed.json` is updated in the work repo. The gateway's Pi extensions
  must be copies held in the overlay, and the script names any that differ
  from upstream. `reviewed.json` is a commit in the overlay, not an enforced
  review: the work repo does not require one. On a devbox, `pi_agentd_gateway` links `models.json` to the
  file agentd generates in its pi agent homes instead, read at template time.
  The apply never writes those homes, so the link appears on the first apply
  after agentd writes the file (on a fresh box, the apply after agentd's first
  start), and agentd's generated file skips the overlay's review. While
  agentd writes no file, as when the box's `aiGateway` setting is off so
  Claude Code stays on direct Vertex, the link goes instead to
  `$XDG_STATE_HOME/dotfiles/pi-gateway/devbox/models.json`, which
  `run_after_42-pi-gateway-links` derives with `reviewed-gateway-copies.mjs
  --derive`. It takes the upstream provider that the overlay's
  `pi/devbox-gateway.json` names, through the same review as the laptop's
  copy, and gives it that file's endpoint, token command and provider name.
  Upstream's `anthropic` override is left out, so Pi's Claude stays on Vertex.
  The fallback is a stopgap until the gateway can be switched per tool or
  devboxes stay on it. To back it out, delete the `derived` branch in
  `pi-gateway-links.tmpl` and in script 42, plus the overlay's
  `devbox-gateway.json`; the devbox link then follows agentd's file alone.
  The two features cannot both be on.

## Packages And Tools

- Reusable package groups (`[packages.groups.*]`: `core`, `mac-desktop`,
  `ai-agent-apps`, `developer-tools`, `apple-development`, `work-apps`,
  `personal-apps`, `homelab-overlay`) live in
  `home/.chezmoidata/packages.toml`.
- Selection is driven by a single axis, `machine_type`. Each type composes a set
  of groups via the layered `home/.chezmoidata/machines.toml` table
  (`[machines.type.*].groups`), resolved by `home/.chezmoitemplates/features.tmpl`:
  `ci=[core]`,
  `work=[core,mac-desktop,ai-agent-apps,developer-tools,work-apps,forks]`,
  `personal=[core,mac-desktop,ai-agent-apps,developer-tools,personal-apps,forks]`,
  and `homelab=[core,ai-agent-apps,developer-tools,apple-development,homelab-overlay]`.
  Work omits personal apps and Apple/iOS tooling; personal omits Apple/iOS
  tooling for now; homelab keeps Apple tooling, remote/admin tools, and AI agent
  apps (agentsview + Orca) without the full interactive desktop surface. `ci` is
  the minimal CI/Tart/audit tier and a first-class `machine_type` prompt choice.
  See
  [ADR 0010](../adr/0010-machine-type-package-selection.md) and the config-gating
  convention in [ADR 0012](../adr/0012-config-gating-convention.md).
- Agent CLIs are a second per-type list, `agent_clis`, validated against the
  catalogue in `home/.chezmoidata/agents.toml` and resolved by
  `home/.chezmoitemplates/agents.tmpl`. The mise harness entries, adapter
  formulae (`codex-acp`), the Claude/Codex/cursor-agent install hooks, the
  `.codex`/`.pi`/`.cursor` gates, the plugin reconcile hooks, the acpx route
  check, and Orca's agent picker all read that selection; no package group
  mirrors it ([ADR 0041](../adr/0041-agent-clis-single-declaration.md)).
- `home/.chezmoitemplates/brewfile.tmpl` renders the Brewfile input as the union
  of each section across the selected machine type's groups, deduped by name.
  `package-cask-enabled.tmpl` gates app config the same way. Both read the
  selected groups from the `features.tmpl` resolver, which resolves
  `machine_type` from `[data]` (default `personal`).
- `home/.chezmoiscripts/run_onchange_after_10-brew-bundle.sh.tmpl` runs
  `brew bundle` from that rendered input. The rendered Brewfile marks every
  declared tap `trusted: true`, which trusts its formulae and casks, and the
  script pre-taps declared taps before Bundle runs.
- `scripts/packages/render-brewfile --machine-type <type>` is the audit and CI
  entrypoint for the same template. It renders as the type's declared `os`, so
  the output does not depend on the host.
- Mac App Store entries render only when `DOTFILES_INSTALL_MAS_APPS=true` or
  `--include-mas` is used.
- Mise owns active tool selection and shims. See
  [Mise Tool Management](mise-tool-management.md).
- Mise installs Ruby from precompiled builds with `github_attestations =
  false` (`home/dot_config/mise/conf.d/runtimes.toml`). A fresh bootstrap
  usually runs before GitHub auth exists, and unauthenticated attestation
  checks exhaust the public API rate limit mid-install. The Tart install-log
  scanner flags that failure signature.

## Config Gating

`[data]` in `home/.chezmoi.toml.tmpl` holds identity only: `machine_type` (the
sole first-run prompt, also selectable with `chezmoi init --promptChoice
'machine_type=<type>'`), the `xdg_*`/`dotfiles_dir` paths, `jamf_policy_id`, and
on work machines the `work_overlay` repo, branch, and directory
([ADR 0039](../adr/0039-work-overlay-in-work-repo.md)). All
machine behavior — package groups, install scripts, macOS defaults, secrets, the
work overlay, the elevation method — is composed at apply time from the layered
`home/.chezmoidata/machines.toml` table, resolved by
`home/.chezmoitemplates/features.tmpl`. Layers merge low→high:
`defaults < os.<os> < type.<machine_type> < host.<hostname>` < host-local
`[data].machines_local`; consumers read it with one
`{{- $f := includeTemplate "features.tmpl" . | fromJson -}}`. Every type layer
declares its `os`, which picks the `os.<os>` layer; no other layer may set it
([ADR 0040](../adr/0040-devbox-machine-type.md)). Per-machine
exceptions go in a host-local `[data].machines_local` block; apply-time runtime
switches (`DOTFILES_SKIP_*`, etc.) stay separate and are never managed desired
state. See [ADR 0012](../adr/0012-config-gating-convention.md) for the convention
and the missing-key / `default`-both-arms gotchas.

## Host identity and apply preflight

`host.<hostname>` keys on `.chezmoi.hostname`, the kernel hostname before its
first dot. While macOS `HostName` is unset, the kernel hostname comes from
DHCP or reverse DNS, and many routers answer `Mac`, so no host layer matches.
Name host layers after `LocalHostName` (the Sharing-pane name).

The apply pre-hook renders `.chezmoitemplates/apply-preflight.sh.tmpl` and runs
it before chezmoi computes any target; a failure aborts the apply. It:

- pins `HostName` to `<LocalHostName>.local` with administrator access on
  machines with `pin_hostname` (personal and homelab) when `HostName` is unset.
  The `.local` suffix keeps `gethostname()` resolvable through Bonjour; a bare
  name has no DNS entry and breaks tools that resolve their own hostname. An
  explicit `HostName`, such as one Jamf assigns, is left alone. chezmoi resolved
  the hostname before the hook ran, so when pinning changes it the hook aborts
  that apply and asks for a rerun.
- warns when `agent_session_wiki` is on but no host layer supplies
  `wiki_host_alias`, because the session-archive sync fails closed without it.
- ensures the 1Password service account token is readable from the login
  keychain when `secrets_enabled` is on (personal by default). Only during
  bootstrap (`chezmoi init --apply`, which runs the hook with
  `CHEZMOI_COMMAND=init`) and only when a terminal can answer the unlock
  prompt, a missing token is read with the operator's own `op` session from
  the `secrets.bootstrap.op_service_account_token` ref (Private vault, which
  the service account itself cannot read) and stored through `security -i` so
  it never appears in argv. A plain apply only checks. A missing token outside
  bootstrap, or a locked keychain (e.g. over SSH), stops the apply with the
  fix.

## Touch ID for sudo

`run_before_01-touchid-sudo` manages `/etc/pam.d/sudo_local` on every apply,
after Homebrew bootstrap and before core tools. The `touchid_sudo` flag defaults
to false; personal and work profiles explicitly enable it. Homelab, CI, and new
roles stay off unless they opt in, and the hook skips non-macOS hosts. Override it in
`[data.machines_local]`; `run_install_scripts=false` leaves the existing PAM file
unchanged. [ADR 0038](../adr/0038-touchid-sudo-adopts-existing-file.md) records
the ownership policy.

Like `sudo-touchid`, the hook treats any existing `sudo_local` file or symlink as
installed and leaves it untouched, whatever it contains. When the path is absent,
it writes Apple's `auth sufficient pam_tid.so` rule as root:wheel, mode 0444, and
skips with a warning if the active `sudo_local` include or root-owned module is
missing. It checks the target again after authentication and staging and keeps
anything that appeared meanwhile. Each write uses its own temporary file.
Disabling the flag removes any `sudo_local` file or symlink; a directory is left
with a warning. An apply with `sudo_local` present requests no administrator
access for this hook.

The hook does not merge authentication rules or repair an existing file's
contents or permissions. To switch a hand-made file to the managed payload,
delete it and apply. Work Macs still need
[Jamf temporary admin](jamf-self-service-elevation.md). Touch ID does not change
sudoers authorization or credential caching, and this hook adds no tmux support.

To check authentication after applying from a GUI terminal, run `sudo -k` and
then `sudo -v`. Confirm Touch ID and password fallback. Fixture tests only verify
file management. If the managed file ever prevents sudo from working, remove
`/etc/pam.d/sudo_local` from an existing root shell or the mounted system volume
in macOS Recovery.

## App Config

Prefer readable native target paths under `home/`.

Simple file-backed app config should live at the path it renders to. Nested
preference plists use the shared plist merge pattern:

- desired plist fragment:
  `home/.chezmoitemplates/<bundle-id>.plist.tmpl`
- small bash modify stub:
  `home/Library/private_Preferences/modify_private_<bundle-id>.plist.tmpl`
- shared engine:
  [`scripts/macos/plist-merge`](../../scripts/macos/plist-merge)

The rendered stub passes a bundle ID and base64-encoded desired XML to the engine. Current plist bytes arrive on stdin and merged bytes leave on stdout. Each desired top-level value replaces the whole current value, including nested dictionaries; unrelated top-level keys survive. `<!-- chezmoi-delete: key1, obsolete-key -->` removes named top-level keys before applying desired values. Changed output is binary; unchanged input retains its original bytes, including XML formatting or binary key order. Empty input seeds desired values. Malformed input fails without replacement output; a non-dictionary desired root is rejected.

Equality preserves native types throughout nested values: integer `1`, boolean `true` and real `1.0` are distinct. Dictionaries and lists are compared by contents so binary container sharing does not cause a rewrite. Unchanged NaN values retain their original bytes.

Shared verification runs through these real stdin/stdout interfaces. [ADR 0021](../adr/0021-shared-plist-verification.md) records the design. Add app scenarios with independent known values and ownership rules as described in the [tests index](../../tests/README.md#plist-merge-verification). No live preferences are read or written by this suite.

Apply-time plist handling lives in `scripts/chezmoi-hooks/plist-hooks.sh`,
wired as `hooks.apply.pre` and `hooks.apply.post`; ordering and the Orca case
are in [Chezmoi hook lifecycle](chezmoi-hook-lifecycle.md).

- The pre mode reads `chezmoi status` for managed plists that would change,
  under `Library/Preferences/` or a sandboxed app's
  `Library/Containers/<bundle-id>/Data/Library/Preferences/`, and checks each
  matching app with `/usr/bin/lsappinfo` by absolute path so a hostile `PATH`
  cannot fake the answer. At a terminal it offers to quit those apps through
  an Apple Event and waits up to `DOTFILES_PLIST_QUIT_TIMEOUT_SECS` (default
  20) for them to exit; declining leaves them running. A non-interactive
  apply refuses, because a running app overwrites the write when it quits.
- The pre mode writes the pending bundle IDs to
  `${XDG_STATE_HOME:-~/.local/state}/dotfiles/plist-pending.txt` and the ones
  it quit to `plist-quit-by-guard.txt` beside it. That pair is the contract
  the post mode reads, and the post mode deletes both.
- The post mode exits when nothing was pending. Otherwise it kills the user's
  `cfprefsd` once so the next read sees the new files, relaunches what the
  pre mode quit, and relaunches the rest of the pending list only with
  `DOTFILES_RELAUNCH_AFTER_APPLY=1`.
- A sandboxed app's modify stub mirrors its container path under
  `home/Library/Containers/<bundle-id>/Data/Library/Preferences/`. The hooks
  recognize that path; no flag is needed.
- `[[textconv]]` in `home/.chezmoi.toml.tmpl` runs `plutil -convert xml1`
  over `**/Library/Preferences/*.plist`, so `chezmoi diff` shows binary
  plists as XML. Apply still writes binary.

Optional app config is gated in `home/.chezmoiignore`. Do not render empty
placeholder config for absent apps.

Raw app captures live under
`${XDG_STATE_HOME:-~/.local/state}/dotfiles/captures/`. A capture becomes
desired state only through an explicit adoption step.

- `scripts/macos/capture.sh` is discovery only. It runs `chezmoi mackup add
  --secrets ignore` into a throwaway source under the capture root and
  exports selected `defaults` domains with their volatile keys stripped.
  Mackup is a catalogue of candidate paths, never the policy engine.
- Never use Mackup link mode, whole-domain `defaults import`, wholesale
  folder adoption, writes to the TCC database, or a PPPC profile. Permission
  tooling opens TCC read-only; see
  [macOS permission onboarding](../runbooks/tcc-onboarding.md).

## Secrets And Licenses

Committed secret metadata may contain obfuscated `op://` references and target
paths. Actual machine-local secret values belong in local chezmoi config.

A secret-backed target is managed only when secret rendering is enabled and
its reference is set; `.chezmoiignore` skips it otherwise. Do the skip there,
not by rendering an empty template, because chezmoi deletes a target whose
template renders empty.

chezmoi reads refs as a 1Password service account. `[onepassword] command` in
`home/.chezmoi.toml.tmpl` points at `scripts/chezmoi-hooks/op-service-account`,
which takes the token from the login keychain item `op-devland-sa` and
gives it to that `op` process only.

macOS permissions are granted by hand in System Settings. The apply-time
audit reads the TCC database read-only and reports service, app ID, and a
status enum, never raw rows or code-requirement blobs. PPPC profiles are out
of scope. See [macOS permission onboarding](../runbooks/tcc-onboarding.md)
and [ADR 0046](../adr/0046-tcc-onboarding.md).

## Agent Surfaces

- Repo guidance for this checkout stays in root `AGENTS.md` and repo-local
  `.agents/`. Claude Code reads the root `AGENTS.md` directly.
- Machine-wide guidance and skills materialize from `home/dot_agents/`.
- `~/AGENTS.md` is a symlink to `.agents/AGENTS.md`, the machine-wide
  instructions. Claude Code's [AGENTS.md discovery](https://code.claude.com/docs/en/memory#when-claude-code-reads-agents-md)
  reads `AGENTS.md` in the working directory and every parent, and nothing in its
  config directory or under `.agents/`, so the link reaches every session started
  under `$HOME` and none started elsewhere. The managed Claude setting
  `pluginConfigs."agents-md@builtin".options.instructionFiles = "claude-md-and-agents-md"`
  keeps it loaded in repos that have their own `CLAUDE.md`, which would otherwise
  suppress it; in that mode a repo's `CLAUDE.md` and `AGENTS.md` both load unless
  one links to the other. Other agents that walk parent directories read the same
  file. These loading rules were probed on Claude Code 2.1.305.
- Codex machine config materializes from `home/dot_codex/` on machines whose
  groups include the `codex` package group (personal/homelab); elsewhere
  `~/.codex` is ignored. Only `config.toml` (deep-merged, so local keys
  survive) and the skills link are managed. Codex's own trust, auth, and
  session state under `~/.codex` stays machine-local.

Live links are reserved for repo-local executable wrappers and tool-adapter
pointers that prevent duplicated instruction files. Everything else should be
rendered source state unless a focused app plan says otherwise.

## Validation

Use the smallest check that proves the changed surface:

- Docs lifecycle: `just test-docs-lifecycle`
- Package rendering: `scripts/packages/render-brewfile --machine-type <type>`
- File-only apply preview:
  `chezmoi apply --dry-run --verbose --exclude=scripts`
- Full managed-state preview: `chezmoi diff` and `chezmoi status`
- App configuration: use [the app-config checks](../../tests/README.md#app-config-checks) for the changed format. Shared plist modifier verification and apply-time hook PTYs protect different contracts; ordinary preference edits can use focused render/parse checks.
- Shell startup: `scripts/audit/zsh-fresh-shells.zsh verify`

Tart lanes are local end-to-end install validation. CI does not boot a full
macOS VM.
