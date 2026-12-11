# Ghost of Commits Past

Things a past agent landed or assumed that someone still has to verify. Check
one off by deleting it, and say what you saw in the commit that deletes it.

## 2026-10-20: Thaw layout, groups, triggers and grid (home/.chezmoitemplates/com.stonerl.Thaw.plist.tmpl)

- On a personal Mac on macOS 27 with Thaw 3.0 beta: the seeded `MenuBarItemGroups` (version 1) still loads and "Show as a Folder" works.
- On a fresh Mac after `chezmoi apply` and Thaw's first launch: both spacers land in hidden, and with all its apps running the Thaw Bar grid shows Often as row one.

Skills: `chezmoi-management`, `peekaboo-vm-app-audit`.

## 2026-10-22: perf-views skill (agent-marketplace/src/utils-agent/skills/perf-views/)

- After apply, in Claude and Codex, `/perf-views` runs, and the skill is absent from the model's skill listing.
- From a sample span file, write all three exports; the trace opens in ui.perfetto.dev, the speedscope file in speedscope.app, and `inferno-flamegraph --countname ns` draws the folded file.
- Run the benchmark-zsh-startup Perfetto recipe through `open-perfetto`; the timeline shows `.zshrc` spans.

Skills: `utils-agent:perf-views`, `agent-skill-management`, `benchmark-zsh-startup`.

## 2026-10-22: pi viewers on one kit (docs/adr/0064-pi-viewers-share-one-kit.md)

- Open this landing's CI run; `pi-viewers-test` passes in every job that runs `test-ci`.
- After `chezmoi apply`, in an Orca worktree: a delegation through `acpx-pane` opens a `pi-viewer acpx` split attached to the run, and a second delegation reuses it.
- From a phone over Orca remote (under 100 columns): the acpx viewer shows run cards, a tap opens the transcript, the bottom chips work, and the saved placement survives a relaunch.

Skills: `utils-agent:acpx`, `utils-agent:workflow-viewer`, `chezmoi-management`.

## 2026-10-22: orcactl engine and src/ layout (docs/plans/orcactl-plan.md)

- Open the `install-smoke` macOS run for this commit; `orcactl-test` passes inside `just test-ci` (Go from mise.toml).
- `just test-orca-shortcuts-docker --entrypoint orcactl --orca-version 1.4.224 --scenario paired`; all checks pass.

Skills: `utils-agent:orca-cli`.

## 2026-12-08: Slack playbook per machine and the slack plugin split (docs/adr/0066-slack-playbook-per-machine.md)

- On a Mac after `chezmoi apply`: `claude plugin list` shows `slack@prateek-local` enabled, and a new session lists `slack:agent-slack`.
- On the work Mac: `~/.agents/docs/slack.md` opens with the agent-slack playbook and ends with the Chronosphere map.

Skills: `agent-skill-management`, `chezmoi-management`.

## 2026-12-11: devbox daily dotfiles update (c3f5084a, docs/plans/linux-devbox-plan.md)

- On `prateek-devbox-orca-1` after any 08:30 UTC: `~/.local/state/dotfiles/devbox-update.log` has an "update finished" line from that day, and `git -C ~/dotfiles rev-parse HEAD` matches origin/master as of then.
- After the box's next stop/start: `crontab -l` lists the `devbox dotfiles daily update` and `orca-devpod-reconcile daily update` entries, and `~/.local/state/dotfiles/devbox-orca.log` ends in `ready on remote port 6768`.

Skills: `chezmoi-management`.

## 2026-12-11: crit plan hook split into crit-plan-hook (7737234f, docs/adr/0067-a-harness-skips-a-plugin-it-cannot-load.md)

- On the personal Mac after `chezmoi apply` (the work Mac's managed policy blocks plugin hooks): `claude plugin list` shows `crit-plan-hook@prateek-local` 1.0.0 enabled, and exiting plan mode in a new Claude session opens a crit review of the plan.

Skills: `agent-skill-management`, `crit:crit`.
