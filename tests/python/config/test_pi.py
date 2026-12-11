import json

from tests.support.python import ROOT, RepoTestCase
from .plugins import package_policy


class PiConfigTests(RepoTestCase):
    packages = [
        "npm:@earendil-works/pi-ai", "npm:@earendil-works/pi-coding-agent", "npm:@earendil-works/pi-tui",
        "npm:pi-claude-marketplace", "npm:typebox", "npm:pi-vim", "npm:pi-statusline",
        "git:github.com/ayghri/i-have-adhd",
    ]
    vim = {"clipboardMirror": "yank", "modeColors": {"insert": "borderMuted", "normal": "borderAccent", "ex": "warning"},
           "syncBorderColorWithMode": True}
    statusline = {"type": "command", "command": "~/.pi/agent/statusline.sh", "placement": "footer", "debounceMs": 300}
    telemetry_off = {"enableInstallTelemetry": False, "enableAnalytics": False}

    def test_dependency_order_and_nested_merge_preserve_user_preferences(self):
        modify = self.modifier("home/dot_pi/agent/modify_settings.json.tmpl")
        current = {
            "npmCommand": ["npm"], "packages": ["npm:pi-cursor-sdk@0.5.3", "npm:pi-vim", "npm:custom-package"],
            "provider": "openai", "model": "user-model", "theme": "user-owned",
            "piVim": {"clipboardMirror": "all", "modeColors": {"visual": "borderStrong"},
                      "modeChange": {"insert": "printf insert", "normal": "printf normal"}},
            "statusLine": {"type": "command", "command": "printf old"}, "trust": {"/code/worktree": True},
            "enableInstallTelemetry": True, "enableAnalytics": True,
        }
        result = self.command(modify, json.dumps(current).encode())
        expected = current | {
            "npmCommand": ["mise", "exec", "node", "--", "npm"], "packages": self.packages + ["npm:custom-package"],
            "piVim": self.vim | {"modeColors": self.vim["modeColors"] | {"visual": "borderStrong"},
                                 "modeChange": current["piVim"]["modeChange"]},
            "statusLine": self.statusline,
        } | self.telemetry_off
        self.assertEqual(json.loads(result.stdout), expected)
        self.assertIs(json.loads(result.stdout)["trust"]["/code/worktree"], True)
        self.assertEqual(self.command(modify, result.stdout).stdout, result.stdout)

    def test_empty_config_gets_only_managed_package_renderer_and_telemetry_settings(self):
        result = self.command(self.modifier("home/dot_pi/agent/modify_settings.json.tmpl"))
        self.assertEqual(json.loads(result.stdout), {
            "npmCommand": ["mise", "exec", "node", "--", "npm"], "packages": self.packages,
            "piVim": self.vim, "statusLine": self.statusline,
        } | self.telemetry_off)

    def test_managed_packages_replace_live_entries_for_the_same_package(self):
        # Pi identifies npm packages by name and git packages by URL, ignoring the pin.
        managed = ["npm:@scope/peer@2.0.0", "npm:pi-vim", "git:github.com/owner/tool@v2"]
        modify = self.modifier("home/dot_pi/agent/modify_settings.json.tmpl", data={"agents": {"pi": {"packages": managed}}})
        current = {"packages": ["npm:pi-vim@0.1.0", "npm:@scope/peer", {"source": "git:github.com/owner/tool@v1"},
                                "git:github.com/owner/other@v1", "npm:custom"]}
        result = self.command(modify, json.dumps(current).encode())
        self.assertEqual(json.loads(result.stdout)["packages"], managed + ["git:github.com/owner/other@v1", "npm:custom"])

    def test_retired_packages_leave_live_settings_whatever_their_pin(self):
        modify = self.modifier("home/dot_pi/agent/modify_settings.json.tmpl", data={"agents": {"pi": {
            "packages": ["npm:pi-vim"], "retired_packages": ["npm:old-bridge", "git:github.com/owner/gone"]}}})
        current = {"packages": ["npm:old-bridge@1.2.3", {"source": "git:github.com/owner/gone@v1"}, "npm:custom"]}
        result = self.command(modify, json.dumps(current).encode())
        self.assertEqual(json.loads(result.stdout)["packages"], ["npm:pi-vim", "npm:custom"])

    def test_marketplace_schema_and_enable_policy_match_the_package_policy(self):
        path = "home/dot_pi/agent/claude-plugins.json.tmpl"
        pi = json.loads(self.render(path))
        self.assertEqual(pi["schemaVersion"], 1)
        self.assertNotIn("_generated", pi)
        self.assertIn(".agent_plugins", (ROOT / path).read_text())
        self.assertEqual(pi["marketplaces"]["prateek-local"]["source"], str(self.home / ".agents/plugins"))
        self.assertIs(pi["marketplaces"]["prateek-local"]["autoupdate"], False)
        # The file is rendered whole, so retired official installs are left out, not pinned off.
        self.assertEqual({key: value["enabled"] for key, value in pi["plugins"].items()},
                         package_policy(retired=False, harness="pi"))

    def test_plugins_pi_cannot_load_are_left_out_with_their_marketplace(self):
        pi = json.loads(self.render("home/dot_pi/agent/claude-plugins.json.tmpl"))
        # Pi has no event for crit's PermissionRequest hook, so only the hook plugin stays out.
        self.assertIn("crit@prateek-local", pi["plugins"])
        self.assertNotIn("crit-plan-hook@prateek-local", pi["plugins"])
        # i-have-adhd reaches Pi as the upstream's own Pi package instead.
        self.assertNotIn("i-have-adhd@i-have-adhd", pi["plugins"])
        self.assertNotIn("i-have-adhd", pi["marketplaces"])
        settings = json.loads(self.command(self.modifier("home/dot_pi/agent/modify_settings.json.tmpl")).stdout)
        self.assertIn("git:github.com/ayghri/i-have-adhd", settings["packages"])

    def test_every_plugin_names_a_declared_marketplace(self):
        # Pi refuses a plugin whose marketplace the file does not declare ({dangling reference}).
        pi = json.loads(self.render("home/dot_pi/agent/claude-plugins.json.tmpl"))
        undeclared = {key for key in pi["plugins"] if key.rpartition("@")[2] not in pi["marketplaces"]}
        self.assertEqual(undeclared, set())
