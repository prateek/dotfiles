---
status: proposed
doc_type: adr
summary: "A machine names local plugins it does not get in the agent_plugins_off feature; every harness on it uninstalls them, and a CLI that serves only such a plugin is not installed."
owner: Prateek
created: 2026-12-08
updated: 2026-12-11
related:
  - 0059-one-plugin-set-for-every-harness.md
  - 0012-config-gating-convention.md
  - 0041-agent-clis-single-declaration.md
  - ../references/agent-marketplace.md
  - 0067-a-harness-skips-a-plugin-it-cannot-load.md
status_detail: "Prateek decided the agent-slack skill stays off the devbox and asked for this to land. The mechanism here is the implementing session's design and awaits his review."
---

# ADR 0065 — A machine can keep a plugin off

## Decision

`agent_plugins_off` in `home/.chezmoidata/machines.toml` lists the local
plugins a machine does not get. It is a flat list feature, empty in
`[machines.defaults]`, and consumers read it through `features.tmpl` like any
other machine behavior ([ADR 0012](0012-config-gating-convention.md)).
`features.tmpl` fails the render for a name `agent_plugins.toml` does not
declare. The list covers the `prateek-local` marketplace only; official plugins
and the work overlay are outside it.

A plugin in the list is uninstalled from every harness the machine selects:

- **Claude, Codex, and OMP.** Script 36 passes each name to
  `reconcile-agent-plugins --off`. The reconciler leaves the plugin out of the
  set it wants, so its owned-orphan pass uninstalls a copy and nothing
  installs one.
- **Cursor.** The same run removes the plugin's skill links from
  `~/.cursor/skills`.
- **Claude and Codex configs.** The templates pin the plugin disabled instead
  of omitting it. Both files are merged into live settings, and a merge keeps a
  stale `true`.
- **Pi.** `claude-plugins.json` omits the plugin. The file is rendered whole,
  and Pi uninstalls a plugin its config no longer declares the next time it
  applies that config.
- **Skill library.** `generate-skill-library --off` leaves the plugin out of
  the index.

The materialized artifact at `~/.agents/plugins` still contains the plugin. Its
release receipt covers the whole catalog, and no harness reads a plugin there
until it is installed or linked.

A CLI that serves only an off plugin follows the same list. `npm:agent-slack`
renders into the mise config only where `slack` is on, and
`run_onchange_after_20-mise-install` uninstalls a copy where it is off.

The unit is the plugin. `agent-slack` is its own `slack` plugin, with its
patch, instead of a skill in `utils-agent`, so a machine can drop it and keep
the rest of `utils-agent`. `[machines.type.devbox]` sets
`agent_plugins_off = ["slack"]`.

This refines [ADR 0059](0059-one-plugin-set-for-every-harness.md). The plugins
a machine installs are the same on every harness it selects; a machine can
install fewer of them.

## Rationale

The devbox has no Slack desktop app or browser, so the `agent-slack` CLI has no
credentials there and cannot get any. Slack on the devbox goes through a host
daemon. A review of devbox session transcripts, reported with this proposal and
not rerun for it, found that all 10 launches of the skill dead-ended and that
half of those sessions never read the Slack convention doc. A warning in the
doc would not have reached them.

- **Plugin, not skill.** Claude's `skillOverrides` setting does not reach
  plugin skills (`skill_console/inventory.py`, `entries_for`), and no harness
  has a per-skill switch in the configs we manage. Install and enablement are
  per plugin everywhere.
- **Uninstalled, not disabled.** A disabled plugin stays installed. A project
  can enable it again, and default-disabled plugins are exactly what the skill
  library indexes. `default_loaded = false` means "available on request"; off
  means "not on this machine".
- **A machine feature, not a policy field.** `agent_plugins.toml` describes
  every machine and holds only `default_loaded`. Per-machine behavior belongs
  in a `machines.toml` layer, where a host can also override it locally.
- **Exclusions, not a per-machine plugin list.** A new plugin still reaches
  every machine without an edit to each type.

## Consequences

- The skill's qualified name is `slack:agent-slack`. A reference to
  `utils-agent:agent-slack` no longer resolves.
- A hand-run `reconcile-agent-plugins --apply` needs the machine's `--off`
  names, as it already needs its `--agent` names. Without them it reinstalls
  the plugin, and nothing removes it until script 36 next runs.
- The skill console compares live state with `agent_plugins.toml` alone, so on
  a machine with an off plugin it reports that plugin as enable-state drift.
- An off plugin's files stay on disk in the artifact.
