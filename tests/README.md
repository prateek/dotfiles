# Tests

Shell commands and hooks use Bats; structured checks use native Python
discovery. Raycast and browser-runner checks use Node's native runner. `just` and
`just test-ci` compose the same local macOS lane; `just --list` is the recipe
index.

The test refactoring plan and the shell framework comparison that drove this
layout are retired; the [retirement ledger](../docs/retired.md) names them and
`git log --diff-filter=D` recovers them. [ADR 0022](../docs/adr/0022-bats-and-zsh-test-support.md)
holds the decision.

## Choosing useful checks

Use independently worked examples or documented literals for expected behavior.
Desired configuration can prove that a merge applies its input; it cannot decide
which keys the repo should own. Pair idempotence with a concrete transformation,
and retain independent ownership, preservation, native-type, and security checks.

External call counts and ordering belong in tests when they express a contract,
such as avoiding an unnecessary rebuild or installing a dependency before its
consumer. Preference rosters, arbitrary counts, private helpers, and repeated
snapshots should use a cheaper render/parse check when they protect no distinct
behavior. Explain that tradeoff when removing an existing assertion.

For each migration, inventory the old assertions and map retained guarantees to
observable seams and independent expectations before replacing their entrypoint.
Record baseline failures separately. For a regression fix, take one intended
failing behavior to green at a time. Match `.github/workflows` locally where
practical and report host, CI, Linux, and VM evidence separately.

## Camofox adoption checks

`just test-python -p test_camofox_runtime.py` checks the real runtime helper's
child-environment isolation, dependency/browser/privacy preflight and process
identity handling without a browser download in CI. On macOS it also drives the
real CLI with an external fixture server: TERM/HUP, launching-parent loss, inherited
settings, bounded private diagnostics, installation-free check/run, and cache
repair/exclusion while running or while recovery state remains. It also covers
parent loss during preflight, children created during shutdown, and a real Node
detached-browser spawn through the ownership preload. Journal corruption and
process-group generation reuse have explicit failure assertions. The mise setup task is exercised through that
repair boundary. Actual browser and pinned telemetry-module probes are local
qualification, recorded in
[Browser Controller Qualification](../docs/research/browser-controller-qualification.md).
Use the browser recipe for live tests; a green unit suite alone does not prove
browser interoperability or native agent activation.

## Shell test authoring

Trust the checkout with `mise trust`, then run `just test-tools` once to install Bats 1.14.0 through mise and checksum-verified
bats-support 0.3.0 / bats-assert 2.1.0 under ignored `build/test-libraries/`.
Mise also selects Node 24.12.0, Python 3.14.6, and uv 0.11.26, so temporary homes do not depend
on a caller's runtime shims. Shellcheck 0.11.0 is shared with the Linux CI job.
The macOS lane requires chezmoi, ripgrep, and jq alongside its system tools.
Bats requires Bash 5 or newer and zsh. Select Bash explicitly with
`TEST_BASH=/path/to/bash` or an ignored `mise.local.toml` path override. The
compatibility gate used Bash 5.3.15 and macOS `/bin/zsh` 5.9.

`just test-shell` selects the pinned tools and discovers
`tests/bats/**/*.bats`. `just test-ci` selects that environment once for all
suites; focused recipes reuse it, including validation inside temporary copies. Use `just test-shell tests/bats/programs/github-checkout.bats` for the
checkout commands, a directory for a group, or
`--filter <pattern>` to select cases. No selection, missing tools,
an entirely skipped suite, and any failing case return a failure status.
Use scenario-owned deadlines for process and PTY waits. The tested Bats/Bash
combination leaves its optional global timeout watchdog alive after an assertion
failure, so the suite does not enable `BATS_TEST_TIMEOUT` by default.
Tags `host`, `network`, and `vm` are excluded by default. A manual lane requires
an explicit selection such as `BATS_TAGS=host just test-shell` and documented
prerequisites beside its cases.

Load [support/common.bash](support/common.bash), call `setup_fixture`, and execute
real repo entrypoints. The fixture supplies temporary home/XDG directories and
isolates Git configuration and routing variables. Substitute external commands
in its `bin/` directory. Tool interpreters are resolved before changing home so
mise shims do not consult an empty fixture's configuration.

For example, the [checkout suite](bats/programs/github-checkout.bats) asserts the
SSH URL independently and observes the resulting directory in the same zsh
process through [its scenario](scenarios/programs/github-checkout.zsh):

```bash
load '../../support/common'

setup() { setup_fixture; }

@test "ohc explains a missing repository" {
  run_zsh 2 "$DOTFILES_ROOT/tests/scenarios/programs/github-checkout.zsh" ohc
  assert_failure 2
  assert_output ''
  assert_regex "$stderr" 'usage: ohc'
}
```

