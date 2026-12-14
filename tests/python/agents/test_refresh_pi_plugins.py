import json
import os
import sys
import textwrap
from pathlib import Path

from tests.support.python import ROOT, RepoTestCase

SCRIPT = ROOT / ".agents/skills/agent-skill-management/scripts/refresh-pi-plugins"

# Stands in for pi's RPC mode. It records each prompt it receives, and in "update"
# mode applies the extension's version-aware update: staged versions take the live manifests.
FAKE_PI = textwrap.dedent("""\
    #!{python}
    import json, os, sys
    from pathlib import Path

    log = Path(os.environ["FAKE_PI_LOG"])
    mode = os.environ["FAKE_PI_MODE"]
    market = Path(os.environ["FAKE_PI_MARKET"])
    state = Path(os.environ["HOME"]) / ".pi/agent/pi-claude-marketplace/state.json"
    log.open("a").write("start\\n")
    for line in sys.stdin:
        request = json.loads(line)
        message = request["message"]
        log.open("a").write(message + "\\n")
        if mode == "update" and message == "/claude:plugin update @prateek-local":
            data = json.loads(state.read_text())
            plugins = data["marketplaces"]["prateek-local"]["plugins"]
            for name, record in plugins.items():
                manifest = market / "plugins" / name / ".claude-plugin/plugin.json"
                record["version"] = json.loads(manifest.read_text())["version"]
            state.write_text(json.dumps(data))
            print(json.dumps({{"type": "extension_ui_request", "id": "n1", "method": "notify",
                               "message": "Plugin update: 1 updated"}}), flush=True)
        disposition = "started" if mode == "unhandled" else "handled"
        print(json.dumps({{"type": "response", "id": request["id"], "command": "prompt", "success": True,
                           "data": {{"disposition": disposition}}}}), flush=True)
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

    def write_state(self, core: str):
        self.state.write_text(json.dumps({"marketplaces": {"prateek-local": {"plugins": {
            "core": {"version": core}, "crit": {"version": "1.1.0"}}}}}))

    def run_refresh(self, mode: str, *, status: int = 0):
        env = {
            "PATH": f"{self.fake_bin}{os.pathsep}{os.environ['PATH']}", "FAKE_PI_MODE": mode,
            "FAKE_PI_LOG": str(self.log), "FAKE_PI_MARKET": str(self.market),
        }
        return self.command([str(SCRIPT)], expected_status=status, env=env)

    def test_a_stale_plugin_is_refreshed_through_the_extension_update_in_order(self):
        self.write_state("1.2.1")
        result = self.run_refresh("update")
        self.assertIn("core 1.2.1 -> 1.6.1", result.stdout.decode())
        self.assertEqual(json.loads(self.state.read_text())["marketplaces"]["prateek-local"]["plugins"]["core"]["version"],
                         "1.6.1")
        self.assertEqual(self.log.read_text().splitlines(), [
            "start",
            "/claude:plugin marketplace update prateek-local",
            "/claude:plugin update @prateek-local",
        ])

    def test_a_current_state_is_a_no_op_that_does_not_start_pi(self):
        self.write_state("1.6.1")
        result = self.run_refresh("update")
        self.assertIn(b"match their manifests (2 enabled)", result.stdout)
        self.assertFalse(self.log.exists())

    def test_a_refresh_that_leaves_a_plugin_behind_fails(self):
        self.write_state("1.2.1")
        result = self.run_refresh("ignore", status=1)
        self.assertIn(b"still behind after the refresh: core 1.2.1 -> 1.6.1", result.stderr)

    def test_a_command_pi_does_not_handle_fails_instead_of_starting_a_model_run(self):
        self.write_state("1.2.1")
        result = self.run_refresh("unhandled", status=1)
        self.assertIn(b"pi did not handle '/claude:plugin marketplace update prateek-local'", result.stderr)
        self.assertEqual(self.log.read_text().splitlines(), ["start", "/claude:plugin marketplace update prateek-local"])
