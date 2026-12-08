---
status: proposed
doc_type: adr
summary: "Each machine renders one Slack playbook, chosen at apply by the slack_playbook feature; the devbox takes its playbook and the internal map from the work overlay, which it now clones like a work Mac."
owner: Prateek
created: 2026-12-08
related:
  - 0012-config-gating-convention.md
  - 0039-work-overlay-in-work-repo.md
  - 0043-devbox-os-gating.md
  - 0065-a-machine-can-keep-a-plugin-off.md
---

# ADR 0066: One Slack playbook per machine, chosen at apply

## Context

`~/.agents/docs/slack.md` told every machine to use the `agent-slack` CLI. That
CLI imports its credentials from a Slack desktop app or a browser profile, and
the Linux devbox has neither. An audit of the devbox's agent sessions on
2026-12-08 found 22 sessions that ran `agent-slack`; none read Slack with it.
The devbox reaches Slack through DAYJOB's host daemon instead, and Prateek
redirected agents to it by hand in at least four sessions.

[ADR 0039](0039-work-overlay-in-work-repo.md) says the devbox reaches the work
overlay "through the work repo's own sync". No consumer read that sync: the
`private_overlay` feature was off for the devbox type, so the Slack doc there
ended with "Not rendered on this machine", and the synced checkout on the box
did not hold the overlay directory.

## Decision

1. **One playbook per machine.** A flat feature, `slack_playbook`, picks the
   playbook when `run_onchange_after_37-agent-slack-doc` renders. The agent
   reads a doc that covers only its machine and makes no runtime check.
2. **Two values.** `agent-slack`, the default, embeds the public playbook from
   `home/.chezmoiassets/agent-slack-base.md`. `overlay` reads
   `agents/docs/playbooks/slack.md` from the work overlay. Any other value
   fails the render.
3. **DAYJOB's playbook lives in the overlay.** How a DAYJOB host reaches Slack
   is employer content, so it is written and reviewed in the work repo. This
   repo holds the selection and a placeholder for a machine whose overlay is
   not there yet.
4. **The devbox takes the overlay.** `[machines.type.devbox]` turns
   `private_overlay` on and sets `slack_playbook = "overlay"`. The init prompt
   for `[data.work_overlay]` runs on `work` and `devbox`. The devbox clones the
   overlay through the same external, sparse checkout, and plugin reconcile as
   a work Mac. This replaces item 5 of ADR 0039.

## Consequences

- A devbox agent gets the host-daemon playbook and the internal map, and never
  sees `agent-slack` commands. A laptop's doc changes by one source path in its
  header comment.
- A devbox with no `[data.work_overlay]`, or one that has not finished its
  first two applies, gets a placeholder that says Slack guidance is missing and
  names the fix. The compose script also warns on stderr.
- An existing devbox needs `[data.work_overlay]` added to
  `~/.config/chezmoi/chezmoi.toml` (or a `chezmoi init`), then two applies, as
  ADR 0039 describes for a work Mac.
- The overlay's `work` plugin now installs on the devbox too.
- The devbox also keeps the `slack` plugin and the `agent-slack` CLI off
  ([ADR 0065](0065-a-machine-can-keep-a-plugin-off.md)), so neither the doc nor
  a skill points an agent there at a CLI that cannot work.
- The overlay playbook reaches a machine at the external's weekly refresh, or
  on `chezmoi apply --refresh-externals`.
- The public playbook is not templated, so it moved from
  `home/.chezmoitemplates/` to `home/.chezmoiassets/` and loads with `include`.

## Alternatives considered

- **One doc with both paths and a runtime probe.** Rejected: apply already
  knows the machine, and a probe is a step agents skip or get wrong.
- **Keep the host-daemon playbook in this repo.** Rejected: it documents a
  DAYJOB tool's interface in a public repo, away from the code it would drift
  from.
- **Read the overlay from the work repo checkout already on the devbox.**
  Rejected: other tooling owns that checkout and moves its branch.
