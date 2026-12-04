load '../../support/common'

setup() {
  setup_fixture
  export TUNNEL_LOG="$FIXTURE/calls"
  : >"$TUNNEL_LOG"
  script="$DOTFILES_ROOT/home/dot_local/bin/executable_devbox-orca-tunnel"
  export DEVBOX_WS=me-devbox-1
  export STUB_STATE=STATE_RUNNING

  # ssh -G reports the quoted droidcli ProxyCommand that `droidcli devbox
  # ssh-config` writes; the forwarding ssh returns as if the server closed the
  # session.
  stub_proxycommand "'$FIXTURE/bin/droidcli' 'devbox' 'ssh' '-w' %h --proxy"
  stub droidcli 'case "$2" in
  list) printf "[{\"name\":\"other-devbox\",\"state\":\"STATE_STOPPED\"},{\"name\":\"me-devbox-1\",\"state\":\"%s\"}]\n" "$STUB_STATE" ;;
esac'
  stub gcloud 'echo token'
  stub lsof 'exit 1'
  stub launchctl 'printf "\tstate = running\n"'
}

# Each stub records its name and arguments, then runs its body.
stub() {
  printf '#!/usr/bin/env bash\nprintf "%%s %%s\\n" "${0##*/}" "$*" >>"$TUNNEL_LOG"\n%s\n' "$2" >"$FIXTURE/bin/$1"
  chmod +x "$FIXTURE/bin/$1"
}

stub_proxycommand() {
  stub ssh "[[ \"\$1\" != -G ]] || echo \"proxycommand /usr/bin/env PATH='/opt/x':\\\"\\\$PATH\\\" $1\""
}

# gcloud whose own login needs reauthentication while ADC still works, as on
# 2026-12-03.
stub_gcloud_login_expired() {
  stub gcloud 'if [[ "$2" == application-default ]]; then echo token; exit; fi
echo "ERROR: (gcloud.auth.print-access-token) Reauthentication failed. cannot prompt during non-interactive execution." >&2
exit 1'
}

@test "run starts a stopped box and then forwards to it" {
  export STUB_STATE=STATE_STOPPED
  run_bash 1 "$script" run
  assert_failure 1
  assert_line --partial 'ok    gcloud: login and application-default credentials valid'
  assert_line --partial 'workstation: me-devbox-1 stopped; starting it'
  assert_line --partial 'ok    workstation: me-devbox-1 started'
  run cat "$TUNNEL_LOG"
  assert_line 'droidcli devbox list --json'
  assert_line 'droidcli devbox start -w me-devbox-1 --no-wait'
  assert_line --regexp '^ssh -N .* -L 127\.0\.0\.1:16768:localhost:6768 me-devbox-1$'
}

@test "run leaves a running box alone and forwards to it" {
  run_bash 1 "$script" run
  assert_line --partial 'ok    workstation: me-devbox-1 running'
  assert_line --partial 'forwarding 127.0.0.1:16768 -> me-devbox-1:6768'
  run grep -c '^droidcli devbox start' "$TUNNEL_LOG"
  assert_output 0
}

@test "An ssh entry from droidcli devpod ssh-config still resolves droidcli" {
  stub_proxycommand "'$FIXTURE/bin/droidcli' devpod ssh %h --proxy"
  run_bash 1 "$script" run
  assert_line --partial "ok    ssh: droidcli entry via $FIXTURE/bin/droidcli"
  assert_line --partial 'forwarding 127.0.0.1:16768 -> me-devbox-1:6768'
}

@test "An expired gcloud login fails preflight even while ADC is valid" {
  stub_gcloud_login_expired
  run_bash 1 "$script" run
  assert_line --partial 'FAIL  gcloud: login token failed: credentials need reauthentication'
  assert_line --partial 'fix: gcloud auth login --update-adc'
  run grep -E '^(droidcli|ssh -N) ' "$TUNNEL_LOG"
  assert_failure
}

@test "Expired ADC names the same fix and keeps launchd retrying" {
  stub gcloud 'if [[ "$2" != application-default ]]; then echo token; exit; fi
echo "ERROR: (gcloud.auth.application-default.print-access-token) Reauthentication failed. invalid_rapt" >&2
exit 1'
  run_bash 1 "$script" run
  assert_line --partial 'FAIL  gcloud: application-default token failed: credentials need reauthentication'
  assert_line --partial 'fix: gcloud auth login --update-adc'
  run grep -E '^(droidcli|ssh -N) ' "$TUNNEL_LOG"
  assert_failure
}

@test "status reports an expired gcloud login" {
  stub_gcloud_login_expired
  run_bash 1 "$script" status
  assert_line 'FAIL  gcloud: login token failed: credentials need reauthentication'
  assert_line '      fix: gcloud auth login --update-adc'
}

@test "A missing box name stops launchd retrying" {
  unset DEVBOX_WS
  run_bash 0 "$script" run
  assert_line --partial 'FAIL  box: no DEVBOX_WS in the environment or ~/.devbox.local'
  run grep -E '^(gcloud|droidcli|ssh) ' "$TUNNEL_LOG"
  assert_failure
}

@test "A box missing from the devbox list stops launchd retrying" {
  export DEVBOX_WS=gone-devbox-1
  run_bash 0 "$script" run
  assert_line --partial 'FAIL  workstation: gone-devbox-1 is not one of your devboxes'
  run grep '^ssh -N ' "$TUNNEL_LOG"
  assert_failure
}

@test "A declared devbox that was never created stops launchd retrying" {
  export STUB_STATE=NOT_CREATED
  run_bash 0 "$script" run
  assert_line --partial 'FAIL  workstation: me-devbox-1 is not created'
  assert_line --partial 'fix: droidcli devbox apply'
  run grep -E '^(droidcli devbox start|ssh -N) ' "$TUNNEL_LOG"
  assert_failure
}

@test "run does not connect while another process holds the port" {
  stub lsof 'echo 4242'
  stub ps 'echo python3'
  run_bash 1 "$script" run
  assert_line --partial 'FAIL  port: 127.0.0.1:16768 is already held by pid 4242 (python3)'
  run grep '^ssh -N ' "$TUNNEL_LOG"
  assert_failure
}

@test "status reports a stopped box without starting it" {
  export STUB_STATE=STATE_STOPPED
  run_bash 1 "$script" status
  assert_failure 1
  assert_line 'ok    box: me-devbox-1'
  assert_line 'FAIL  workstation: me-devbox-1 stopped'
  assert_line 'FAIL  port: 127.0.0.1:16768 closed'
  run grep -c '^droidcli devbox start' "$TUNNEL_LOG"
  assert_output 0
}
