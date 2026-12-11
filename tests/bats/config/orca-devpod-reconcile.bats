load '../../support/common'

setup() {
  setup_fixture
  export RECONCILE_LOG="$FIXTURE/calls"
  : >"$RECONCILE_LOG"
  script="$DOTFILES_ROOT/home/dot_local/bin/executable_orca-devpod-reconcile"
  export STUB_SESSION="$FIXTURE/tmux-session"
  deb="$XDG_CACHE_HOME/orca/9.8.7/orca-ide_9.8.7_amd64.deb"

  # The latest release is 9.8.7, already installed, and its package is an empty
  # file, whose SHA-512 the manifest carries.
  export RELEASE_MANIFEST="$FIXTURE/latest-linux.yml" DEB_PAYLOAD=""
  export ORCA_INSTALLED="$FIXTURE/installed" CRONTAB_FILE="$FIXTURE/crontab"
  release 9.8.7
  printf 9.8.7 >"$ORCA_INSTALLED"

  stub uname 'echo Linux'
  stub flock ''
  # A process table of command lines: pgrep matches it and pkill removes from
  # it, each by the pattern in its last argument.
  export PROCESSES="$FIXTURE/processes"
  echo "/usr/bin/python3 /home/me/adc-watch.py" >"$PROCESSES"
  stub pgrep 'grep -Eq -- "${*: -1}" "$PROCESSES"'
  stub pkill 'grep -Ev -- "${*: -1}" "$PROCESSES" >"$PROCESSES.next"; mv "$PROCESSES.next" "$PROCESSES"'
  stub getent 'echo "me:x:1000:1000::/home/me:/bin/bash"'
  # $DPKG_JOURNAL stands for the journal a dpkg run cut off mid-install leaves.
  # --configure -a replays it and finishes an unpacked or half-configured
  # package, but not a half-installed one, which needs its package again.
  export DPKG_JOURNAL="$FIXTURE/dpkg-journal"
  stub dpkg 'case "$1" in
  --print-architecture) echo amd64 ;;
  --compare-versions) [[ "$3" == lt && "$2" != "$4" && "$(printf "%s\n" "$2" "$4" | sort -V | head -n 1)" == "$2" ]] ;;
  --configure)
    rm -f "$DPKG_JOURNAL"
    read -r version state <"$ORCA_INSTALLED" 2>/dev/null || true
    [[ "$state" != unpacked && "$state" != half-configured ]] || printf %s "$version" >"$ORCA_INSTALLED" ;;
esac'
  # $ORCA_INSTALLED holds the version dpkg knows and, after a failed install,
  # the state it was left in.
  stub dpkg-query '[[ -s "$ORCA_INSTALLED" ]] || exit 1
read -r version state <"$ORCA_INSTALLED" || true
printf "%s %s\\n" "${state:-installed}" "$version"'
  # Serves the manifest while it exists, and the package payload otherwise.
  stub curl 'url="${*: -1}"
while (($#)); do [[ "$1" != --output ]] || out="$2"; shift; done
case "$url" in
  */latest/download/latest-linux.yml) cp "$RELEASE_MANIFEST" "$out" 2>/dev/null || exit 22 ;;
  *) printf %s "$DEB_PAYLOAD" >"$out"; [[ -z "${DEB_FAIL:-}" ]] || exit 22 ;;
esac'
  stub sudo 'shift; "$@"'
  stub timeout 'shift; "$@"'
  # Another apt holds the lists lock under APT_LISTS_LOCKED, failing an update
  # at once, as apt 2.8 does whatever its lock timeout. It holds the dpkg lock
  # under APT_LOCK_HELD, releasing it within a DPkg::Lock::Timeout wait unless
  # the value is "forever". Installing a package makes dpkg-query report the
  # version in its file name, left unpacked when APT_FAIL fails the install.
  stub apt-get 'if [[ " $* " == *" update "* ]]; then
  [[ -z "${APT_LISTS_LOCKED:-}" ]] || { echo "E: Could not get lock /var/lib/apt/lists/lock" >&2; exit 100; }
  exit 0
