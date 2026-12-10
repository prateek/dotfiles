# The loaded plist fixture assigns hook, pending, events, and quit_list.
# shellcheck disable=SC2154
load '../../support/common'
load '../../support/plist-hooks'

setup() { setup_hooks; }

@test "plist pre-hook refuses noninteractive writes over a running app" {
  pending_apps com.example.foo
  printf 'com.example.foo\n' > "$FIXTURE/running"
  run -1 bash "$hook" pre
  assert_failure 1
  assert_equal "$(cat "$pending")" com.example.foo
}

@test "plist pre-hook records changes for stopped apps and container preferences" {
  pending_apps com.example.foo
  printf ' M %s/Library/Containers/com.example.bar/Data/Library/Preferences/com.example.bar.plist\n' "$HOME" >> "$FIXTURE/status"
  run -0 bash "$hook" pre
  assert_success
  assert_equal "$(cat "$pending")" $'com.example.foo\ncom.example.bar'
}

@test "plist pre-hook with no changes leaves an empty pending list" {
  run -0 bash "$hook" pre
  assert_success
  [ ! -s "$pending" ]
}

@test "plist pre-hook treats drifted Orca settings like a pending plist for the running app" {
  orca_source 1
  printf 'com.stablyai.orca\n' > "$FIXTURE/running"
  run -1 bash "$hook" pre
  assert_failure 1
  assert_equal "$(cat "$pending")" com.stablyai.orca
  run -0 grep -c '^orca check --desired-b64 ' "$events"
  assert_output '1'
  : > "$FIXTURE/running"
  rm -f "$pending"
  run -0 bash "$hook" pre
  assert_success
  assert_equal "$(cat "$pending")" com.stablyai.orca
}

@test "plist pre-hook leaves Orca alone when its settings match or cannot be checked" {
  printf 'com.stablyai.orca\n' > "$FIXTURE/running"
  local status
  for status in 0 2; do
    orca_source "$status"
    rm -f "$pending"
    run -0 bash "$hook" pre
    assert_success
    [ ! -s "$pending" ]
  done
  # Without a chezmoi source directory the check is skipped entirely.
  unset CHEZMOI_SOURCE_DIR
  : > "$events"
  run -0 bash "$hook" pre
  assert_success
  [ ! -s "$pending" ]
  [ ! -s "$events" ]
}

@test "plist post-hook with empty or missing state has no app effects" {
  for state in missing empty; do
    if [[ "$state" == empty ]]; then : > "$pending"; fi
    run -0 bash "$hook" post
    assert_success
    [ ! -e "$pending" ]
    [ ! -s "$events" ]
  done
}

@test "plist post-hook nudges preferences once and relaunches only on opt-in" {
  for relaunch in 0 1; do
    : > "$events"
    printf 'com.example.foo\ncom.example.bar\n' > "$pending"
    run -0 env DOTFILES_RELAUNCH_AFTER_APPLY="$relaunch" bash "$hook" post
    assert_success
    [ ! -e "$pending" ]
    assert_equal "$(grep -c '^flush ' "$events")" 1
    if [[ "$relaunch" == 1 ]]; then
      assert_equal "$(grep '^open ' "$events")" $'open com.example.foo\nopen com.example.bar'
    else
      run -1 grep '^open ' "$events"
      assert_failure 1
    fi
  done
}

@test "plist hooks skip dry-run forms and preserve post state" {
  pending_apps com.example.foo
  printf 'com.example.foo\n' > "$FIXTURE/running"
  local args
  for args in 'chezmoi apply --dry-run' 'chezmoi apply --dry-run=true' \
    'chezmoi apply -n' 'chezmoi apply -nv' 'chezmoi apply -vn' \
    'chezmoi apply --dry-run=false -n'; do
    rm -f "$pending"
    run -0 env CHEZMOI_ARGS="$args" bash "$hook" pre
    assert_success
    [ ! -s "$pending" ]
    printf 'com.example.foo\n' > "$pending"
    run -0 env CHEZMOI_ARGS="$args" bash "$hook" post
    assert_success
    [ -s "$pending" ]
    [ ! -s "$events" ]
  done
}

