load '../../support/common'

setup() {
  setup_fixture
  export ONSTART_LOG="$FIXTURE/calls"
  : >"$ONSTART_LOG"
  script="$DOTFILES_ROOT/scripts/devbox/onstart"
  state="$XDG_STATE_HOME/dotfiles"
  mkdir -p "$HOME/.local/bin"
  stub chezmoi 'if [[ "$*" == *execute-template* ]]; then printf "%s\n" "${STUB_MACHINE_TYPE:-devbox}"; fi'
  # flock -n <fd|file> [command]: fail when the test holds the lock.
  stub flock '[[ -z "${STUB_LOCK_HELD:-}" ]] || exit 1; shift 2; [[ $# -eq 0 ]] || "$@"'
  stub setsid ''
  stub "$HOME/.local/bin/orca-devpod-reconcile" ''
  export CRONTAB_FILE="$FIXTURE/crontab"
  stub crontab '[[ -z "${CRONTAB_BROKEN:-}" ]] || { echo "crontab: cannot read the spool" >&2; exit 1; }
case "$1" in
  -l) cat "$CRONTAB_FILE" 2>/dev/null || { echo "no crontab for me" >&2; exit 1; } ;;
  -) cat >"$CRONTAB_FILE" ;;
esac'
  stub getent 'echo "me:x:1000:1000::/home/me:/bin/bash"'
}

# The calls a boot makes besides locking and scheduling the daily update.
boot_calls() {
  grep -Ev '^(flock|crontab|getent) ' "$ONSTART_LOG"
}

# Each stub records its name and arguments, then runs its body.
stub() {
  local path="$1"
  [[ "$path" == /* ]] || path="$FIXTURE/bin/$path"
  printf '#!/usr/bin/env bash\nprintf "%%s %%s\\n" "${0##*/}" "$*" >>"$ONSTART_LOG"\n%s\n' "$2" >"$path"
  chmod +x "$path"
}

wait_for_log() {
  local _
  for _ in $(seq 50); do
    grep -Fxq "$1" "$ONSTART_LOG" && return
    sleep 0.1
  done
  return 1
}

@test "The first boot detaches the first apply and starts nothing else" {
  run_bash 0 "$script"
  assert_success
  [[ "$stderr" == *"first apply detached; follow $state/devbox-first-apply.log"* ]]
  wait_for_log "setsid $script --first-apply"
  run boot_calls
  assert_output "setsid $script --first-apply"
}

@test "A boot during the first apply leaves it running" {
  STUB_LOCK_HELD=1 run_bash 0 "$script"
  assert_success
  [[ "$stderr" == *"first apply still running"* ]]
  run boot_calls
  assert_failure
}

@test "The first apply selects devbox, applies, marks success, and starts Orca" {
  unset DEVBOX_ORCA_HEADLESS_ENABLED
  run_bash 0 "$script" --first-apply
  assert_success
  [ -e "$state/devbox-first-apply.done" ]
  run cat "$ONSTART_LOG"
  assert_line --index 1 "chezmoi --no-pager --no-tty init --source $DOTFILES_ROOT --promptChoice machine_type=devbox"
  assert_line --index 3 "chezmoi --no-pager --no-tty apply"
  assert_line --index 4 "orca-devpod-reconcile start"
}

@test "The first apply refuses a config of another machine type" {
  STUB_MACHINE_TYPE=work run_bash 1 "$script" --first-apply
  assert_failure
  [[ "$stderr" == *"refusing to apply machine_type=work (expected devbox)"* ]]
  [ ! -e "$state/devbox-first-apply.done" ]
  run grep -E '^(chezmoi --no-pager --no-tty apply|orca-devpod-reconcile .*)$' "$ONSTART_LOG"
  assert_failure
}

@test "Later boots only reconcile Orca, detached, and only an explicit false stops it" {
  stub setsid 'exec "$@"'
  mkdir -p "$state"
  touch "$state/devbox-first-apply.done"
  # The devbox platform sets no DEVBOX_ORCA_HEADLESS_ENABLED.
  unset DEVBOX_ORCA_HEADLESS_ENABLED
  run_bash 0 "$script"
  assert_success
  wait_for_log "orca-devpod-reconcile start"
  DEVBOX_ORCA_HEADLESS_ENABLED=false run_bash 0 "$script"
  assert_success
  wait_for_log "orca-devpod-reconcile stop"
  run boot_calls
  assert_output $'setsid '"$script"$' --reconcile-orca\norca-devpod-reconcile start\nsetsid '"$script"$' --reconcile-orca\norca-devpod-reconcile stop'
}

@test "Every boot schedules one daily update beside other cron entries" {
  printf '0 9 * * * orca-job\n' >"$CRONTAB_FILE"
  run_bash 0 "$script"
  run_bash 0 "$script"
  run grep -c 'devbox dotfiles daily update' "$CRONTAB_FILE"
  assert_output 1
  run grep -c 'orca-job' "$CRONTAB_FILE"
  assert_output 1

  # The entry runs the update through the login shell and logs it.
  entry="$(grep 'devbox dotfiles daily update' "$CRONTAB_FILE")"
  [[ "$entry" == "30 8 * * * /bin/bash -lc "* ]]
  mkdir -p "$state"
  touch "$state/devbox-first-apply.done"
  : >"$ONSTART_LOG"
  # The login shell would drop the stubs from PATH here.
  run_without_reporting_fds 0 sh -c "bash -c ${entry#30 8 \* \* \* /bin/bash -lc }"
  assert_success
  run grep -Fx 'chezmoi --no-pager --no-tty update' "$ONSTART_LOG"
  assert_success
  run cat "$state/devbox-update.log"
  assert_output --partial "update finished"
}

@test "A crontab that cannot be read does not keep Orca from starting" {
  stub setsid 'exec "$@"'
  mkdir -p "$state"
  touch "$state/devbox-first-apply.done"
  CRONTAB_BROKEN=1 run_bash 0 "$script"
  assert_success
  [[ "$stderr" == *"cannot read the crontab, so the daily update is not scheduled: crontab: cannot read the spool"* ]]
  wait_for_log "orca-devpod-reconcile start"
  run grep -c '^crontab -$' "$ONSTART_LOG"
  assert_output 0
}

@test "The update waits for the first apply and never overlaps another apply" {
  run_bash 1 "$script" --update
  [[ "$stderr" == *"the first apply has not finished; not updating"* ]]

  mkdir -p "$state"
  touch "$state/devbox-first-apply.done"
  STUB_LOCK_HELD=1 run_bash 0 "$script" --update
  assert_success
  [[ "$stderr" == *"another apply holds $state/devbox-first-apply.lock; skipping this update"* ]]
  run grep '^chezmoi ' "$ONSTART_LOG"
  assert_failure
}