fi
[[ ! -e "$DPKG_JOURNAL" ]] || { echo "E: dpkg was interrupted, you must manually run dpkg --configure -a to correct the problem." >&2; exit 100; }
if [[ -n "${APT_LOCK_HELD:-}" ]] && [[ "$APT_LOCK_HELD" == forever || " $* " != *" -o DPkg::Lock::Timeout="* ]]; then
  echo "E: Could not get lock /var/lib/dpkg/lock-frontend" >&2
  exit 100
fi
package="${*: -1}"
[[ "$package" != *.deb ]] || { package="${package##*/orca-ide_}"; printf "%s%s" "${package%_amd64.deb}" "${APT_FAIL:+ unpacked}" >"$ORCA_INSTALLED"; }
[[ -z "${APT_FAIL:-}" ]] || exit 100'
  stub crontab '[[ -z "${CRONTAB_BROKEN:-}" ]] || { echo "crontab: cannot read the spool" >&2; exit 1; }
case "$1" in
  -l) cat "$CRONTAB_FILE" 2>/dev/null || { echo "no crontab for me" >&2; exit 1; } ;;
  -r) rm -f "$CRONTAB_FILE" ;;
  -) cat >"$CRONTAB_FILE" ;;
esac'
  # tmux runs the runner in the foreground and tracks one session in a file.
  stub tmux 'case "$1" in
  has-session) [[ -e "$STUB_SESSION" ]] ;;
  kill-session) rm -f "$STUB_SESSION" ;;
  new-session) : >"$STUB_SESSION"; "${@: -1}" ;;
esac'
  # The server refuses to start while another holds the data root. Otherwise it
  # leaves its orcad server and PTY daemon running detached, as Orca 1.4.261
  # does, reports ready, and makes a pairing offer unless told not to. An offer
  # also shows up in plain text, as a browser link carrying the code.
  # It also exits, ending its session, at a lock another machine id wrote, as
  # orcad does even when that machine is this one before a restart changed its
  # machine id.
  stub orca-ide 'orcad="/home/me/.config/orca/orcad-artifacts/linux-x64-glibc"
if grep -q "orcad-server.js" "$PROCESSES"; then echo "orcad_instance_lock_held"; exit 3; fi
lock="$XDG_CONFIG_HOME/orca/orcad.lock"
if [[ -e "$lock" ]] && ! grep -qF "\"machineIdentity\":\"$(<"$ORCA_MACHINE_ID_FILE")\"" "$lock"; then echo "orcad_instance_lock_holder_unverifiable"; rm -f "$STUB_SESSION"; exit 1; fi
echo "$orcad/runtimes/node-1/bin/node $orcad/0.1.0+abc/orcad-server.js --bind 0.0.0.0 --port 6768" >>"$PROCESSES"
echo "$orcad/runtimes/node-1/bin/node --max-semi-space-size=4 $orcad/0.1.0+abc/daemon-entry.js --socket s" >>"$PROCESSES"
pairing=",\"pairing\":{\"url\":\"orca://pair?code=secret\"}"
link="open http://127.0.0.1:6768/#pairing=orca%3A%2F%2Fpair%3Fcode%3Dsecret"
[[ " $* " != *" --no-pairing "* ]] || { pairing=""; link=""; }
printf "starting\n%s\n{\"type\":\"orca_server_ready\",\"boundEndpoint\":\"ws://0.0.0.0:6768\"%s}\n" "$link" "$pairing"'
  export ORCA_IDE_BIN="$FIXTURE/bin/orca-ide"
  export ORCA_BOOT_ID_FILE="$FIXTURE/boot_id" ORCA_MACHINE_ID_FILE="$FIXTURE/machine-id"
  echo 16948ff9-0948-427a-97de-b1f9a90f7b04 >"$ORCA_BOOT_ID_FILE"
  echo 8bea699a492c5148ae2a64f36b11a38e >"$ORCA_MACHINE_ID_FILE"
}