@test "plist hooks honor explicit non-preview flags and ignore flags inside data" {
  pending_apps com.example.foo
  printf 'com.example.foo\n' > "$FIXTURE/running"
  local args
  for args in 'chezmoi apply --dry-run=false' 'chezmoi apply -v' \
    'chezmoi apply --override-data {"note":"words -n words"}' \
    'chezmoi apply -n --dry-run=false' 'chezmoi apply -n=false' \
    'chezmoi apply --override-data {"note":"words --dry-run words"}'; do
    rm -f "$pending"
    : > "$events"
    run -1 env CHEZMOI_ARGS="$args" bash "$hook" pre
    assert_failure 1
    [ -s "$pending" ]
    run -0 env CHEZMOI_ARGS="$args" bash "$hook" post
    assert_success
    assert_equal "$(cat "$events")" 'flush cfprefsd'
  done
}

@test "explicit plist skip avoids status queries and preserves pending post state" {
  rm "$FIXTURE/bin/chezmoi"
  cat > "$FIXTURE/bin/chezmoi" <<'STUB'
#!/bin/sh
printf 'unexpected status query\n' >> "$FIXTURE/events"
exit 99
STUB
  run -0 env DOTFILES_SKIP_PLIST_HOOKS=1 bash "$hook" pre
  assert_success
  [ ! -e "$pending" ]
  [ ! -s "$events" ]
  printf 'com.example.foo\n' > "$pending"
  run -0 env DOTFILES_SKIP_PLIST_HOOKS=1 bash "$hook" post
  assert_success
  [ -s "$pending" ]
  [ ! -s "$events" ]
}

@test "one terminal acceptance quits both apps and records them for relaunch" {
  pending_apps com.example.foo com.example.bar
  printf 'com.example.foo\ncom.example.bar\n' > "$FIXTURE/running"
  hook_dialogue ''
  assert_success
  assert_equal "$(cat "$events")" $'quit com.example.foo\nquit com.example.bar'
  assert_equal "$(cat "$quit_list")" $'com.example.foo\ncom.example.bar'
}

@test "declining the terminal prompt proceeds without quitting apps" {
  pending_apps com.example.foo com.example.bar
  printf 'com.example.foo\ncom.example.bar\n' > "$FIXTURE/running"
  hook_dialogue n
  assert_success
  [ ! -s "$events" ]
  [ ! -s "$quit_list" ]
  assert_equal "$(cat "$pending")" $'com.example.foo\ncom.example.bar'
}

@test "a stuck app is diagnosed and omitted from the relaunch list" {
  pending_apps com.example.foo com.example.bar
  printf 'com.example.foo\ncom.example.bar\n' > "$FIXTURE/running"
  printf 'com.example.bar\n' > "$FIXTURE/stuck"
  export DOTFILES_PLIST_QUIT_TIMEOUT_SECS=1
  hook_dialogue ''
  assert_success
  assert_equal "$(cat "$quit_list")" com.example.foo
  assert_regex "$(cat "$FIXTURE/transcript")" 'com.example.bar did not quit'
}

@test "inside Orca the pre-hook leaves Orca open, names the Terminal helper, and still quits other apps" {
  orca_source 1
  pending_apps com.example.foo
  printf 'com.example.foo\ncom.stablyai.orca\n' > "$FIXTURE/running"
  orca_pane_ancestry
  hook_dialogue ''
  assert_success
  assert_equal "$(grep '^quit ' "$events")" 'quit com.example.foo'
  assert_equal "$(cat "$quit_list")" com.example.foo
  assert_regex "$(cat "$FIXTURE/transcript")" 'open .*/\.local/bin/chezmoi-apply\.command'
  assert_equal "$(cat "$pending")" $'com.example.foo\ncom.stablyai.orca'
}

