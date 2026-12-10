setup_hooks() {
  setup_fixture
  hook="$FIXTURE/plist-hooks.sh"
  # Shared paths are consumed by the Bats cases.
  # shellcheck disable=SC2034
  pending="$XDG_STATE_HOME/dotfiles/plist-pending.txt" quit_list="$XDG_STATE_HOME/dotfiles/plist-quit-by-guard.txt"
  events="$FIXTURE/events"
  mkdir -p "$XDG_STATE_HOME/dotfiles"
  : > "$FIXTURE/status"
  : > "$FIXTURE/running"
  : > "$FIXTURE/stuck"
  : > "$events"
  # The suite itself may run in an Orca pane, so the hook sees a fake process
  # chain: plain Terminal unless a case opts into Orca.
  terminal_ancestry
  cp "$DOTFILES_ROOT/scripts/chezmoi-hooks/render-host-mount" "$FIXTURE/render-host-mount"
  "$TEST_PYTHON" - "$DOTFILES_ROOT/scripts/chezmoi-hooks/plist-hooks.sh" "$hook" "$FIXTURE/bin" <<'PY'
from pathlib import Path
import shlex
import sys
source, target, bin_dir = sys.argv[1:]
text = Path(source).read_text()
for tool in ('lsappinfo', 'osascript', 'killall', 'open'):
    text = text.replace('/usr/bin/' + tool, shlex.quote(str(Path(bin_dir) / tool)))
text = text.replace('/bin/ps ', shlex.quote(str(Path(bin_dir) / 'ps')) + ' ')
Path(target).write_text(text)
PY
  cat > "$FIXTURE/bin/app-tool" <<'STUB'
#!/bin/sh
set -eu
case "${0##*/}" in
  chezmoi)
    if [ "$1" = status ]; then
      [ "$2" = --path-style=absolute ]
      cat "$FIXTURE/status"
    else
      # render-host-mount renders the Orca desired-settings template.
      for arg in "$@"; do [ "$arg" = execute-template ] && found=1; done
      [ "${found:-0}" = 1 ]
      printf '{"theme":"dark"}\n'
    fi
    ;;
  lsappinfo)
    [ "$1" = info ] && [ "$2" = -only ] && [ "$3" = bundleid ]
    if grep -Fxq "$4" "$FIXTURE/running" && [ ! -e "$FIXTURE/quit.$4" ]; then
      printf '"LSBundleIdentifier"="%s"\n' "$4"
    fi
    ;;
  osascript)
    [ "$1" = -e ]
    id="$(printf '%s\n' "$2" | sed -n 's/^tell application id "\(.*\)" to quit$/\1/p')"
    [ -n "$id" ]
    printf 'quit %s\n' "$id" >> "$FIXTURE/events"
    if ! grep -Fxq "$id" "$FIXTURE/stuck"; then : > "$FIXTURE/quit.$id"; fi
    ;;
  killall)
    [ "$1" = -u ] && [ "$3" = cfprefsd ]
    printf 'flush cfprefsd\n' >> "$FIXTURE/events"
    ;;
  open)
    [ "$1" = -b ]
    printf 'open %s\n' "$2" >> "$FIXTURE/events"
    ;;
  ps)
    [ "$1" = -o ] && [ "$2" = ppid=,comm= ] && [ "$3" = -p ]
    # The hook's own pid is not in the table; its parent is the first row.
    first="" found=""
    while IFS=' ' read -r pid ppid comm; do
      [ -n "$first" ] || first="$pid"
      [ "$pid" = "$4" ] || continue
      found=1
      [ "$comm" != '<gone>' ] || exit 1
      printf '%6s %s\n' "$ppid" "$comm"
    done < "$FIXTURE/ps-table"
    [ -n "$found" ] || printf '%6s %s\n' "$first" /bin/bash
    ;;
  *) exit 99 ;;
esac
STUB
  chmod +x "$FIXTURE/bin/app-tool"
  for tool in chezmoi lsappinfo osascript killall open ps; do
    ln -s app-tool "$FIXTURE/bin/$tool"
  done
}

# The processes above the hook, nearest first, one "pid ppid comm" row each.
# Fake pids sit above macOS's pid range so they never collide with the hook's
# own. A "<gone>" comm makes ps fail for that pid, as for an exited process.
ancestry() {
  printf '%s\n' "$@" > "$FIXTURE/ps-table"
}

terminal_ancestry() {
  ancestry '100001 100002 -zsh' '100002 100003 login' \
    '100003 1 /System/Applications/Utilities/Terminal.app/Contents/MacOS/Terminal'
}

# An Orca terminal pane: its shell descends from the per-version terminal host.
orca_pane_ancestry() {
  local host="$HOME/Library/Application Support/orca/daemon-host/macos/terminal-host-0123abcd/app.noindex/Orca Agents.app/Contents"
  ancestry '100001 100002 /bin/zsh' "100002 100003 $host/Resources/daemon/bin/orca-terminal-host" \
    "100003 1 $host/MacOS/Orca Agents"
}

pending_apps() {
  local id
  for id in "$@"; do
    printf ' M %s/Library/Preferences/%s.plist\n' "$HOME" "$id"
  done > "$FIXTURE/status"
}

# A chezmoi source tree whose Orca settings reconciler reports the given exit
# code (1 = drift, 0 = in sync, 2 = skipped) and records its invocations.
orca_source() {
  local status="$1"
  export CHEZMOI_SOURCE_DIR="$FIXTURE/source"
  mkdir -p "$CHEZMOI_SOURCE_DIR/.chezmoitemplates" "$FIXTURE/scripts/orca"
  : > "$CHEZMOI_SOURCE_DIR/.chezmoitemplates/orca-settings.desired.json.tmpl"
  cat > "$FIXTURE/scripts/orca/settings-reconcile" <<STUB
#!/bin/sh
printf 'orca %s\n' "\$*" >> "$FIXTURE/events"
exit $status
STUB
  chmod +x "$FIXTURE/scripts/orca/settings-reconcile"
  printf '#!/bin/sh\nexit 0\n' > "$FIXTURE/bin/uv"
  chmod +x "$FIXTURE/bin/uv"
}

hook_dialogue() {
  run_zsh 0 "$DOTFILES_ROOT/tests/support/pty-dialogue.zsh" \
    "$FIXTURE/transcript" '[Y/n]' "$1" bash "$hook" pre
}