`run_zsh <expected-status> <scenario> [args...]` uses an explicit noninteractive
zsh, forwards arguments literally, separates stdout/stderr, and closes inherited
reporting descriptors before exec. Assert status and the behavior that matters.
`run_bash <expected-status> <scenario> [args...]` uses the selected Bash with
the same process and capture boundary.
Use files plus `cmp` when trailing newlines or binary bytes are part of the
contract. Startup tests must explicitly choose their startup mode and exercise
both inherited and unset `ZDOTDIR` with the target variable cleared.

[pty-dialogue.zsh](support/pty-dialogue.zsh) owns one terminal for a one-prompt
interaction: `<transcript> <prompt> <response> <command> [args...]`. It waits for
the prompt before sending a response, records command status separately, applies
bounded waits, and retains the transcript on failure. The owning process closes
the PTY on exit, interruption, or termination. It leaves the authoritative
fresh-shell validator and its host/benchmark lanes in place.

Load [support/chezmoi.bash](support/chezmoi.bash) for
`render_template <repo-relative-path> <machine-type> [override-json]`. It renders
to stdout using the temporary fixture's empty config, destination, cache, state,
and neutral hostname. State host facts explicitly when a case needs them.

## Current subsystem commands

`just test` delegates to `just test-ci`, the macOS CI entrypoint. It composes
static/docs checks, Bats discovery, native Python and Node discovery, and chezmoi
dry-runs for `ci`, `personal`, and `work`.
`just test-python` discovers the shared plist suite under `tests/config_merge/`,
migrated config, package, docs, storage, trace, and agent checks under `tests/python/`,
and the iOS audit's source-owned test root. Empty or entirely skipped Python
selections fail.
Every migrated shell harness has been retired. Raycast build hooks, macOS
defaults, secret-backed files, and retired-package cleanup participate in
ordinary Bats discovery. `just test-node` discovers the Raycast extension's
source-owned `tests/*.test.mjs` with Node 24.12.0. Its TAP reporter requires a
passing registered test: Node's automatic success for an empty file does not
count. Empty, skipped-only, missing-file, and failing selections are checked
through Bats.
Existing host, benchmark, installation, and Tart commands remain explicit lanes.
The Linux shellcheck job and macOS package-install checks remain separate.

## Checks by changed area

Recipes select the pinned runtime themselves. `just --list` is the recipe index;
this section maps a change to the distinct guarantees it can affect.

### App-config checks