@test "inside Orca with only Orca pending the pre-hook proceeds noninteractively with the hint" {
  orca_source 1
  printf 'com.stablyai.orca\n' > "$FIXTURE/running"
  # An agent's shell under Orca's provider wrapper, itself under the terminal host.
  ancestry '100001 100002 /bin/zsh' '100002 100003 /Users/me/.local/bin/claude' \
    '100003 100004 /Applications/Orca.app/Contents/MacOS/orca-provider-exec' '100004 1 /sbin/launchd-stand-in'
  run -0 bash "$hook" pre
  assert_success
  assert_output --partial 'running inside Orca'
  assert_output --regexp 'open .*/\.local/bin/chezmoi-apply\.command'
  ! grep -q '^quit ' "$events"
  assert_equal "$(cat "$pending")" com.stablyai.orca
}

@test "outside Orca the pre-hook quits Orca even when the shell inherited Orca's environment" {
  orca_source 1
  printf 'com.stablyai.orca\n' > "$FIXTURE/running"
  local inherited
  for inherited in no yes; do
    rm -f "$FIXTURE/quit.com.stablyai.orca" "$pending" "$quit_list"
    : > "$events"
    if [[ "$inherited" == yes ]]; then
      # Terminal.app launched by `open` from an Orca pane carries the pane's
      # environment, and a path that merely mentions orca is not Orca.
      export TERM_PROGRAM=Orca ORCA_AGENT_PANE=pane-1 ORCA_WORKTREE_ID=wt-1
      ancestry '100001 100002 -zsh' '100002 100003 /Users/me/code/orca/bin/login' \
        '100003 1 /System/Applications/Utilities/Terminal.app/Contents/MacOS/Terminal'
    else
      unset TERM_PROGRAM ORCA_AGENT_PANE ORCA_WORKTREE_ID
      terminal_ancestry
    fi
    hook_dialogue ''
    assert_success
    assert_equal "$(grep '^quit ' "$events")" 'quit com.stablyai.orca'
    assert_equal "$(cat "$quit_list")" com.stablyai.orca
    run -1 grep -q 'inside' "$FIXTURE/transcript"
  done
}

@test "an unreadable process chain keeps Orca open and says why" {
  orca_source 1
  printf 'com.stablyai.orca\n' > "$FIXTURE/running"
  ancestry '100001 100002 /bin/zsh' '100002 1 <gone>'
  run -0 bash "$hook" pre
  assert_success
  assert_output --partial "can't rule out running inside"
  assert_output --partial 'ps could not read process 100002'
  assert_output --regexp 'open .*/\.local/bin/chezmoi-apply\.command'
  ! grep -q '^quit ' "$events"
}

@test "noninteractive refusal points scripts at the Terminal helper" {
  pending_apps com.example.foo
  printf 'com.example.foo\n' > "$FIXTURE/running"
  run -1 bash "$hook" pre
  assert_failure 1
  assert_output --regexp 'open .*/\.local/bin/chezmoi-apply\.command'
}

@test "post-hook relaunches successfully quit apps and removes both state files" {
  printf 'com.example.foo\ncom.example.bar\n' > "$pending"
  printf 'com.example.foo\n' > "$quit_list"
  run -0 bash "$hook" post
  assert_success
  assert_equal "$(cat "$events")" $'flush cfprefsd\nopen com.example.foo'
  [ ! -e "$pending" ]
  [ ! -e "$quit_list" ]
}

@test "post-hook deduplicates opt-in relaunches against apps it quit" {
  printf 'com.example.foo\ncom.example.bar\n' > "$pending"
  printf 'com.example.foo\n' > "$quit_list"
  run -0 env DOTFILES_RELAUNCH_AFTER_APPLY=1 bash "$hook" post
  assert_success
  assert_equal "$(grep '^open ' "$events")" $'open com.example.foo\nopen com.example.bar'
}

teardown() {
  if [[ ${BATS_TEST_COMPLETED:-} != 1 && -f "$FIXTURE/transcript" ]]; then
    cat "$FIXTURE/transcript" >&2
  fi
}