# Writes the lock orcad left on host $1 in boot $2, under machine id $3 (by
# default the one the workstation image had then) and uid $4 (this user's).
orcad_lock() {
  mkdir -p "$XDG_CONFIG_HOME/orca"
  printf '{"pid":1285829,"bootId":"%s","identity":"%s","acquiredAt":"2026-12-10T09:00:45.411Z","role":"orcad","machineIdentity":"%s","host":"%s"}' \
    "$2" "${4:-$(id -u)}" "${3:-c89a39d8c42e4835ac7f70c82423882b}" "$1" >"$XDG_CONFIG_HOME/orca/orcad.lock"
}

# Publishes a release manifest naming version $1, with electron-builder's shape.
release() {
  cat >"$RELEASE_MANIFEST" <<YAML
version: $1
files:
  - url: orca-linux.AppImage
    sha512: appimage
    size: 1
  - url: orca-ide_$1_amd64.deb
    sha512: z4PhNX7vuL3xVChQ1m2AB9Yg5AULVxXcg/SpIdNs6c5H0NE8XYXysP+DGNKHfuwvY7kxvUdBeoGlODJ6+SfaPg==
    size: 0
path: orca-linux.AppImage
sha512: appimage
YAML
}

# Each stub records its name and arguments, then runs its body.
stub() {
  printf '#!/usr/bin/env bash\nprintf "%%s %%s\\n" "${0##*/}" "$*" >>"$RECONCILE_LOG"\n%s\n' "$2" >"$FIXTURE/bin/$1"
  chmod +x "$FIXTURE/bin/$1"
}

@test "Pairing prints only the pairing URL on stdout" {
  run_bash 0 "$script" pair
  assert_success
  assert_output "orca://pair?code=secret"
  [[ "$stderr" != *"code=secret"* ]]
}

@test "A repeat start with the same runner and package changes nothing" {
  run_bash 0 "$script" start
  assert_success
  : >"$RECONCILE_LOG"
  run_bash 0 "$script" start
  assert_success
  [[ "$stderr" == *"already ready on remote port 6768"* ]]
  run grep -E '^(apt-get|tmux (new|kill)-session|orca-ide) ' "$RECONCILE_LOG"
  assert_failure
}

@test "Pairing keeps the code out of the serve log and leaves no offer behind" {
  run_bash 0 "$script" pair
  assert_success
  assert_output "orca://pair?code=secret"
  state="$XDG_STATE_HOME/orca-headless"
  run grep -c orca_server_ready "$state/serve.log"
  assert_output 1
  run grep -E 'secret|code%3D' "$state/serve.log"
  assert_failure
  [[ ! -e "$state/pairing-offer" ]]
}

@test "Start closes a pairing window and removes an unclaimed offer" {
  state="$XDG_STATE_HOME/orca-headless"
  mkdir -p "$state"
  printf 'orca://pair?code=stale\n' >"$state/pairing-offer"
  run_bash 0 "$script" start
  assert_success
  [[ ! -e "$state/pairing-offer" ]]
  run grep -- '--no-pairing' "$state/run"
  assert_success
}

@test "Start installs the release the manifest names and drops older packages" {
  old="$XDG_CACHE_HOME/orca/9.8.6/orca-ide_9.8.6_amd64.deb"
  mkdir -p "${old%/*}"
  : >"$old"
  printf 9.8.6 >"$ORCA_INSTALLED"
  run_bash 0 "$script" start
  assert_success
  [[ "$stderr" == *"installing Orca 9.8.7 over 9.8.6"* ]]
  run grep -E '^(curl .*/download/|apt-get .*install)' "$RECONCILE_LOG"
  assert_line --index 0 --partial "https://github.com/stablyai/orca/releases/latest/download/latest-linux.yml"
  assert_line --index 1 --partial "https://github.com/stablyai/orca/releases/download/v9.8.7/orca-ide_9.8.7_amd64.deb"
  assert_line --index 2 "apt-get -o DPkg::Lock::Timeout=900 install -y --reinstall $deb"
  [[ -f "$deb" && ! -e "${old%/*}" ]]
  run grep -c '^orca-ide serve ' "$RECONCILE_LOG"
  assert_output 1
}

