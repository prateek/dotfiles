import json
import tomllib

from tests.support.python import ROOT, RepoTestCase
from .plugins import package_policy

CATALOGUE = tomllib.loads((ROOT / "home/.chezmoidata/agents.toml").read_text())["agents"]
MATRIX = {
    "personal": ["claude", "codex", "omp", "pi", "gemini", "agy"],
    "homelab": ["claude", "codex", "omp", "pi", "gemini", "agy"],
    "work": ["claude", "pi"],
    "devbox": ["claude", "omp", "pi"],
    "ci": [],
}


class AgentCatalogueTests(RepoTestCase):
    def selection(self, machine, **data):
        return json.loads(self.render("home/.chezmoitemplates/agents.tmpl", machine, data=data))

    def test_every_catalogue_entry_declares_how_it_installs_and_what_it_owns(self):
        for agent, entry in CATALOGUE.items():
            with self.subTest(agent=agent):
                self.assertTrue(entry["binary"])
                if agent == "agy":
                    self.assertEqual(entry["install"], "external")
                else:
                    self.assertIn(entry["install"], ("native-hook", "mise"))
                self.assertEqual("mise" in entry, entry["install"] == "mise")
                for adapter in entry.get("adapters", []):
                    self.assertRegex(adapter, r"^(mise|brew):\S+")
                for path in entry.get("config_paths", []):
                    self.assertFalse(path.startswith(("/", "~")), path)
        # Native installs each have an apply hook that gates on the agent.
        for agent, hook in (("claude", "run_after_06-claude-native"), ("codex", "run_after_07-codex-standalone"),
                            ("cursor-agent", "run_after_07-cursor-agent")):
            with self.subTest(agent=agent):
                self.assertEqual(CATALOGUE[agent]["install"], "native-hook")
                source = (ROOT / f"home/.chezmoiscripts/{hook}.sh.tmpl").read_text()
                self.assertIn(f'has "{agent}" $f.agent_clis', source)

    def test_machine_types_select_the_agreed_agents_and_nothing_outside_the_catalogue(self):
        for machine, agents in MATRIX.items():
            with self.subTest(machine=machine):
                resolved = self.selection(machine)
                self.assertEqual(set(resolved["selected"]), set(agents))
                self.assertEqual(set(resolved["unselected"]), set(CATALOGUE) - set(agents))
                self.assertEqual(resolved["selected"].get("pi"), CATALOGUE["pi"] if "pi" in agents else None)
        host_local = self.selection("work", machines_local={"agent_clis": ["claude"]})
        self.assertEqual(set(host_local["selected"]), {"claude"})

    def test_agent_config_is_ignored_where_the_agent_is_not_selected(self):
        cases = (
            ("personal", {}, {".cursor/cli-config.json", ".agents/bin/cursor-acp"}),
            ("work", {}, {".codex", ".cursor/cli-config.json", ".agents/bin/cursor-acp"}),
            ("ci", {}, {".codex", ".cursor/cli-config.json", ".agents/bin/cursor-acp", ".pi", ".agents/bin/pi-rpc"}),
            ("work", {"machines_local": {"agent_clis": ["claude", "cursor-agent"]}},
             {".codex", ".pi", ".agents/bin/pi-rpc"}),
        )
        gated = {path for entry in CATALOGUE.values() for path in entry.get("config_paths", [])}
        for machine, data, expected in cases:
            with self.subTest(machine=machine, data=data):
                lines = set(self.render("home/.chezmoiignore", machine, data=data).decode().splitlines())
                self.assertEqual(lines & gated, expected)

    def test_plugin_hooks_reconcile_only_plugin_capable_selected_agents(self):
        hook = "home/.chezmoiscripts/run_onchange_after_36-agent-plugins.sh.tmpl"
        rendered = self.render(hook, "work", data={"machines_local": {"run_install_scripts": True}}).decode()
        self.assertIn('agents="$agents --agent claude"', rendered)
        self.assertNotIn("--agent cursor-agent", rendered)
        self.assertNotIn("--agent pi", rendered)
        rendered = self.render(hook, "work", data={"machines_local": {
            "run_install_scripts": True, "agent_clis": ["claude", "cursor-agent", "pi"]}}).decode()
        self.assertIn('agents="$agents --agent claude"', rendered)
        self.assertIn('agents="$agents --agent cursor-agent"', rendered)
        self.assertNotIn("--agent pi", rendered)
        rendered = self.render(hook, "personal", data={"machines_local": {"run_install_scripts": True}}).decode()
        for agent in ("claude", "codex", "omp"):
            self.assertIn(f'agents="$agents --agent {agent}"', rendered)
        self.assertNotIn("--agent gemini", rendered)

    def test_script_36_refreshes_pi_plugins_only_where_pi_is_selected(self):
        hook = "home/.chezmoiscripts/run_onchange_after_36-agent-plugins.sh.tmpl"
        refresh = 'run_timed "refresh pi prateek-local plugins"'
        without_pi = self.render(hook, "personal", data={"machines_local": {
            "run_install_scripts": True, "agent_clis": ["claude", "codex"]}}).decode()
        with_pi = self.render(hook, "personal", data={"machines_local": {
            "run_install_scripts": True, "agent_clis": ["claude", "pi"]}}).decode()
        self.assertNotIn(refresh, without_pi)
        self.assertIn(refresh, with_pi)

    def test_a_machine_keeps_an_off_plugin_out_of_every_client_and_drops_its_cli(self):
        def rendered(machine, **data):
            render = lambda path: self.render(path, machine, data=data).decode()
            codex = tomllib.loads(render("home/.chezmoitemplates/agent-codex-plugin-config.toml.tmpl"))["plugins"]
            pi = json.loads(render("home/dot_pi/agent/claude-plugins.json.tmpl"))["plugins"]
            return {
                "claude": json.loads(render("home/.chezmoitemplates/agent-claude-plugin-settings.json.tmpl"))["enabledPlugins"],
                "codex": {name: entry["enabled"] for name, entry in codex.items()},
                "pi": {name: entry["enabled"] for name, entry in pi.items()},
                # Script 36 passes it to the reconciler (Claude, Codex, OMP, Cursor) and to the skill library.
                "hook": render("home/.chezmoiscripts/run_onchange_after_36-agent-plugins.sh.tmpl").count("--off 'slack'"),
                "cli": "npm:agent-slack" in tomllib.loads(render("home/dot_config/mise/conf.d/clis.toml.tmpl"))["tools"],
            }

        devbox = rendered("devbox")
        self.assertIs(devbox["claude"]["slack@prateek-local"], False)
        self.assertIs(devbox["claude"]["utils-agent@prateek-local"], True)
        self.assertEqual(devbox["claude"], package_policy(off={"slack"}))
        self.assertEqual(devbox["codex"], package_policy(retired=False, off={"slack"}))
        # Pi renders its file whole and leaves the plugin (and retired installs) out; the merged configs pin it disabled.
        self.assertEqual(devbox["pi"], {name: on for name, on in package_policy(retired=False, harness="pi").items()
                                        if name != "slack@prateek-local"})
        self.assertEqual((devbox["hook"], devbox["cli"]), (2, False))
        for machine, data in (("personal", {}), ("devbox", {"machines_local": {"agent_plugins_off": []}})):
            with self.subTest(machine=machine, data=data):
                on = rendered(machine, **data)
                self.assertEqual(on["claude"], package_policy())
                self.assertEqual(on["codex"], package_policy(retired=False))
                self.assertEqual(on["pi"], package_policy(retired=False, harness="pi"))
                self.assertEqual((on["hook"], on["cli"]), (0, True))

    def test_a_machine_without_crit_also_loses_its_plan_hook(self):
        data = {"machines_local": {"agent_plugins_off": ["crit"]}}
        render = lambda path: self.render(path, "personal", data=data).decode()
        claude = json.loads(render("home/.chezmoitemplates/agent-claude-plugin-settings.json.tmpl"))["enabledPlugins"]
        self.assertEqual(claude, package_policy(off={"crit", "crit-plan-hook"}))
        self.assertIn("--off 'crit-plan-hook'", render("home/.chezmoiscripts/run_onchange_after_36-agent-plugins.sh.tmpl"))
