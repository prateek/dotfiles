---
status: proposed
doc_type: adr
summary: "A plugin lists the harnesses that cannot load it in unsupported_harnesses; only Pi honors it, by leaving the plugin out of its rendered claude-plugins.json. crit's plan hook moved to its own plugin, and Pi gets i-have-adhd as the upstream's Pi package."
owner: Prateek
created: 2026-12-11
updated: 2026-12-11
related:
  - 0059-one-plugin-set-for-every-harness.md
  - 0065-a-machine-can-keep-a-plugin-off.md
  - ../references/agent-marketplace.md
status_detail: "Prateek chose a per-plugin harness field, splitting crit's hook into its own plugin, and the native Pi package for i-have-adhd. The field name, the pi-only validation, and the loader changes are the implementing session's design and await his review."
---

# ADR 0067 — A harness skips a plugin it cannot load

## Decision

A plugin entry in `home/.chezmoidata/agent_plugins.toml` or
`agent_upstream_plugins.toml` can carry `unsupported_harnesses`, a non-empty
list of harnesses that cannot load it. The only accepted value is `"pi"`: Pi's
`claude-plugins.json` is the one config rendered per plugin from this field, so
another name would be silently ignored. Both policy loaders
(`agent_skill_lib.load_policy` and `reconcile-upstream-agent-plugins`) reject
anything else.

`home/dot_pi/agent/claude-plugins.json.tmpl` leaves such a plugin out, together
with an upstream plugin's marketplace. The file is rendered whole, and Pi
uninstalls a plugin its config no longer declares. Every other harness installs
the plugin as before.

Two plugins use it:

- **`crit-plan-hook`** is a new local plugin. It carries crit's
  `PermissionRequest` hook on `ExitPlanMode`, moved out of `crit`, so Pi still
  gets the crit, crit-cli, and crit-story skills. On Codex it installs as an
  empty plugin, because Codex takes skills only.
- **`i-have-adhd@i-have-adhd`** stays out of Pi's plugin file. Pi installs
  `git:github.com/ayghri/i-have-adhd` from `[agents.pi].packages` in
  `agents.toml` instead: the upstream's own Pi package, with a `/i-have-adhd`
  toggle and `pi --adhd`.

This narrows [ADR 0059](0059-one-plugin-set-for-every-harness.md): every plugin
goes to every harness that can load it. It is separate from
[ADR 0065](0065-a-machine-can-keep-a-plugin-off.md), which is a per-machine
choice, not a client limit.

## Rationale

pi-claude-marketplace 0.20.1 refuses a hook it cannot map to a Pi event. Its
admitted events (`domain/components/hook-events.ts`) exclude
`PermissionRequest`. For `SessionStart` it admits only the `startup` and
`resume` matcher values, and it does not split `a|b` alternatives for non-tool
events. i-have-adhd's matcher, `startup|resume|clear|compact`, fails that check.
Pi then reports the plugin as `{unsupported hooks}` on every launch.

- **Not `--partial`.** These plugins resolve `partially-available`
  (`domain/hooks-resolution.ts`), so a hand-run `/claude:plugin install
  --partial` would install their skills. But the config file holds only
  `enabled` for each plugin, and the reconcile Pi runs from it on load never
  passes `--partial`. A partial install would not survive a fresh machine.
- **Not `enabled: false`.** Pi skips installing a plugin that is declared
  disabled and not installed, so this would be quiet. But the entry would look
  like a toggle, and enabling it brings the failure back.
- **A policy field, not a machine feature.** The limit belongs to the client.
  A `machines.toml` feature would repeat it on every machine type that selects
  Pi.
- **Split the hook, not the whole of crit.** The plugin is the unit a harness
  installs ([ADR 0065](0065-a-machine-can-keep-a-plugin-off.md) split `slack`
  out of `utils-agent` for the same reason). The plan hook has no Pi
  counterpart, and the skills work in Pi unchanged.
- **The upstream Pi package for i-have-adhd.** The repo prefers the upstream's
  native install for each client. Its Pi extension re-adds the ruleset after
  compaction, which the Claude hook's `clear|compact` values exist to do.

## Consequences

- Claude, Codex, and OMP gain an install of `crit-plan-hook`, and the hook
  leaves their `crit` install on its next update (crit 1.1.0). Cursor gets
  nothing from it, because Cursor receives only skill links. OMP installs it
  without running the hook: its Claude-plugin loader reads `hooks/pre/` and
  `hooks/post/` scripts and never parses `hooks/hooks.json`.
- A machine that lists `crit` in `agent_plugins_off` also loses
  `crit-plan-hook`: `features.tmpl` adds it, so turning crit off still removes
  the plan hook.
- Pi's i-have-adhd is a package in `agents.toml`, which has no disabled state.
  The plugin entry's `default_loaded` does not reach it; removing it from Pi
  means removing that package line.
- A plugin that is Pi-incompatible for another reason needs its own entry, and
  someone has to notice the Pi launch failure first. Nothing checks hook
  compatibility at build time.
- If pi-claude-marketplace later admits these hooks, or adds a declarative
  partial install, drop the field from the entry and the Pi package from
  `agents.toml`.
- The skill console compares live state with `default_loaded` alone and does
  not read this field.