@test "A package that fails the manifest checksum is not installed" {
  export DEB_PAYLOAD="tampered"
  printf 9.8.6 >"$ORCA_INSTALLED"
  run_bash 1 "$script" start
  [[ "$stderr" == *"checksum mismatch for downloaded Orca package"* ]]
  run grep -E '^apt-get .*install' "$RECONCILE_LOG"
  assert_failure
  [[ ! -e "$deb" ]]
  # The installed version serves instead.
  run grep -c '^# orca-ide 9.8.6$' "$XDG_STATE_HOME/orca-headless/run"
  assert_output 1
}

@test "Start reuses the last manifest when the release cannot be fetched" {
  rm "$RELEASE_MANIFEST"
  run_bash 1 "$script" start
  [[ "$stderr" == *"cannot read the latest Orca release"* ]]

  cp "$BATS_TEST_DIRNAME/../../../README.md" "$RELEASE_MANIFEST"
  run_bash 1 "$script" start
  [[ "$stderr" == *"cannot read the latest Orca release"* ]]

  cat >"$RELEASE_MANIFEST" <<'YAML'
version: 9.8.7
files:
  - url: orca-ide_9.8.7_amd64.deb
    sha512: z4PhNX7vuL3xVChQ1m2AB9Yg5AULVxXcg/SpIdNs6c5H0NE8XYXysP+DGNKHfuwvY7kxvUdBeoGlODJ6+SfaPg==
YAML
  run_bash 0 "$script" start
  rm "$RELEASE_MANIFEST"
  rm -rf "$XDG_STATE_HOME/orca-headless" "$STUB_SESSION"
  run_bash 0 "$script" start
  assert_success
  [[ "$stderr" == *"reusing the cached one"* ]]
  [[ "$stderr" == *"ready on remote port 6768"* ]]

  # A fetch that returns something else does not replace the cached manifest.
  echo '<html>rate limited</html>' >"$RELEASE_MANIFEST"
  run_bash 0 "$script" start
  assert_success
  [[ "$stderr" == *"reusing the cached one"* ]]
  run grep -c '^version: 9.8.7$' "$XDG_CACHE_HOME/orca/latest-linux.yml"
  assert_output 1
}

@test "A manifest whose package fails to download is not kept for the fallback" {
  run_bash 0 "$script" start
  release 9.8.8
  DEB_FAIL=1 run_bash 1 "$script" start
  [[ "$stderr" == *"could not download Orca 9.8.8"* ]]
  [[ ! -e "$XDG_CACHE_HOME/orca/9.8.8" ]]
  run grep -c '^version: 9.8.7$' "$XDG_CACHE_HOME/orca/latest-linux.yml"
  assert_output 1
  # The running server and its package are untouched.
  [[ -e "$STUB_SESSION" && -f "$deb" ]]
}

@test "A corrupt cached package is downloaded again before it is installed" {
  mkdir -p "${deb%/*}"
  echo corrupt >"$deb"
  printf 9.8.6 >"$ORCA_INSTALLED"
  run_bash 0 "$script" start
  assert_success
  run grep -c '^curl .*/releases/download/v9.8.7/orca-ide_9.8.7_amd64.deb$' "$RECONCILE_LOG"
  assert_output 1
  [[ -f "$deb" && ! -s "$deb" ]]
}

@test "An install that fails partway leaves the server serving, and the next start reinstalls" {
  run_bash 0 "$script" start
  release 9.8.8
  # apt unpacks 9.8.8, then fails: dpkg knows 9.8.8, but not as installed.
  APT_FAIL=1 run_bash 1 "$script" start
  [[ "$stderr" == *"the running server keeps serving"* ]]
  [[ -e "$STUB_SESSION" ]]
  : >"$RECONCILE_LOG"
  run_bash 0 "$script" start
  assert_success
  [[ "$stderr" != *"already ready"* ]]
  run grep -c "^apt-get .*install -y --reinstall .*orca-ide_9.8.8_amd64.deb$" "$RECONCILE_LOG"
  assert_output 1
  run grep -cE '^(tmux kill-session|orca-ide serve) ' "$RECONCILE_LOG"
  assert_output 2
  [[ ! -e "$deb" && -f "$XDG_CACHE_HOME/orca/9.8.8/orca-ide_9.8.8_amd64.deb" ]]
}

