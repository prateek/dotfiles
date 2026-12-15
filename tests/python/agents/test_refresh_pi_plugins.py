import json
import os
import sys
import textwrap
import time

from tests.support.python import ROOT, RepoTestCase

SCRIPT = ROOT / ".agents/skills/agent-skill-management/scripts/refresh-pi-plugins"

# Stands in for pi's RPC mode with pi-claude-marketplace loaded. It logs each request
# and answers like pi 1.10: get_commands lists the extension command, and a prompt for
# it is answered only after the handler finishes. In RPC mode the extension reports
# through entry_appended records. FAKE_PI_MODE selects a failure to imitate.
FAKE_PI = textwrap.dedent("""\
    #!{python}
    import json, os, sys
    from pathlib import Path

    log = Path(os.environ["FAKE_PI_LOG"])
    mode = os.environ["FAKE_PI_MODE"]
    market = Path(os.environ["FAKE_PI_MARKET"])
    state = Path(os.environ["HOME"]) / ".pi/agent/pi-claude-marketplace/state.json"


    def record(text):
        with log.open("a") as handle:
            handle.write(text + "\\n")


    def emit(message):
        sys.stdout.write(json.dumps(message) + "\\n")
        sys.stdout.flush()


    def entry(severity, summary):
        emit({{"type": "entry_appended", "entry": {{"type": "custom", "customType": "claude-plugin",
                                                   "data": {{"severity": severity, "summary": summary}}}}}})


    def apply_update():
        data = json.loads(state.read_text())
        for name, plugin in data["marketplaces"]["prateek-local"]["plugins"].items():
            manifest = market / "plugins" / name / ".claude-plugin/plugin.json"
            plugin["version"] = json.loads(manifest.read_text())["version"]
        state.write_text(json.dumps(data))
        entry("info", "Plugin update: 1 updated")


    record("start")
    if mode == "exit":
        os._exit(3)
    for line in sys.stdin:
        request = json.loads(line)
        if request["type"] == "get_commands":
            record("get_commands")
            commands = [{{"name": "skill:core-lore", "source": "skill"}}]
            if mode != "noextension":
                commands.append({{"name": "claude:plugin", "source": "extension"}})
            emit({{"type": "response", "id": request["id"], "command": "get_commands", "success": True,
                   "data": {{"commands": commands}}}})
            continue
        if request["type"] != "prompt":
            record("unexpected " + request["type"])
            continue
        message = request["message"]
        record(message)
        if mode == "silent":
            continue
        if mode == "garbage":
            sys.stdout.write("stray console.log from an extension\\n")
        if mode == "dialog" and message.startswith("/claude:plugin marketplace"):
            emit({{"type": "extension_ui_request", "id": "d1", "method": "confirm", "title": "Trust?"}})
            record("dialog reply " + sys.stdin.readline().strip())
        if message == "/claude:plugin update @prateek-local":
            if mode == "extension_error":
                emit({{"type": "extension_error", "extensionPath": "command:claude:plugin", "error": "boom"}})
            elif mode != "ignore":
                apply_update()
            if mode == "warn":
                entry("warning", "Warning: one plugin skipped")
        disposition = "started" if mode == "unhandled" else "handled"
        emit({{"type": "response", "id": request["id"], "command": "prompt", "success": True,
               "data": {{"disposition": disposition}}}})
    if mode == "flood":
        # More than a pipe buffer after stdin closes; a client that stops reading stalls pi here.
        for _ in range(4000):
            emit({{"type": "noise", "pad": "x" * 100}})
    os._exit(0)
""")


