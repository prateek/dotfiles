---
status: current
doc_type: reference
summary: "Ordering and design rules for config hooks, apply scripts, init, and modify targets."
owner: Prateek
created: 2026-09-02
updated: 2026-10-06
related:
  - chezmoi-architecture.md
status_detail: "Execution order and design rules for chezmoi config hooks, source scripts, init, apply, and modify targets."
---

# Chezmoi hook lifecycle

Chezmoi has two automation mechanisms with different lifecycles:

- **Config hooks** are `[hooks.<event>.pre]` and
  `[hooks.<event>.post]` entries in `chezmoi.toml`. An event can be a command
  such as `init` or `apply`, or the special `read-source-state`,
  `git-auto-commit`, or `git-auto-push` event. Hooks run even under
  `--dry-run`.
- **Source scripts** are files with a `run_` source-state attribute, normally
  under `home/.chezmoiscripts/`. They are target-state entries evaluated and
  run as part of `apply`; dry runs do not execute them.

`modify_` files are not hooks. Chezmoi executes a modifier while computing
target state, before any `run_before_` source script runs.

Primary upstream references:

- [Hooks](https://www.chezmoi.io/reference/configuration-file/hooks/)
- [Application order](https://www.chezmoi.io/reference/application-order/)
- [Source-state attributes](https://www.chezmoi.io/reference/source-state-attributes/)
- [Init](https://www.chezmoi.io/reference/commands/init/)

## Init

`chezmoi init` proceeds in this order:

1. Initialize or clone the source directory.
2. Render `.chezmoi.<format>.tmpl` and reload the resulting config.
3. Run the apply lifecycle only when `--apply` was passed.
4. Perform requested purge operations.

Plain `init` does not execute source scripts. This repo's config template uses
the init phase only to persist first-machine identity and config hooks; it
cannot use `.chezmoidata`, because source state has not been read yet.

Like every command, `init` is eligible for `hooks.init.pre` and
`hooks.init.post`. Do not use them as a first-install prerequisite: a
first-ever init begins before the generated config exists. Put prerequisites
for reading source state in the generated `read-source-state.pre` hook instead.

For `init --apply`, chezmoi reloads the generated config before entering apply,
so a newly configured `read-source-state.pre` hook is available to that apply.
In a workflow that invokes plain `init` before `data` or `apply`, the later
command is the first source-state reader.

## Apply

The relevant apply order is:

1. Run the `apply.pre` config hook.
2. Run `read-source-state.pre`, then read source state and run
   `read-source-state.post`.
3. Read destination state.
4. Compute target state. This renders templates and executes `modify_`
   programs.
5. Execute `run_before_` source scripts alphabetically.
6. Update target entries alphabetically. Unqualified `run_` scripts are
   interleaved here by target name.
7. Execute `run_after_` source scripts alphabetically.
8. Run the `apply.post` config hook.

`run_before_` means before destination updates, not before target-state
computation. A program needed by a modifier must already exist or be installed
by `read-source-state.pre`.

Source scripts can combine one frequency attribute with one timing attribute:

- No frequency attribute: run on every apply.
- `once_`: run once per successfully executed rendered-content hash.
- `onchange_`: rerun when that script filename's rendered content changes.
- `before_`: run after target computation but before destination updates.
- No timing attribute: run in target-name order among normal updates.
- `after_`: run after all destination updates.

Template rendering occurs before the `once_` or `onchange_` hash is compared,
so embedding another file's checksum makes its changes retrigger a script.

## Repository wiring

The generated config declares `hooks.apply.pre` and `hooks.apply.post` through
`scripts/chezmoi-hooks/plist-hooks.sh`. Before plist handling, the pre hook
renders and runs the apply preflight (see
[Host identity and apply preflight](chezmoi-architecture.md#host-identity-and-apply-preflight)),
then the host-mount script, which reconciles any required code volume.
These templates read the layered machine facts without computing file targets
or running modifiers. The mount is ready before the plist guard's recursive
`chezmoi status` and the parent apply's target computation.

The guard never quits Orca when the apply itself runs inside an Orca pane,
since that would end the shell running the apply. It decides from process
ancestry: the apply is inside Orca when a parent process runs from
`Orca.app` or from Orca's terminal host (`Orca Agents.app` under
`~/Library/Application Support/orca/daemon-host/`). Environment variables
don't decide it, because an app that `open` launches from an Orca pane, such
as Terminal.app, inherits the pane's `ORCA_*` and `TERM_PROGRAM` while
descending from launchd. When `ps` can't read the chain, the guard treats the
apply as inside Orca and names the reason. Orca stays open,
`run_after_47-orca-settings` skips with a warning, and the guard prints
`open ~/.local/bin/chezmoi-apply.command`: a managed helper that macOS opens in
Terminal.app, so the apply runs outside Orca with a real TTY for prompts and
sudo. The same hint appears when the guard refuses a non-interactive apply.

The mount template lives in `.chezmoitemplates/host-mounts.sh.tmpl`; it is
not a source script. The pre-hook runs on every apply without leaving a
pending script in `chezmoi status`. Dry runs skip mount reconciliation, and
`DOTFILES_SKIP_PLIST_HOOKS=1` only skips plist handling. See
[Host storage](../runbooks/host-storage.md) for host selection and recovery.

The repository does not configure a `read-source-state` hook. Read-only
commands such as `status` and `diff` do not mount drives.

## Inspection

Use these commands to see the active config and source scripts:

```sh
chezmoi dump-config
chezmoi managed --include=scripts
chezmoi apply --dry-run --verbose
```

Remember that the final command still executes config hooks, although it does
not execute source scripts.