@test "Start on a fresh boot waits for another apt's locks instead of failing" {
  # A stop/start discards /usr, so nothing is installed or serving.
  rm "$ORCA_INSTALLED"
  APT_LISTS_LOCKED=1 APT_LOCK_HELD=1 run_bash 0 "$script" start
  assert_success
  [[ "$stderr" == *"could not refresh the package lists"* ]]
  [[ "$stderr" == *"ready on remote port 6768"* ]]
  run cat "$ORCA_INSTALLED"
  assert_output "9.8.7"
}

@test "A failed update starts the installed Orca when no server is running" {
  release 9.8.8
  APT_LOCK_HELD=forever run_bash 1 "$script" start
  [[ "$stderr" == *"the Orca update failed; serving the installed Orca 9.8.7"* ]]
  [[ "$stderr" == *"ready on remote port 6768"* ]]
  [[ -e "$STUB_SESSION" ]]
  run grep -c '^# orca-ide 9.8.7$' "$XDG_STATE_HOME/orca-headless/run"
  assert_output 1
  # The failed update's download stays cached for the next attempt.
  [[ -f "$XDG_CACHE_HOME/orca/9.8.8/orca-ide_9.8.8_amd64.deb" ]]
}

@test "A failed update leaves a running server alone and keeps its download" {
  run_bash 0 "$script" start
  release 9.8.8
  : >"$RECONCILE_LOG"
  APT_LOCK_HELD=forever run_bash 1 "$script" start
  [[ "$stderr" == *"already ready on remote port 6768"* ]]
  run grep -E '^(tmux (new|kill)-session|orca-ide) ' "$RECONCILE_LOG"
  assert_failure
  [[ -f "$deb" && -f "$XDG_CACHE_HOME/orca/9.8.8/orca-ide_9.8.8_amd64.deb" ]]
}

@test "A withdrawn release finishes the newer install that failed partway" {
  run_bash 0 "$script" start
  release 9.8.8
  APT_FAIL=1 run_bash 1 "$script" start
  release 9.8.7
  : >"$RECONCILE_LOG"
  run_bash 0 "$script" start
  assert_success
  [[ "$stderr" == *"latest release 9.8.7 is older than installed 9.8.8; keeping it"* ]]
  run grep -c "^apt-get .*install -y --reinstall .*orca-ide_9.8.8_amd64.deb$" "$RECONCILE_LOG"
  assert_output 1
  run grep -c '^# orca-ide 9.8.8$' "$XDG_STATE_HOME/orca-headless/run"
  assert_output 1
}

@test "An install that dpkg left interrupted is finished before the reinstall" {
  # The box stopped mid-install: dpkg left its journal, and apt refuses to
  # install anything until dpkg replays it.
  printf '9.8.7 half-installed' >"$ORCA_INSTALLED"
  : >"$DPKG_JOURNAL"
  run_bash 0 "$script" start
  assert_success
  [[ "$stderr" == *"ready on remote port 6768"* ]]
  run grep -c '^dpkg --configure -a$' "$RECONCILE_LOG"
  assert_output 1
  run cat "$ORCA_INSTALLED"
  assert_output "9.8.7"
}

@test "A withdrawn release finishes a newer install left half-configured, without its package" {
  printf '9.8.8 half-configured' >"$ORCA_INSTALLED"
  run_bash 0 "$script" start
  assert_success
  run grep -c '^dpkg --configure -a$' "$RECONCILE_LOG"
  assert_output 1
  run grep -c '^# orca-ide 9.8.8$' "$XDG_STATE_HOME/orca-headless/run"
  assert_output 1
}