class RefreshPiPluginsTests(RepoTestCase):
    def setUp(self):
        super().setUp()
        self.market = self.work / "marketplace"
        self.log = self.work / "pi.log"
        self.fake_bin = self.work / "bin"
        self.fake_bin.mkdir()
        fake = self.fake_bin / "pi"
        fake.write_text(FAKE_PI.format(python=sys.executable))
        fake.chmod(0o755)
        for name, version in (("core", "1.6.1"), ("crit", "1.1.0"), ("design", "1.2.3")):
            manifest = self.market / "plugins" / name / ".claude-plugin/plugin.json"
            manifest.parent.mkdir(parents=True)
            manifest.write_text(json.dumps({"name": name, "version": version}))
        catalog = self.market / ".claude-plugin/marketplace.json"
        catalog.parent.mkdir(parents=True)
        catalog.write_text(json.dumps({"name": "prateek-local", "plugins": [
            {"name": name, "source": f"./plugins/{name}"} for name in ("core", "crit", "design")]}))
        config = self.home / ".pi/agent/claude-plugins.json"
        config.parent.mkdir(parents=True)
        config.write_text(json.dumps({
            "marketplaces": {"prateek-local": {"source": str(self.market), "autoupdate": False}},
            "plugins": {"core@prateek-local": {"enabled": True}, "crit@prateek-local": {"enabled": True},
                        "design@prateek-local": {"enabled": False}},
        }))
        self.state = self.home / ".pi/agent/pi-claude-marketplace/state.json"
        self.state.parent.mkdir(parents=True)
        self.write_state("1.2.1")

    def write_state(self, core: str):
        self.state.write_text(json.dumps({"marketplaces": {"prateek-local": {"plugins": {
            "core": {"version": core}, "crit": {"version": "1.1.0"}}}}}))

    def core_version(self) -> str:
        return json.loads(self.state.read_text())["marketplaces"]["prateek-local"]["plugins"]["core"]["version"]

    def requests(self) -> list[str]:
        return self.log.read_text().splitlines()

    def run_refresh(self, mode: str, *, status: int = 0, timeout: str = "10"):
        env = {
            "PATH": f"{self.fake_bin}{os.pathsep}{os.environ['PATH']}", "FAKE_PI_MODE": mode,
            "FAKE_PI_LOG": str(self.log), "FAKE_PI_MARKET": str(self.market),
            "REFRESH_PI_TIMEOUT_SECONDS": timeout,
        }
        result = self.command([str(SCRIPT)], expected_status=status, env=env)
        self.assertNotIn(b"Traceback", result.stderr)
        return result

    def test_a_stale_plugin_is_refreshed_through_the_extension_update_in_order(self):
        result = self.run_refresh("update")
        self.assertIn("core 1.2.1 -> 1.6.1", result.stdout.decode())
        self.assertIn("Plugin update: 1 updated", result.stdout.decode())
        self.assertIn(b"plugins refreshed (2 enabled)", result.stdout)
        self.assertEqual(self.core_version(), "1.6.1")
        self.assertEqual(self.requests(), [
            "start",
            "get_commands",
            "/claude:plugin marketplace update prateek-local",
            "/claude:plugin update @prateek-local",
        ])

    def test_a_current_state_is_a_no_op_that_does_not_start_pi(self):
        self.write_state("1.6.1")
        result = self.run_refresh("update")
        self.assertIn(b"match their manifests (2 enabled)", result.stdout)
        self.assertFalse(self.log.exists())

    def test_a_missing_extension_fails_before_any_prompt_can_start_a_model_run(self):
        result = self.run_refresh("noextension", status=1)
        self.assertIn(b"pi has no /claude:plugin extension command", result.stderr)
        self.assertEqual(self.requests(), ["start", "get_commands"])

    def test_a_command_pi_does_not_handle_fails(self):
        result = self.run_refresh("unhandled", status=1)
        self.assertIn(b"pi did not handle '/claude:plugin marketplace update prateek-local'", result.stderr)
        self.assertEqual(self.requests(), ["start", "get_commands", "/claude:plugin marketplace update prateek-local"])

    def test_a_refresh_that_leaves_a_plugin_behind_fails_without_waiting(self):
        started = time.monotonic()
        result = self.run_refresh("ignore", status=1)
        self.assertIn(b"still behind after the refresh: core 1.2.1 -> 1.6.1", result.stderr)
        self.assertLess(time.monotonic() - started, 5)

    def test_an_extension_error_fails_the_refresh_and_names_its_cause(self):
        result = self.run_refresh("extension_error", status=1)
        self.assertIn(b"pi extension error: command:claude:plugin: boom", result.stderr)
        self.assertIn(b"raised an extension error", result.stderr)

    def test_extension_warnings_go_to_stderr(self):
        result = self.run_refresh("warn")
        self.assertIn(b"Warning: one plugin skipped", result.stderr)
        self.assertNotIn(b"Warning: one plugin skipped", result.stdout)

    def test_a_dialog_is_dismissed_and_the_refresh_continues(self):
        self.run_refresh("dialog")
        self.assertIn('dialog reply {"type": "extension_ui_response", "id": "d1", "cancelled": true}', self.requests())
        self.assertEqual(self.core_version(), "1.6.1")

    def test_output_after_the_last_response_cannot_stall_pi(self):
        started = time.monotonic()
        self.run_refresh("flood", timeout="5")
        self.assertLess(time.monotonic() - started, 5)
        self.assertEqual(self.core_version(), "1.6.1")

    def test_non_json_output_is_reported_and_skipped(self):
        result = self.run_refresh("garbage")
        self.assertIn(b"ignoring non-JSON pi output: stray console.log", result.stderr)
        self.assertEqual(self.core_version(), "1.6.1")

    def test_a_pi_that_exits_early_fails_with_a_clear_message(self):
        result = self.run_refresh("exit", status=1)
        self.assertIn(b"refresh failed: pi", result.stderr)
        self.assertIn(b"RPC", result.stderr)

    def test_a_pi_that_never_answers_is_stopped_by_the_timeout(self):
        started = time.monotonic()
        result = self.run_refresh("silent", status=1, timeout="1")
        self.assertIn(b"pi did not finish within 1s", result.stderr)
        self.assertLess(time.monotonic() - started, 10)

    def test_a_broken_config_fails_with_one_line_instead_of_a_traceback(self):
        (self.home / ".pi/agent/claude-plugins.json").write_text("{not json")
        result = self.run_refresh("update", status=1)
        self.assertIn(b"pi prateek-local refresh failed:", result.stderr)
        self.assertFalse(self.log.exists())