| Changed surface | Check |
| --- | --- |
| G95NC display command | `just test-python -p test_g95nc.py`; structured display-state fixtures exercise the real shell command with external app processes substituted. Covers native-output preflight, fractional refresh, Sharp/Butter transitions and idempotence, app-wide reset with the Odyssey HiDPI baseline, factory EDID restoration and the skip when either EDID is unreadable, BetterDisplay 5.1 `true`/`false` and 5.3 `on`/`off` main state, private preference backups, macOS verification, failure recovery, deadlines, and logs. Actual display validation follows the [runbook](../docs/runbooks/g95nc-display.md). |
| Plist merge engine or ownership | `just test-python -k Plist`; [plist guidance](#plist-merge-verification) describes app selection, ownership, native types, preservation, and unchanged bytes. |
| Apply-time plist guard and relaunch | `just test-shell tests/bats/hooks/plist-hooks.bats`; Bats drives actual hook code and terminal prompts with external app commands substituted. |
| Codex TOML / Claude JSON / Cursor JSON | `just test-python -p test_codex.py`, `just test-python -p test_claude.py`, or `just test-python -p test_cursor.py`; preserve credentials, approvals, and unrelated application state. |
| Agentsview TOML / Pi JSON / Orca JSON / crit JSON | `just test-python -p test_agentsview.py`, `just test-python -p test_pi.py`, `just test-python -p test_orca.py`, or `just test-python -p test_crit.py`; format-specific merging and launch contracts. |
| acpx model/harness routing | `just test-python -p test_acpx.py -p test_machines.py`; `agent_clis` eligibility, catalog/ACP boundaries, evidence-backed selections, default/relative thinking, paid-access gating, cache expiry/stale recovery, guarded execution, and generated-config ownership. |
| Authored-skill rewrite flows | `just test-python -p test_skill_rewrite.py` runs the Node contracts: native ACP node placement, bounded child flows, model pins, phase order, patch replay, source preservation, scope checks, and failure gates using temporary repos and fake model calls. |
| acpx Orca pane launcher | `just test-shell tests/bats/agents/acpx-pane.bats`; same-worktree parent selection, inline fallback, one `pi-viewer acpx` split per worktree (reused, reopened, and locked against concurrent launches), and argument and status passthrough. |
| pi viewers (`src/pi-viewers/`) | `just pi-viewers-test`; `tests/core.test.mjs` for the shared kit's pure part (pane layout by placement, zoom, phone screens and tail; fold-row follow, cursor and problem stepping; mouse hit dispatch with capture and drag; filter entry; jump letters; auto-follow; preferences), `tests/acpx-feed.test.mjs` for the acpx viewer's ACP event folding (per-direction JSON-RPC ids, replay skipping, unfinished tool calls, malformed events, tool-title merging, hidden protocol noise), `tests/workflow-model.test.mjs` for the workflow data model (partial journal lines, long tool calls versus stalls, abandoned agents in resumed runs, synthetic API-error usage, labels from meta.json or the prompt, script meta parsing, result lines, the `--once` snapshot), and `tests/pi-viewer.bats` for the launcher (extension and env per viewer, the private agent directory with telemetry off, usage errors, `--once` without pi). `just pi-viewers-typecheck` runs `tsc` against the installed pi's packages; local only. The rendering itself is checked by hand in a private tmux (`tmux -L x new -d -x 170 -y 48 'pi-viewer workflow'`, then `capture-pane -p -N`). |
| Orca session shortcuts | `just test-python -p test_orca_shortcuts.py`; focused session identity, agent detection, complete vault lookup, and native fork commands. `just test-shell tests/bats/agents/claude-queue-draft.bats` verifies the Claude queue guard without sending keystrokes. `just test-node` covers the worktree form's installed-agent picker. |
| orcactl | `just orcactl-test`; gofmt, vet, and Go tests at Orca's runtime-socket boundary for `src/orcactl/` (focus capture, agent identity, session lookup, fork commands, Zen). Part of `just test-ci`. |
| Orca remote shortcut integration | `just test-orca-shortcuts-docker`; explicit ARM64 Docker lane with packaged Orca desktop/SSH relay, generated agent forks, and native Claude using a fake API. `--scenario layouts` checks mixed-agent splits, tabs, and workspaces keep acting on the pane focused at trigger time. `--entrypoint orcactl` runs the lanes against a Linux orcactl build. See [setup and coverage limits](../docs/runbooks/orca-shortcut-validation.md). |
| Orca browser login import | `just test-shell tests/bats/agents/orca-import-login.bats`; the import request sent to Orca's runtime, the printed page and profile IDs, and fail-closed cleanup when the import copies no cookies, the tab lands on Okta, the browser family is undetected, or the Orca version is untested. |
| Orca input and private-service recovery | `python3 -m unittest discover -s agent-marketplace/src/utils-agent/skills/browser/tests` checks the local RPC and secret boundary; `node --test tests/node/browser-fill.test.mjs tests/node/pinned-loopback-proxy.test.mjs` checks nested shadow inputs, application events, certificate pinning, console WebSockets, and proxy lifecycle. The proxy test needs local listener permission. |
| 1Password item lookup | `python3 -m unittest tests/python/agents/test_1password_find_item.py` checks vault scoping, exact titles, and field redaction. |
| Devland SSH key export | `python3 -m unittest tests/python/agents/test_ssh_key_export.py` uses a dummy generated key to check OpenSSH extraction, file mode, validation, and refusal to overwrite. |
| Doc-coauthoring accretion grader | `just test-python -p test_doc_coauthoring_evals.py` checks the deterministic `grade` seam of `scripts/doc-coauthoring-evals`: stale TSV/array terms and history phrases are flagged per body line, the Progress section is exempt, and the shipped fixture plan fails on the decision it predates. |
| `~/code/scratch` workbench | `just test-shell tests/bats/hooks/scratch-dir.bats`; git init before Orca registration, commits limited to the managed `AGENTS.md` and `.gitignore`, idempotent reruns, and warn-only Orca failures. |
| WinMux quarantine clearing | `just test-shell tests/bats/hooks/winmux-quarantine.bats`; the app and the CLI's resolved Caskroom path are cleared only when quarantined, silently otherwise, and a failed removal warns with the manual command. |
| Pending dotfiles handoffs (`handoffs.toml`) | `just test-shell tests/bats/hooks/pending-handoffs.bats`; only bullets under the exact `## Pending` heading are listed, with the `/utils-agent:ho` line; an empty section prints nothing, an unreachable repo warns with gh's error without failing the apply, and a host without gh auth skips the request. |
| macOS defaults and app/package gates | `just test-shell tests/bats/hooks/macos-defaults.bats` and `just test-python -p test_config_gates.py` for the affected behavior. |
| Firefox Sage portability | `just test-python -p test_firefox.py`; empty-profile install, browsing-data preservation, native-profile locks, interrupted-install recovery, loader upgrades/adoption, file-level previews, checksums/security guards, local-edit protection and personal-Mac gates. `just test-shell tests/bats/hooks/firefox-settings.bats` checks soft deferral versus hard failure. Native Firefox and Sidebery onboarding remain a separate lane in the [runbook](../docs/runbooks/firefox.md). |

An ordinary preference edit needs the lightest meaningful render/parse check and
a target diff preview. Render the changed template with an explicit worktree
source; parse its native format. Add merge checks when ownership, deletion,
preservation, or security changes. Apply-time hooks have their own PTY lane.

`just test-shell tests/bats/hooks/tartelet-settings.bats tests/bats/hooks/tartelet-softnet.bats` uses fake external
app commands and a temporary Homebrew tree to check settings convergence,
credential exclusion, and network flag forwarding. `just test-python -p test_finder.py`
also requires macOS's native plist and service tools.
`BATS_TAGS=host just test-shell tests/bats/config/karabiner.bats` selects an explicit host case and requires the
installed Goku compiler, using a temporary Default profile and checking its mapping semantics without writing
the live Karabiner config.

Agentsview's comparison with the separate wiki producer is explicit:
`BATS_TAGS=host just test-shell tests/bats/agents/agentsview-parity.bats`.
It requires the local wiki checkout's `sync-sessions` script, or an explicit
`WIKI_SESSION_SYNC_SCRIPT` path. Ordinary discovery covers the modifier's own
ownership and archive reconciliation behavior.
`just test-shell tests/bats/hooks/agent-data-store.bats` covers hosts whose
agentsview and qmd stores live on another volume: linking, config
reconciliation through the link, refusal to hide existing data, and an
unavailable volume. A fake `uv` stands in for the modifier.

### Package helper checks

`just test-python -p test_dotpkgs.py` exercises the installed command shape,
policy-aware status, declaration edits, dry-run isolation, shared-file merging,
native failures, build receipts, human views, truthful missing/disabled states,
selection isolation, partial-write outcomes, and native stream passthrough.
`just test-tools` provisions its pinned
Python dependencies from `scripts/packages/dotpkgs/pyproject.toml`.
Brew/app audit projections and fork freshness share this implementation; run
`just test-shell tests/bats/packages/brew-inventory.bats tests/bats/packages/fork-reconcile.bats`
with the banner suites after changing its output contract.

The old APM banner text/JSON fallback assertion targeted a retired CLI interface.
The banner now tests the shared summary protocol; the Python suite independently
checks the shared lock and upstream-ref comparisons. Brew/mise banner fixtures
exercise real dotpkgs parsing through external command substitutes.

### Chezmoi workflow checks

`just test-python -p test_chezmoi.py` covers initialization and
source exclusions. `just test-shell tests/bats/hooks/chezmoi-status.bats` applies to a temporary home,
substitutes service commands, and verifies clean status. Use
`just test-shell tests/bats/hooks/plist-hooks.bats tests/bats/hooks/sudo-keepalive.bats` for app prompts and privileged-phase
lifecycle; these substitute external app and sudo commands. For drift reporting,
use `just test-shell tests/bats/hooks/shell-banner.bats`. Its real PTY cases cover startup gating and
cached output. The Bats entrypoint runs the retained zsh regression scenario
against a temporary chezmoi destination. It covers each source, cache privacy,
locking, invalidation, failure cooldown, both SSH gates, future timestamps,
live-PID stale locks, and config/cache injection.

The retired drift suite's signature throttling, silent clean startup, renderer
selection and fallback, and preservation of an old banner after an error belong
to the removed feature. Fastfetch now renders on every eligible shell, and an
error publishes an unavailable row. Its old fixture and status/concurrency
helpers were removed with it. The branch scenario retains concurrency coverage.
`tests/bats/hooks/shell-banner-background.bats` restores the blocked-refresh
guarantee: a real PTY shell returns its cached row while the external check
waits for an explicit release, then publishes the new row after release.
`tests/bats/hooks/shell-banner-cache-repair.bats` verifies that either missing
rendered row forces repair despite a fresh timestamp, preserves private modes,
and leaves a complete fresh cache alone. Run all three with
`just test-shell tests/bats/hooks/shell-banner*.bats`.
The config suite exercises disabled/deselected rows, an empty enabled set,
local cache overrides, XDG paths with spaces, and mise's home-scoped cache.
The upgrade suite applies old then new source shapes and checks removal while
preserving local overrides. The lock scenario injects a scheduling pause after
stale metadata inspection to verify that two contenders cannot both acquire it.

Keep script-aware diff/dry-run and rendered shellcheck checks for changed apply
scripts. `just test-chezmoi-apply` previews `ci`, `personal`, `work`, and
`devbox`, each as the OS its type declares; Tart installation and live-machine
apply remain explicit operator lanes.

`just test-shell tests/bats/hooks/touchid-sudo.bats` checks PAM file creation,
metadata repair, unreadable and foreign-file preservation, edits during
authentication or staging, disable, and failed-write recovery in a temporary
directory. The sudo fixture checks installation ownership arguments and simulates
privileged reads. Authentication is substituted; no live PAM file or
sudo credential is changed. Machine defaults are covered by
`just test-python -p test_machines.py`.

`just test-shell tests/bats/agents/wiki-sessions-sync.bats` checks the
raw-sync-before-QMD boundary, exit 7, the permission-owning app handoff, and
Claude ingest automation registration.

### Package and secret checks

| Change | Focused checks |
| --- | --- |
| Package data / Brewfile / install trust | `just test-python -p test_brewfile.py -p test_config_gates.py`, `just test-shell tests/bats/packages/brew-bundle.bats tests/bats/packages/brew-inventory.bats` |
| Setapp subscription apps | `just test-python -p test_setapp_applist.py`, `just test-shell tests/bats/packages/setapp-apps.bats` |
| Machine layers / elevation | `just test-python -p test_machines.py -p test_elevation.py -p test_chezmoi.py` |
| Secret references / licenses | `just test-shell tests/bats/config/secrets.bats` |
| Fork reconciliation / adoption | `just test-shell tests/bats/packages/fork-reconcile.bats tests/bats/packages/retired-packages.bats` and `just test-python -p test_fork_entry.py` |
| mise / GitHub extensions / Xcode scripts | `just test-shell tests/bats/packages/mise-install.bats tests/bats/packages/gh-extensions.bats tests/bats/packages/xcode-install.bats` for the changed installer. |
| Codex CLI standalone installer | `just test-shell tests/bats/packages/codex-standalone.bats`; role gate, normal-home targeting under an inherited `CODEX_HOME`, the sanitized installer environment that keeps managed shell startup files unedited, and the failure path that leaves the Homebrew cask for `08-retired-packages` to keep. |
| Claude Code native installer | `just test-shell tests/bats/packages/claude-native.bats`; `agent_clis` gate, the sanitized installer environment and update channel, retirement of both npm copies, the deferral that leaves them alone while a session still executes one (including through a mise version alias), and the two failure paths (warn when a `claude` remains on `PATH`, fail the apply when none does). |
| Cursor CLI installer | `just test-shell tests/bats/packages/cursor-agent.bats`; `agent_clis` gate, the sanitized installer environment, the skip once the launcher answers, and the warn/fail paths. |
| Orca settings | `just test-python -p test_orca.py` and `just test-shell tests/bats/hooks/plist-hooks.bats`; the desired-settings template per machine type, the profile-state writer against a fixture store (revision fence, content hash, participant and maintenance leases, foreign store version, index fallback), and the guard's Orca quit/relaunch cases. |
| Agent catalogue (`agents.toml`, `agent_clis`) | `just test-python -p test_agents.py -p test_machines.py`; catalogue contract, per-type selection, the config gates each agent owns, plugin-hook agent lists, the unknown-id diagnostic, and the plugins a machine keeps off (`agent_plugins_off`) across the client configs, script 36, and the mise CLI. `test_brewfile.py` covers the rendered mise harness entries and adapter formulae; `test_acpx.py` covers routing eligibility derived from that same selection. |

Inspect `scripts/packages/render-brewfile --machine-type <type>` for affected
types and the `--include-mas` opt-in. Tests use fake install commands; the macOS
CI formula installation step and Tart lanes validate actual installation.

### Agent-package checks

Each authored skill keeps its tests in its own `tests/` directory, which ships
with the skill. The marketplace check runs every one of them through
`agent-marketplace/tests/test_skills.py`, except the suites unittest cannot run,
which that file names. Run one skill directly, for example the search engine's
public-contract suite, with `python3 -m unittest discover -s agent-marketplace/src/utils-agent/skills/search/tests`.
The separate `zsh agent-marketplace/src/utils-agent/skills/skills-searcher/tests/skill-search.zsh`
checks consumer output compatibility, missing/rate-limited results, no-enrich,
run-wide call caps and safe preview/install argument quoting. Public trigger/task
prompts live in the search skill's `evals/evals.json`; live access and model
qualification are recorded in [search implementation qualification](../docs/research/search-skill-implementation.md).

The portable project owns packaging tests: `just -f agent-marketplace/justfile -d agent-marketplace check`
validates cached inputs, patches/overlays, skill entrypoints, cache exclusion, paths, critical content scanning,
versions, invocation pairs, shared root acquisition, independent plugin publication,
repeatability, and export.
It also runs the authored land-changes preferences helper's CLI tests: explicit
and saved named choices, repository/branch isolation, concurrent writes, malformed
configuration, semantic drift, bounded/dynamic groups, and deliberate v1 migration.
Disposable Git fixtures cover the direct-push refspec and tag boundary. The [land-changes decision scenarios](../agent-marketplace/src/review/skills/land-changes/evals/README.md)
require a separate authenticated model run with expected answers withheld.
`just test-agent-marketplace` delegates to it. `just test-tools` provisions its frozen APM 0.29.1
environment, and the project check runs in the required macOS CI lane.

The [document-authoring scenarios](../agent-marketplace/src/core/skills/doc-coauthoring/evals/README.md)
use separate authenticated model runs for creation, revision, interaction, portable
adoption, and isolated catalog discovery. Follow the scripted replies and keep
expected observations out of agent inputs. Packaging checks do not establish
authoring behavior or discovery.
`just test-doc-coauthoring-evals` replays the multi-revision accretion case
headlessly against an isolated copy of the live Claude config; it is
authenticated and spends tokens.

The Jev browser runner's offline suite lives in `tests/node/browser-jev/` and
runs only with the optional `just test-browser-jev` lane. Jev is suspended in
the default-disabled experimental plugin; ordinary CI deliberately no longer
protects its runtime contracts. All existing assertions, fixtures, and the
receipt evaluator are retained for explicit maintenance. It checks provider and runner contracts at external
HTTP/process boundaries using synthetic inputs, plus benchmark receipt
validation and reporting. The local fixture server in
`tests/fixtures/browser-jev/` keeps an independent result and effect ledger;
its `fixture.test.mjs` runs in that optional suite.
Offline cases must not invoke an installed browser, read live credentials, or
spend model tokens.

Real Orca/Jev trials are a separate host/network lane requiring a task-owned
page, the selected driver version, and the authorized Cloudflare credential.
Use the [experimental skill reference](../agent-marketplace/src/experimental/skills/browser-jev/references/jev.md)
for current execution requirements, the [fixture guide](fixtures/browser-jev/README.md)
for independent checks, and the [receipt evaluator](../scripts/eval/browser-jev.mjs)
for paired development and holdout reporting. Report those results separately
from offline tests and exported-plugin checks; neither proves a live browser
task or a speed improvement.

Consumer changes use `just test-python -p test_packages.py`, covering explicit policy,
artifact materialization/rollback, repository tool resolution when called from
outside the checkout, legacy-source ownership, and native CLI
reconciliation through subprocess fixtures. Its combined isolated chezmoi apply
covers scripts 35/36, managed symlinks, all four client configs, runtime skill
preservation, and an unchanged repeat apply. Run
`just test-python -p test_claude.py -p test_codex.py -p test_cursor.py -p test_pi.py` for the four independent
config merges. `just test-python -p 'test_console_*.py'` covers budget/frontmatter examples,
inventory, validation, staging, guarded edits, imported patch/overlay ownership,
paired policy/version changes, deletion, CLI behavior, and Node execution of the
shipped browser functions. Imported description/frontmatter edits refuse changed
marketplace inputs before any write, including with the dirty-write override.
Dependency deletion checks skill and supporting-payload uses across all plugins
again before writes; accepted cache content stays unchanged.
Temporary Git repositories disable automatic
maintenance and carry the pinned assertion libraries for staged validation.

The assertion migration record, retired as
`research/apm-marketplace-migration-verification.md` in the [ledger](../docs/retired.md),
accounts for retired renderer and vendoring tests. SOURCE metadata generation,
chezmoi filename escaping, upstream-shaped patch paths, and catalog filtering by
local eligibility changed deliberately; their old assertions do not apply.

`just test-agent-skill-packages-native` is a separate host lane requiring both
installed clients. It builds first, then exercises all published plugins through real
materialization/native CLI installation, versioned updates, stale-file removal,
relocation, disabled-state restoration, rollback, and artifact-root Git
consumption over local smart HTTP. It reads every Codex plugin and checks cached
payloads in both clients, with isolated HOME/CODEX_HOME/CLAUDE_CONFIG_DIR and no
model calls. Verified versions: Claude 2.1.261 and Codex 0.153.4.

Console producer verification uses `BATS_TAGS=host just test-shell tests/bats/agents/console-native.bats` and requires the exact Claude
2.1.258 build recorded by the console. A different build fails that check;
packaging success does not certify it. `just test-crit-evals` is an optional skill-behavior
lane that needs authenticated agents and network and consumes tokens. Neither is
implied by fixture success.

Claude and Pi footer payloads use `just test-python -p test_statuslines.py -k ClaudeStatuslineTests` and
`just test-python -p test_statuslines.py -k PiStatuslineTests`. The additional installed-Dash check is explicit:
`BATS_TAGS=host just test-shell tests/bats/agents/statusline-posix.bats`.

### Zsh behavior checks

Use Bats command cases and same-process scenarios for functions and wrappers.
For startup correctness, read [shell authoring](#shell-test-authoring) and run
`just zsh-fresh-shells`; `just zsh-fresh-shells selftest` adds the validator's
selftests and benchmark leg. `just zsh-fresh-shells bench` remains the explicit
benchmark lane. The native host `/bin/zsh` PTY implementation in
`scripts/audit/zsh-fresh-shells.zsh` retains authority for those checks.

Run docs lifecycle checks:

```sh
just test-docs-lifecycle
```

That command runs the validator's native fixture suite and validates this
checkout. The implementation lives in the portable `document-lifecycle` skill;
`docs/validate-doc-lifecycle.py` preserves this repo's defaults. Portability
fixtures run a standalone copy in a separate Git repo, including inventory,
locked-body, and retirement checks. `just check-docs-lifecycle` validates only
the checkout. CI discovers
the fixture cases with the other Python tests and runs the checkout check in
its static lane, so the fixtures execute once. The checkout check also fails
when `docs/inventory.md` is stale; `just docs-inventory` regenerates it.

Run `ghc`/`ohc` URL handling tests:

```sh
just test-shell tests/bats/programs/github-checkout.bats
```

Run Raycast Orca worktree tests:

```sh
just test-node
```

Run the Raycast extension build-hook contract tests:

```sh
just test-shell tests/bats/packages/raycast-extensions.bats
```

Run the Setapp app install-hook contract tests:

```sh
just test-shell tests/bats/packages/setapp-apps.bats
```

Run the full fresh-shell selftest:

```sh
just zsh-fresh-shells selftest
```

Run the authoritative fresh-shell correctness checks without the benchmark leg:

```sh
just zsh-fresh-shells
```

Run the authoritative startup benchmark via `zsh-bench`:

```sh
just zsh-fresh-shells bench
```

If `zsh-bench` is missing, bootstrap the pinned checkout:

```sh
git clone https://github.com/romkatv/zsh-bench ~/.cache/dotfiles-zsh-startup-bench/zsh-bench
git -C ~/.cache/dotfiles-zsh-startup-bench/zsh-bench checkout a3c48d65b9078ee1f8bbd4da8631a8fbc885c52a
```

Focus a run instead of naming a target. The three suite recipes take the
arguments their runners already understand, so a new case needs no recipe:

```sh
just test-shell tests/bats/hooks/shell-banner.bats   # one file
just test-shell tests/bats/packages                  # one subsystem
just test-shell tests/bats --filter 'drift'          # one case
BATS_TAGS=host just test-shell tests/bats/config/karabiner.bats
just test-python -p test_brewfile.py                 # one file
just test-python -k moom                             # one plist scenario
just test-python -k Plist                            # the whole plist suite
just test-node                                       # Raycast and offline browser-runner cases
```

`-p` selects files and `-k` selects test ids; both span every root, and a
selection that matches nothing fails rather than passing silently.

`just test-python -p test_host_mounts.py` uses simulated macOS disk commands and fstab probes,
plus real isolated chezmoi applies, to verify mount recovery, data preservation,
and failure before modifiers or package setup. It also covers attached option
values, preview flags outside JSON data, and both zsh startup paths with an
absent configured SSD directory. It does
not mount or unmount a physical disk.

`just test-shell tests/bats/hooks/chezmoi-status.bats` applies into a temporary home and uses test
executables for `launchctl` and Orca. A temporary home alone does not isolate
the caller's launchd services or app runtime.

`just test-python -p test_perfetto.py` covers the zsh xtrace converter, function-derived span layout, trace merge behavior, private artifact permissions, conversion failure handling, and the local Perfetto viewer URL helper.

## Plist merge verification

`just test-python -k Plist` checks the real merge executable, all rendered plist modifiers and scenario coverage. It requires uv, chezmoi and macOS `plutil`. The suite uses Python's standard library and temporary files; it does not read or write live preferences or invoke apply hooks.

Each entry in [config_merge/scenarios.py](config_merge/scenarios.py) supplies a bundle ID, managed input `overrides`, app-owned `local` values and independently `expected` values. A `check` callback can inspect structured app payloads or a rendered path. To add an app, add a scenario there and run the shared target. Use deliberately different current values to exercise replacement. Put local keys only in `local`: the shared check verifies they survive existing input and are absent when starting from empty input. VoiceInk's `KeyboardShortcuts_toggleEnhancement` is one such app-owned key.

The common checks render the actual adapter and desired fragment, execute the adapter with empty/XML/binary input, and verify desired values plus local state. They also assert exact bytes on a second merge and on equivalent, reordered binary input. Independent expected values and callbacks protect app intent; desired-derived checks alone cannot detect an incorrect managed preference.

Use `test.assert_typed_equal(actual, expected)` for structured app assertions. It compares types throughout dictionaries and lists, so booleans, integers and reals remain distinct; failures name the nested value. cmux shortcuts and VoiceInk prompts also independently require plist data blobs before decoding their JSON. The engine cases protect numeric type replacement, shared binary container references and unchanged NaN values. Finder's separate workflow test checks native plist types with `plutil -expect` before comparing extracted values.

[config_merge/test_discovery.py](config_merge/test_discovery.py) discovers plist modifiers under `home/`. Missing scenarios, stale entries and duplicate bundle IDs fail the suite. An exceptional modifier needs a repository-relative path and a non-empty ownership reason in `EXCEPTIONS`; there are currently no exceptions. A new app requires no task or CI roster edit.

Every app is its own test method, so `-k` selects one or several:

```sh
just test-python -k moom
just test-python -k voiceink -k tuna
```

Run `just test-shell tests/bats/hooks/plist-hooks.bats` and `just test-python -p test_config_gates.py` when hook or package ownership is also in scope. The separate `just test-python -p test_nvalt_colors.py` suite protects nvALT's color archive format.

## Permission onboarding

`just test-tcc-onboarding` builds the SwiftUI executable and runs native tests
against temporary SQLite databases and locally signed disposable binaries. It
covers exact grant/client matching, unknown and conflicting records, stale code
requirements, manifest validation, and app/helper resolution. It never reads the
host TCC databases or opens System Settings.

Review tests protect service-specific stale recovery, target-owned requests,
unreadable-record bootstrap, permission-first batching, app grouping, retained
selection after success, and visible Settings-launch errors. Model coverage
protects session deferral (paused rather than falsely complete), external grant
changes, preference persistence, and grouping without losing evidence. Signed
universal-binary fixtures distinguish damaged signatures from changed identity.
CLI tests cover the XDG manifest default, audit exit statuses, unreadable
databases failing even with no installed targets, stable `--json` shapes,
usage and manifest errors that never scan, `doctor`, and GUI-versus-CLI launch
dispatch. Manifest reloads retain the review session while adopting changed
reasons. Unknown and denied recovery never offers missing-grant drag instructions.
The model substitutes the Settings-opening boundary; no app or Settings is launched.

`just test-shell tests/bats/hooks/tcc-onboarding.bats tests/bats/hooks/tcc-installer.bats`
checks default desktop-role auditing and overrides, quiet matched output, unattended
audits, CLI report passthrough for deviations and unknown evidence, failing apply
when the helper lacks Full Disk Access, manifest and unexpected failures,
installer reuse, signing with one stable per-machine identity (and refusing to sign
without its keychain password), deferred updates, install-lock recovery, legacy-helper capability
detection, missing-toolchain failure, and shell-safe rendered paths. External OS
commands are substituted inside fixture directories. `just test-python -p test_tcc_manifest.py`
checks the rendered inventory, the CLI symlink, and their macOS/feature gates.

Actual System Settings drag/toggle/refresh and rebuild reauthorization remain
an attended lane in the [TCC runbook](../docs/runbooks/tcc-onboarding.md).

## Other validation lanes

`just test-agent-skill-packages-native` runs the combined native client scenario,
including Claude's `plugin validate` and Codex's app-server `plugin/read`.
Both installed clients are required; a missing client fails the lane.

Compare the tracked Orca settings with the `settings` row in Orca's
profile-state store, or push them with Orca closed (ADR 0042). Both render the
desired settings from this checkout:

```sh
just orca-settings check   # read-only; exits 1 on drift (also: just audit-orca-settings)
just orca-settings apply   # refuses while Orca holds the store
```

Run Tart VM install checks locally:

```sh
just test-install-tart smoke --dry-run
just test-install-tart smoke
just test-install-tart full
```

Smoke uses the Tahoe base image. Full uses the Tahoe Xcode image so routine validation does not spend the run downloading Xcode.

The current Tart install validation workflow is documented in `docs/runbooks/tart-mini-validation.md`.

Run focused-helper tests for the package renderer:

```sh
just test-python -p test_brewfile.py
just test-python -p test_setapp_applist.py
just test-python -p test_machines.py
just test-python -p test_elevation.py
```

Run agent skill package projection checks:

```sh
just test-python -p test_packages.py
```

Run the `ios-audit` skill's source-tree unit tests:

```sh
python3 -m unittest discover -s agent-marketplace/src/ios/skills/ios-audit/tests
```

Run native Claude and Codex plugin installation and recovery checks:

```sh
just test-agent-skill-packages-native
```

Run `repo-index` canonical clone discovery tests:

```sh
just test-shell tests/bats/programs/repo-index.bats
```