@test "A withdrawn release does not downgrade a broken newer install whose package is gone" {
  printf '9.8.8 half-installed' >"$ORCA_INSTALLED"
  run_bash 1 "$script" start
  [[ "$stderr" == *"Orca 9.8.8 is only partly installed, and its package is no longer cached"* ]]
  run grep -E '^apt-get .*install' "$RECONCILE_LOG"
  assert_failure
  [[ ! -e "$STUB_SESSION" ]]
}

@test "A reconcile that finds the lock taken names the run holding it" {
  run_bash 0 "$script" start
  stub flock 'exit 1'
  run_bash 1 "$script" pair
  [[ "$stderr" == *"another reconcile (start since "*") is still running; a start can wait up to 15 minutes for another apt run"* ]]
}

@test "Pairing after an install that failed partway names the failure" {
  run_bash 0 "$script" start
  release 9.8.8
  APT_FAIL=1 run_bash 1 "$script" pair
  assert_output ""
  [[ "$stderr" == *"the Orca update failed, and no installed Orca can serve"* ]]
  [[ "$stderr" != *"made no pairing offer"* ]]
}

@test "Pairing after a failed update pairs on the installed Orca" {
  run_bash 0 "$script" start
  release 9.8.8
  DEB_FAIL=1 run_bash 0 "$script" pair
  assert_success
  assert_output "orca://pair?code=secret"
  run grep -c '^# orca-ide 9.8.7$' "$XDG_STATE_HOME/orca-headless/run"
  assert_output 1
}

@test "A start that cannot serve anything still schedules the daily retry" {
  rm "$ORCA_INSTALLED"
  APT_LOCK_HELD=forever run_bash 1 "$script" start
  [[ "$stderr" == *"no installed Orca can serve"* ]]
  [[ ! -e "$STUB_SESSION" ]]
  run grep -c 'orca-devpod-reconcile daily update' "$CRONTAB_FILE"
  assert_output 1
}

@test "Stop ends the detached server and PTY daemon, and nothing else" {
  run_bash 0 "$script" start
  echo "/opt/Orca/orca-ide /opt/Orca/resources/app.asar.unpacked/out/main/daemon-entry.js --socket old" >>"$PROCESSES"
  run grep -c . "$PROCESSES"
  assert_output 4
  run_bash 0 "$script" stop
  assert_success
  run cat "$PROCESSES"
  assert_output "/usr/bin/python3 /home/me/adc-watch.py"
}

@test "A withdrawn release does not downgrade or restart the running server" {
  release 9.8.8
  printf 9.8.8 >"$ORCA_INSTALLED"
  run_bash 0 "$script" start
  release 9.8.7
  : >"$RECONCILE_LOG"
  run_bash 0 "$script" start
  assert_success
  [[ "$stderr" == *"latest release 9.8.7 is older than installed 9.8.8; keeping it"* ]]
  [[ "$stderr" == *"already ready on remote port 6768"* ]]
  run grep -E '^(apt-get|tmux (new|kill)-session|orca-ide) ' "$RECONCILE_LOG"
  assert_failure
  [[ -f "$XDG_CACHE_HOME/orca/9.8.8/orca-ide_9.8.8_amd64.deb" ]]
  run grep -c '^version: 9.8.8$' "$XDG_CACHE_HOME/orca/latest-linux.yml"
  assert_output 1
}

@test "Start closes a pairing window even when the install then fails" {
  run_bash 0 "$script" pair
  release 9.8.8
  DEB_FAIL=1 run_bash 1 "$script" start
  [[ "$stderr" == *"closing the pairing window"* ]]
  [[ "$stderr" == *"serving the installed Orca 9.8.7"* ]]
  run grep -c -- '--no-pairing' "$XDG_STATE_HOME/orca-headless/run"
  assert_output 1
  [[ ! -e "$XDG_STATE_HOME/orca-headless/pairing-offer" ]]
}

