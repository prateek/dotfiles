import json
import re
import tomllib

from tests.support.python import ROOT, RepoTestCase, declared_os


class MachineFeaturesTests(RepoTestCase):
    template = "home/.chezmoitemplates/features.tmpl"

    def resolve(self, machine_type="personal", **data):
        return json.loads(self.render(self.template, machine_type, data=data))

    def test_machine_compositions_and_absent_identity_default(self):
        expected = {
            "ci": {
                "pin_hostname": False,
                "touchid_sudo": False,
                "groups": ["core"], "run_install_scripts": True,
                "apply_macos_defaults": True, "secrets_enabled": False,
                "private_overlay": False, "elevation": "none", "granola_mcp": False,
                "tls_inspection": False, "mcp_gateway_browser_hook": False,
                "gcloud_reauth": False, "devbox_orca_tunnel": False,
            },
            "personal": {
                "pin_hostname": True,
                "touchid_sudo": True,
                "groups": ["core", "mac-desktop", "ai-agent-apps", "developer-tools", "mac-developer-tools", "personal-apps", "forks"],
                "agent_clis": ["claude", "codex", "omp", "pi", "gemini", "agy"],
                "agent_plugins_off": [],
                "run_install_scripts": True, "apply_macos_defaults": True,
                "secrets_enabled": True, "elevation": "none",
                "private_overlay": False, "granola_mcp": True, "tls_inspection": False,
            },
            "homelab": {
                "pin_hostname": True,
                "touchid_sudo": False,
                "groups": ["core", "ai-agent-apps", "developer-tools", "mac-developer-tools", "apple-development", "homelab-overlay"],
                "agent_clis": ["claude", "codex", "omp", "pi", "gemini", "agy"],
                "runner_vm_name": "tartelet-runner", "runner_vm_count": 1,
                "runner_scope": "repo", "runner_start_on_launch": True, "granola_mcp": True,
                "tls_inspection": False,
            },
            "work": {
                "pin_hostname": False,
                "touchid_sudo": True,
                "groups": ["core", "mac-desktop", "ai-agent-apps", "developer-tools", "mac-developer-tools", "work-apps", "forks"],
                "agent_clis": ["claude", "pi"],
                "agent_plugins_off": [],
                "private_overlay": True, "elevation": "jamf-self-service", "granola_mcp": False,
                "tls_inspection": True, "mcp_gateway_browser_hook": True,
                "gcloud_reauth": True, "devbox_orca_tunnel": True,
                "slack_playbook": "agent-slack",
            },
            "devbox": {
                "groups": ["devbox"],
                "agent_clis": ["claude", "omp", "pi"],
                "agent_plugins_off": ["slack"],
                "apply_macos_defaults": False, "agent_assets_synced": True, "git_config_xdg": True,
                "private_overlay": True, "slack_playbook": "overlay",
            },
        }
        for machine, fields in expected.items():
            with self.subTest(machine=machine):
                actual = self.resolve(machine)
                self.assertEqual(actual["machine_type"], machine)
                for key, value in fields.items():
                    self.assertIs(type(actual[key]), type(value), key)
                    self.assertEqual(actual[key], value, key)
        self.assertEqual(self.resolve(None)["machine_type"], "personal")

    def test_session_archive_ownership_aliases_and_ingest_constraints(self):
        machines = tomllib.loads((ROOT / "home/.chezmoidata/machines.toml").read_text())["machines"]
        defaults, types = machines["defaults"], machines["type"]
        for key in ("agent_session_wiki", "agent_session_wiki_ingest", "agent_session_wiki_sparse"):
            self.assertIs(defaults[key], False, key)
        self.assertNotIn("agent_session_wiki", types["ci"])
        for machine in ("personal", "homelab", "work"):
            self.assertIs(types[machine].get("agent_session_wiki"), True)
            self.assertNotIn("agent_session_wiki_ingest", types[machine])
        self.assertIs(types["work"].get("agent_session_wiki_sparse"), True)
        for machine in ("personal", "homelab"):
            self.assertFalse(types[machine].get("agent_session_wiki_sparse"))
        hosts = machines.get("host", {})
        aliases = {host: cfg["wiki_host_alias"] for host, cfg in hosts.items() if "wiki_host_alias" in cfg}
        for host, alias in aliases.items():
            self.assertIsNotNone(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", alias), host)
        self.assertEqual(len(aliases), len(set(aliases.values())), "host aliases must be unique")
        ingest = [host for host, cfg in hosts.items() if cfg.get("agent_session_wiki_ingest")]
        self.assertLessEqual(len(ingest), 1, "only one host may ingest")
        for host in ingest:
            self.assertIn(host, aliases)
            self.assertFalse(hosts[host].get("agent_session_wiki_sparse"), host)

    def test_work_and_m4mini_use_sparse_archives_with_ingest_paused(self):
        personal = self.resolve("personal", chezmoi={"hostname": "prateek-personal-mbp"})
        self.assertEqual(personal["wiki_host_alias"], "personal-mbp")
        work = self.resolve("work")
        self.assertIs(work["agent_session_wiki_sparse"], True)
        self.assertIs(work["agent_session_wiki_ingest"], False)
        mini = self.resolve("homelab", chezmoi={"hostname": "m4mini"})
        self.assertIs(mini["agent_session_wiki"], True)
        self.assertIs(mini["agent_session_wiki_ingest"], False)
        self.assertIs(mini["agent_session_wiki_sparse"], True)
        self.assertEqual(mini["wiki_host_alias"], "m4mini")
        self.assertFalse(any(
            cfg.get("agent_session_wiki_ingest")
            for cfg in tomllib.loads((ROOT / "home/.chezmoidata/machines.toml").read_text())["machines"]["host"].values()
        ))

    def test_layer_precedence_and_whole_list_replacement(self):
        self.assertIs(self.resolve(machines_local={"secrets_enabled": True})["secrets_enabled"], True)
        self.assertEqual(self.resolve("work", machines_local={"elevation": "none"})["elevation"], "none")
        self.assertEqual(self.resolve("work", machines_local={"groups": ["core"]})["groups"], ["core"])
        os_layer = self.resolve(machines={"os": {"darwin": {"apply_macos_defaults": False}}})
        self.assertIs(os_layer["apply_macos_defaults"], False)
        self.assertIs(os_layer["run_install_scripts"], True)
        self.assertIs(self.resolve(machines_local={"touchid_sudo": False})["touchid_sudo"], False)

    def test_new_machine_roles_do_not_opt_into_touchid(self):
        self.assertIs(self.resolve(
            "headless", machines={"type": {"headless": {"os": "darwin", "groups": ["core"]}}},
        )["touchid_sudo"], False)
        self.assertIs(self.resolve("homelab", chezmoi={"hostname": "m4mini"})["touchid_sudo"], False)

    def refuse(self, data):
        # Pin the host to the type's OS so the check under test, not the OS check, refuses.
        if operating_system := declared_os(data["machine_type"], data):
            data = data | {"chezmoi": {"os": operating_system} | data.get("chezmoi", {})}
        return self.command([
            "chezmoi", "--source", str(ROOT), "--config", str(self.config),
            "--destination", str(self.home), "--override-data", json.dumps(data),
            "execute-template", "--file", str(ROOT / self.template),
        ], expected_status=1).stderr

    def test_unknown_type_fails_with_a_typo_diagnostic(self):
        self.assertIn(b"unknown machine type", self.refuse({"machine_type": "nope"}))

    def test_unknown_agent_cli_fails_with_a_catalogue_diagnostic(self):
        stderr = self.refuse({"machine_type": "personal", "machines_local": {"agent_clis": ["claude", "clawd"]}})
        self.assertIn(b'unknown agent "clawd" in agent_clis', stderr)
        self.assertIn(b"agents.toml", stderr)

    def test_unknown_off_plugin_fails_with_a_policy_diagnostic(self):
        stderr = self.refuse({"machine_type": "personal", "machines_local": {"agent_plugins_off": ["slak"]}})
        self.assertIn(b'unknown plugin "slak" in agent_plugins_off', stderr)
        self.assertIn(b"agent_plugins.toml", stderr)

    def test_a_type_must_declare_its_os(self):
        stderr = self.refuse({"machine_type": "headless", "machines": {"type": {"headless": {"groups": ["core"]}}}})
        self.assertIn(b'machine type "headless" must declare os', stderr)

    def test_only_the_type_layer_sets_os(self):
        host = {"chezmoi": {"hostname": "dotfiles-test-host"},
                "machines": {"host": {"dotfiles-test-host": {"os": "linux"}}}}
        for data in (host, {"machines_local": {"os": "linux"}}):
            with self.subTest(data=data):
                stderr = self.refuse({"machine_type": "personal"} | data)
                self.assertIn(b"only a [machines.type.*] layer may set os", stderr)