@test "A crontab that cannot be read is left alone, and stop still stops the server" {
  printf '* * * * * other-job\n' >"$CRONTAB_FILE"
  CRONTAB_BROKEN=1 run_bash 1 "$script" start
  [[ "$stderr" == *"cannot read the crontab, so it is unchanged: crontab: cannot read the spool"* ]]
  CRONTAB_BROKEN=1 run_bash 1 "$script" stop
  [[ ! -e "$STUB_SESSION" ]]
  run cat "$CRONTAB_FILE"
  assert_output '* * * * * other-job'
  run grep -c '^crontab -$' "$RECONCILE_LOG"
  assert_output 0
}

@test "Start schedules one daily update beside other cron entries, and stop removes it" {
  printf '* * * * * other-job\n' >"$CRONTAB_FILE"
  # Cron runs the installed script by path, so install it as chezmoi does.
  install -m 755 "$script" "$HOME/orca-devpod-reconcile"
  script="$HOME/orca-devpod-reconcile"
  run_bash 0 "$script" start
  run_bash 0 "$script" start
  assert_success
  run grep -c 'orca-devpod-reconcile daily update' "$CRONTAB_FILE"
  assert_output 1
  run grep -c 'other-job' "$CRONTAB_FILE"
  assert_output 1

  # The scheduled command is a start that logs to the state directory.
  entry="$(grep 'orca-devpod-reconcile daily update' "$CRONTAB_FILE")"
  # It asks for the account's login shell, which would drop the stubs from
  # PATH here.
  [[ "$entry" == "0 9 * * * /bin/bash -lc "* ]]
  : >"$RECONCILE_LOG"
  run_without_reporting_fds 0 sh -c "bash -c ${entry#0 9 \* \* \* /bin/bash -lc }"
  assert_success
  run cat "$XDG_STATE_HOME/orca-headless/update.log"
  assert_output --partial "already ready on remote port 6768"

  run_bash 0 "$script" stop
  assert_success
  run cat "$CRONTAB_FILE"
  assert_output '* * * * * other-job'
}

@test "Start moves aside orcad's own lock from before a restart that changed the machine id" {
  orcad_lock "$(hostname)" 156caaf8-ef99-4544-ba89-1a9fded54bc4
  cp "$XDG_CONFIG_HOME/orca/orcad.lock" "$FIXTURE/lock-before"
  run_bash 0 "$script" start
  assert_success
  [[ "$stderr" == *"moved aside a stale orcad lock from boot 156caaf8-ef99-4544-ba89-1a9fded54bc4 under machine id c89a39d8c42e4835ac7f70c82423882b"* ]]
  [[ "$stderr" == *"ready on remote port 6768"* ]]
  [[ ! -e "$XDG_CONFIG_HOME/orca/orcad.lock" ]]
  moved=("$XDG_CONFIG_HOME"/orca/orcad.lock.stale-*)
  [[ "${#moved[@]}" -eq 1 ]]
  cmp "$FIXTURE/lock-before" "${moved[0]}"
}

@test "Start leaves alone a lock another host, boot or user may hold" {
  old_boot=156caaf8-ef99-4544-ba89-1a9fded54bc4
  for holder in "other-devbox $old_boot" "$(hostname) $(<"$ORCA_BOOT_ID_FILE")" \
    "$(hostname) $old_boot c89a39d8c42e4835ac7f70c82423882b 4242"; do
    # shellcheck disable=SC2086 # each holder is host, boot, machine id, uid
    orcad_lock $holder
    run_bash 1 "$script" start
    [[ "$stderr" == *"Orca exited before becoming ready"* ]]
    [[ -e "$XDG_CONFIG_HOME/orca/orcad.lock" ]]
  done

  # Under this machine id, orcad judges an earlier boot's lock itself, so the
  # reconciler leaves it for orcad to reclaim.
  orcad_lock "$(hostname)" "$old_boot" "$(<"$ORCA_MACHINE_ID_FILE")"
  run_bash 0 "$script" start
  assert_success
  [[ -e "$XDG_CONFIG_HOME/orca/orcad.lock" ]]
  run compgen -G "$XDG_CONFIG_HOME/orca/orcad.lock.stale-*"
  assert_failure
}
