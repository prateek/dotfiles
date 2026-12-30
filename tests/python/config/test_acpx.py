import json
import os
import socket
from pathlib import Path
import sys
import time

from tests.support.python import ROOT, RepoTestCase


class AcpxRoutingTests(RepoTestCase):
    def setUp(self):
        super().setUp()
        self.policy = self.home / ".config/acpx/routing.json"
        self.policy.parent.mkdir(parents=True)
        self.catalogs = self.work / "catalogs.json"
        self.snapshot = self.home / ".acpx/catalogs.json"
        self.selection = self.work / "selection.json"
        self.report = self.home / ".acpx/routing.json"
        self.config_path = self.home / ".acpx/config.json"
        self.render_policy()
        auth_dir = self.home / ".codex"
        auth_dir.mkdir()
        (auth_dir / "auth.json").write_text('{"auth_mode":"chatgpt","tokens":{"fixture":"token"}}')
        self.env["CODEX_HOME"] = str(auth_dir)

    def render_policy(self, machine="personal", agents=None, features=None):
        local = dict(features or {}) | ({"agent_clis": agents} if agents is not None else {})
        data = {"machines_local": local} if local else None
        policy = json.loads(self.render("home/dot_config/acpx/routing.json.tmpl", machine, data=data))
        policy["launcher"] = str(ROOT / "scripts/acpx/reconcile")
        self.policy.write_text(json.dumps(policy))
        return policy

    def cli(self, action, *args, expected_status=0, env=None, cwd=ROOT):
        return self.command([
            sys.executable, str(ROOT / "scripts/acpx/reconcile"), action, *args,
            "--policy", str(self.policy), "--snapshot", str(self.snapshot),
            "--config", str(self.config_path), "--report", str(self.report),
        ], expected_status=expected_status, env=env, cwd=cwd)

    def refresh(self, catalogs, *flags):
        self.catalogs.write_text(json.dumps(catalogs))
        return json.loads(self.cli("refresh", "--catalogs", str(self.catalogs), *flags).stdout)

    def decide(self, snapshot, pairs, **extra):
        families = {}
        for family, pair in pairs.items():
            row = {"reason": "Producer describes the frontier and its lower workhorse tier.",
                   "sources": ["catalog descriptions"]}
            for slot, target in zip(("current", "previous"), pair):
                if target is None:
                    row[slot] = None
                    row[slot + "_error"] = "No distinct lower capability model is available"
                else:
                    route, model = target
                    row[slot] = next(key for key, candidate in snapshot["candidates"].items()
                                     if (candidate["route"], candidate["id"], candidate["family"]) ==
                                     (route, model, family))
            families[family] = row
        decision = {"snapshot_id": snapshot["snapshot_id"], "families": families, **extra}
        self.selection.write_text(json.dumps(decision))
        return decision

    def commit(self, *flags, expected_status=0):
        return self.cli("commit", "--selection", str(self.selection), *flags, expected_status=expected_status)

    def gpt_catalog(self):
        return {"codex": {"models": [
            {"id": "gpt-6.1-sol", "description": "Latest workhorse", "default_effort": "low",
             "efforts": ["low", "medium", "high", "xhigh", "max"]},
            {"id": "gpt-6-astra", "description": "Frontier intelligence", "default_effort": "medium",
             "efforts": ["low", "medium", "high", "xhigh", "max"]},
        ]}}

    def select_gpt(self):
        snap = self.refresh(self.gpt_catalog())
        self.decide(snap, {"gpt": (("codex", "gpt-6-astra"), ("codex", "gpt-6.1-sol"))})
        self.commit()
        return json.loads(self.report.read_text())

    def test_routes_derive_from_agent_clis_without_a_second_allowlist(self):
        policy = self.render_policy(agents=["cursor-agent"])
        self.assertEqual(policy["declared"], ["cursor"])
        policy = self.render_policy("work")
        self.assertEqual(policy["declared"], ["claude-work", "pi-gateway"])
        self.assertNotIn("cursor", self.render_policy("devbox")["declared"])
        # Only devbox Pi calls Vertex directly.
        self.assertIn("pi-vertex", self.render_policy("devbox")["declared"])
        self.assertNotIn("pi-vertex", self.render_policy("devbox", features={"pi_vertex": False})["declared"])
        self.assertNotIn("pi-vertex", self.render_policy("work")["declared"])
        # Devbox Pi reaches the gateway through the provider agentd configures.
        self.assertIn("pi-agentd-gateway", self.render_policy("devbox")["declared"])
        self.assertNotIn("pi-agentd-gateway", self.render_policy("work")["declared"])
        self.assertNotIn("pi-agentd-gateway",
                         self.render_policy("devbox", features={"pi_agentd_gateway": False})["declared"])
        # The gateway route needs the provider that feature links in.
        self.assertEqual(self.render_policy("work", features={"pi_ai_gateway": False})["declared"],
                         ["claude-work"])
        for machine in ("personal", "homelab", "work", "devbox", "ci"):
            self.render_policy(machine)

    def test_antigravity_requires_a_personal_or_homelab_machine_and_selected_cli(self):
        for machine in ("personal", "homelab"):
            self.assertIn("agy", self.render_policy(machine)["declared"])
            self.assertEqual(self.render_policy(machine, agents=["gemini"])["declared"], ["gemini"])
        for machine in ("work", "devbox", "ci"):
            self.assertNotIn("agy", self.render_policy(machine, agents=["agy"])["declared"])

    def test_agent_selects_capability_independent_of_generation_and_suffix_only_changes_thinking(self):
        report = self.select_gpt()["shortcuts"]
        for alias, model, effort, effective in (
            ("agpt", "gpt-6-astra", "default", "medium"),
            ("agptx", "gpt-6-astra", "high", "high"),
            ("agptxx", "gpt-6-astra", "xhigh", "xhigh"),
            ("pgpt", "gpt-6.1-sol", "default", "low"),
            ("pgptx", "gpt-6.1-sol", "medium", "medium"),
            ("agptw", "gpt-6.1-sol", "default", "low"),
        ):
            selected = report[alias]
            self.assertEqual((selected["model"], selected["effort"], selected["effective_effort"]),
                             (model, effort, effective))
            config = json.loads(next(arg.split("=", 1)[1] for arg in selected["argv"]
                                     if arg.startswith("CODEX_CONFIG=")))
            self.assertEqual(config["model"], model)
            self.assertEqual(config["model_provider"], "openai")
            self.assertEqual(config["service_tier"], "default")
            if effort == "default":
                self.assertEqual(config["model_reasoning_effort"], effective)
            else:
                self.assertEqual(config["model_reasoning_effort"], effort)

    def test_new_model_names_need_no_policy_edit_and_catalog_refresh_does_not_choose(self):
        snap = self.refresh({"codex": {"models": [
            {"id": "gpt-9-newtier", "efforts": [], "description": "New frontier"},
        ]}})
        self.assertFalse(self.report.exists())
        self.decide(snap, {"gpt": (("codex", "gpt-9-newtier"), None)})
        self.commit()
        self.assertEqual(json.loads(self.cli("show", "agpt").stdout)["model"], "gpt-9-newtier")
        self.assertIn(b"No distinct lower", self.cli("show", "pgpt", expected_status=2).stderr)
        self.assertIn(b"unknown shortcut", self.cli("show", "agptxxxx", expected_status=2).stderr)

    def test_default_unknown_and_excessive_steps_fail_without_changing_model(self):
        snap = self.refresh({"codex": {"models": [{"id": "gpt-6-astra", "efforts": ["medium", "high"]}]}})
        decision = self.decide(snap, {"gpt": (("codex", "gpt-6-astra"), None)})
        self.commit()
        self.assertIn(b"default thinking level is unknown", self.cli("show", "agptx", expected_status=2).stderr)
        decision["families"]["gpt"]["current_default_effort"] = "medium"
        self.selection.write_text(json.dumps(decision))
        self.commit()
        self.assertEqual(json.loads(self.cli("show", "agptx").stdout)["effort"], "high")
        self.assertIn(b"exceeds supported maximum", self.cli("show", "agptxx", expected_status=2).stderr)

    def test_paid_and_undeclared_candidates_are_excluded_unless_explicitly_enabled(self):
        catalogs = self.gpt_catalog() | {
            "openai": {"models": [
                {"id": "gpt-10-astra", "provider": "openai", "efforts": []},
                {"id": "gpt-6-sol", "provider": "openai-codex", "efforts": []},
            ]},
            "openrouter": {"models": [{"id": "openai/gpt-10-astra", "provider": "openrouter", "efforts": []}]},
            "cursor": {"models": [{"id": "gpt-20-astra", "efforts": []}]},
            "local": {"models": [{"id": "qwen3", "provider": "ollama", "efforts": []}]},
        }
        snap = self.refresh(catalogs)
        ids = {row["id"] for row in snap["candidates"].values()}
        self.assertEqual(ids, {"gpt-6-astra", "gpt-6.1-sol", "gpt-6-sol"})
        snap = self.refresh(catalogs, "--allow-paid")
        self.decide(snap, {"gpt": (("openrouter", "openai/gpt-10-astra"), ("codex", "gpt-6-astra"))})
        self.assertIn(b"access mode", self.commit(expected_status=2).stderr)
        self.commit("--allow-paid")
        self.assertIn(b"paid API candidates", self.cli("show", "agpt", expected_status=2).stderr)
        chosen = json.loads(self.cli("show", "agpt", "--allow-paid").stdout)
        self.assertIn("--allow-paid", chosen["acpx_agent"])
        self.assertEqual(chosen["argv"], ["omp", "acp", "--provider", "openrouter", "--model", "openai/gpt-10-astra"])

    def test_invalid_provider_rejected_and_local_family_is_preserved(self):
        self.catalogs.write_text(json.dumps({"openrouter": {"models": [
            {"id": "gpt-6-astra", "provider": "untrusted", "efforts": []},
        ]}}))
        self.assertIn(b"undeclared provider", self.cli("refresh", "--catalogs", str(self.catalogs), expected_status=2).stderr)
        snap = self.refresh({"local": {"models": [
            {"id": "gpt-6-astra", "provider": "ollama", "efforts": []},
            {"id": "qwen3", "provider": "ollama", "efforts": []},
        ]}})
        self.assertEqual([m["id"] for m in snap["candidates"].values()], ["gpt-6-astra"])

    def test_work_defaults_and_claude_alias_pinning_with_cursor_plugin_roots(self):
        self.render_policy("work", agents=["claude", "cursor-agent"])
        plugins = self.home / ".agents/plugins"
        plugins.mkdir(parents=True)
        snap = self.refresh({
            "claude-work": {"models": [{"id": "claude-fable-5-1@20260923", "efforts": ["medium", "high"]}]},
            "cursor": {"models": [{"id": "gpt-5.6-sol", "efforts": ["low", "high"],
                                    "default_effort": "low", "default_variant": "gpt-5.6-sol",
                                    "variants": {"high": "gpt-5.6-sol-high"}}]},
        })
        self.decide(snap, {"fable": (("claude-work", "claude-fable-5-1@20260923"), None),
                           "gpt": (("cursor", "gpt-5.6-sol"), None)})
        self.commit()
        report = json.loads(self.report.read_text())["shortcuts"]
        argv = report["afable"]["argv"]
        self.assertEqual([arg for arg in argv if "CLAUDE_CODE_USE_VERTEX" in arg], [])
        self.assertIn("ANTHROPIC_DEFAULT_FABLE_MODEL=claude-fable-5-1@20260923", argv)
        self.assertIn("CLAUDE_CODE_DISABLE_FAST_MODE=1", argv)
        self.assertNotIn("CLAUDE_CODE_EFFORT_LEVEL=medium", argv)
        self.assertIn("CLAUDE_CODE_EFFORT_LEVEL", argv)
        self.assertEqual(report["agpt"]["argv"], [
            "env", f"CURSOR_CONFIG_DIR={self.env['XDG_STATE_HOME']}/dotfiles/acpx/cursor/cursor",
            str(ROOT / "scripts/acpx/cursor-acp"), "cursor-agent", "--model", "gpt-5.6-sol", "--add-dir", str(plugins), "acp",
        ])
        argv = report["agptx"]["argv"]
        self.assertEqual(argv[argv.index("--model") + 1], "gpt-5.6-sol-high")
        plugins.rmdir()
        self.commit()
        self.assertNotIn("--add-dir", json.loads(self.report.read_text())["shortcuts"]["agpt"]["argv"])

    def test_native_only_pi_choices_are_reported_but_cannot_be_executed_as_acp(self):
        self.render_policy(agents=["pi"])
        snap = self.refresh({"pi": {"models": [
            {"id": "gpt-6-astra", "provider": "openai-codex", "access": "included",
             "default_effort": "medium", "efforts": ["medium", "high"]},
            {"id": "gpt-7-astra", "provider": "openrouter", "access": "paid", "efforts": []},
        ]}})
        self.assertEqual(len(snap["candidates"]), 1)
        self.decide(snap, {"gpt": (("pi", "gpt-6-astra"), None)})
        self.commit()
        chosen = json.loads(self.cli("show", "agpt").stdout)
        self.assertTrue(chosen["native_only"])
        self.assertIsNone(chosen["argv"])
        self.assertIn(b"native delegation only", self.cli("run", "agpt", expected_status=2).stderr)

    def test_work_pi_route_counts_the_gateway_as_employer_access_and_launches_through_the_adapter(self):
        self.render_policy("work")
        rows = [{"id": "gemini-4-neon", "provider": "aigw-gpt", "access": "paid",
                 "default_effort": "medium", "efforts": ["low", "medium", "high", "xhigh"]}]
        lookalikes = [{"id": name, "provider": "aigw-gpt", "efforts": []}
                      for name in ("gemini-4-neonatal", "gemini-4-neon-preview")]
        snap = self.refresh({"pi-gateway": {"models": rows + lookalikes}})
        self.assertEqual({row["id"] for row in snap["candidates"].values() if row["family"] == "neon"},
                         {"gemini-4-neon", "gemini-4-neon-preview"})
        gpt = {"id": "gpt-6.1-sol", "provider": "aigw-gpt", "access": "paid",
               "default_effort": "medium", "efforts": ["low", "medium", "high"]}
        snap = self.refresh({"pi-gateway": {"models": rows + [gpt]}})
        self.assertEqual({(row["family"], row["access"]) for row in snap["candidates"].values()},
                         {("gemini", "included"), ("neon", "included"), ("gpt", "included")})
        self.decide(snap, {"gemini": (("pi-gateway", "gemini-4-neon"), None),
                           "neon": (("pi-gateway", "gemini-4-neon"), None),
                           "gpt": (("pi-gateway", "gpt-6.1-sol"), None)})
        self.commit()
        chosen = json.loads(self.cli("show", "aneonx").stdout)
        self.assertEqual((chosen["model"], chosen["effective_effort"], chosen["native_only"]),
                         ("gemini-4-neon", "high", False))
        self.assertEqual(chosen["argv"], [
            "env", "-u", "ACPX_PI_THINKING",
            "ACPX_PI_MODEL=gemini-4-neon", "ACPX_PI_PROVIDER=aigw-gpt",
            "ACPX_PI_THINKING=high", f"PI_ACP_PI_COMMAND={ROOT / 'scripts/acpx/pi-rpc'}", "PI_TELEMETRY=0", "pi-acp",
        ])
        chosen = json.loads(self.cli("show", "agpt").stdout)
        self.assertEqual((chosen["route"], chosen["model"]), ("pi-gateway", "gpt-6.1-sol"))
        self.assertIn("ACPX_PI_PROVIDER=aigw-gpt", chosen["argv"])
        self.assertEqual(json.loads(self.cli("show", "agemini").stdout)["effective_effort"], "medium")
        self.assertIn(b"exceeds supported maximum", self.cli("show", "aneonxxx", expected_status=2).stderr)
        self.render_policy(agents=["pi"])
        self.catalogs.write_text(json.dumps({"pi": {"models": rows}}))
        result = self.cli("refresh", "--catalogs", str(self.catalogs), expected_status=2)
        self.assertEqual(json.loads(result.stdout)["candidates"], {})

    def test_devbox_pi_route_counts_vertex_gemini_as_employer_access_and_launches_through_the_adapter(self):
        self.render_policy("devbox", agents=["pi"])
        efforts = {"default_effort": "medium", "efforts": ["low", "medium", "high", "xhigh"]}
        rows = [{"id": name, "provider": "google-vertex", "access": "paid", **efforts}
                for name in ("gemini-4-neon", "gemini-4-argon")]
        snap = self.refresh({"pi-vertex": {"models": rows}})
        self.assertEqual({(row["id"], row["family"], row["access"]) for row in snap["candidates"].values()
                          if row["route"] == "pi-vertex"},
                         {("gemini-4-neon", "gemini", "included"), ("gemini-4-neon", "neon", "included"),
                          ("gemini-4-argon", "gemini", "included"), ("gemini-4-argon", "argon", "included")})
        self.decide(snap, {"neon": (("pi-vertex", "gemini-4-neon"), None),
                           "argon": (("pi-vertex", "gemini-4-argon"), None)})
        self.commit()
        chosen = json.loads(self.cli("show", "aneon").stdout)
        self.assertEqual((chosen["route"], chosen["model"], chosen["native_only"]),
                         ("pi-vertex", "gemini-4-neon", False))
        self.assertEqual(chosen["argv"], [
            "env", "-u", "ACPX_PI_THINKING", "-u", "GOOGLE_CLOUD_API_KEY",
            "ACPX_PI_MODEL=gemini-4-neon", "ACPX_PI_PROVIDER=google-vertex",
            "ACPX_PI_THINKING=medium", f"PI_ACP_PI_COMMAND={ROOT / 'scripts/acpx/pi-rpc'}", "PI_TELEMETRY=0", "pi-acp",
        ])
        # Pi would answer a missing setting with a hint to log in; launch names what is missing.
        env = self.fake_binary("pi-acp", "print('launched')\n")
        credentials = self.work / "adc.json"
        credentials.write_text("{}")
        ready = {"GOOGLE_CLOUD_PROJECT": "project", "GOOGLE_CLOUD_LOCATION": "global",
                 "GOOGLE_APPLICATION_CREDENTIALS": str(credentials)}
        self.assertEqual(self.cli("run", "aneon", env=env | ready).stdout, b"launched\n")
        for name in ready:
            with self.subTest(missing=name):
                lacking = env | ready | {name: ""}
                if name == "GOOGLE_APPLICATION_CREDENTIALS":
                    lacking[name] = str(self.work / "missing.json")
                result = self.cli("run", "aneon", env=lacking, expected_status=2)
                self.assertIn(b"Vertex AI needs", result.stderr)
                self.assertIn(b"workstation.env", result.stderr)
                self.assertEqual(result.stdout, b"")

    def test_unranked_gemini_family_leaves_per_model_shortcuts_working_until_a_sourced_pick(self):
        # The gateway catalog names Gemini models without capability metadata.
        self.render_policy("work")
        names = ("gemini-4-argon", "gemini-4-carbon", "gemini-4-hydrogen", "gemini-4-neon", "gemini-3.8-flash")
        snap = self.refresh({"pi-gateway": {"models": [
            {"id": name, "provider": "aigw-gpt", "default_effort": "medium",
             "efforts": ["low", "medium", "high"]} for name in names]}})
        per_model = {family: (("pi-gateway", f"gemini-4-{family}"), None)
                     for family in ("argon", "carbon", "hydrogen", "neon")}
        decision = self.decide(snap, per_model | {"gemini": (None, None)})
        decision["families"]["gemini"]["current_error"] = "Capability ordering not established"
        self.selection.write_text(json.dumps(decision))
        self.commit()
        self.assertIn(b"Capability ordering not established", self.cli("show", "agemini", expected_status=2).stderr)
        self.assertEqual(json.loads(self.cli("show", "acarbon").stdout)["model"], "gemini-4-carbon")
        decision = self.decide(snap, per_model | {"gemini": (("pi-gateway", "gemini-4-carbon"),
                                                              ("pi-gateway", "gemini-4-neon"))})
        decision["families"]["gemini"]["sources"] = ["https://aistudio.google.com/docs/models"]
        self.selection.write_text(json.dumps(decision))
        self.commit()
        report = json.loads(self.report.read_text())["shortcuts"]
        self.assertEqual({alias: report[alias]["model"] for alias in ("agemini", "pgemini", "acarbon", "aneon")},
                         {"agemini": "gemini-4-carbon", "pgemini": "gemini-4-neon",
                          "acarbon": "gemini-4-carbon", "aneon": "gemini-4-neon"})
        self.assertEqual(report["agemini"]["argv"], report["acarbon"]["argv"])
        self.assertEqual(report["ageminix"]["effective_effort"], "high")

    def test_pi_shim_pins_the_selection_last_and_keeps_it_out_of_pi_environment(self):
        # A session this route launched carries the selection in its environment.
        for name in ("ACPX_PI_PROVIDER", "ACPX_PI_MODEL", "ACPX_PI_THINKING", "PI_ACP_PI_COMMAND"):
            self.env.pop(name, None)
        env = self.fake_binary("pi", """import os, sys
print(' '.join(sys.argv[1:]))
print(sorted(key for key in os.environ if key.startswith('ACPX_PI_') or key == 'PI_ACP_PI_COMMAND'))
""")
        shim = str(ROOT / "scripts/acpx/pi-rpc")
        selected = {"ACPX_PI_PROVIDER": "aigw-gpt", "ACPX_PI_MODEL": "gemini-4-neon", "PI_ACP_PI_COMMAND": shim}
        result = self.command([shim, "--mode", "rpc", "--model", "other"], env=env | selected | {"ACPX_PI_THINKING": "high"})
        self.assertEqual(result.stdout, b"--mode rpc --model other --provider aigw-gpt --model gemini-4-neon"
                                        b" --thinking high\n[]\n")
        result = self.command([shim, "--mode", "rpc"], env=env | selected)
        self.assertEqual(result.stdout, b"--mode rpc --provider aigw-gpt --model gemini-4-neon\n[]\n")
        result = self.command([shim, "--mode", "rpc"], env=env, expected_status=2)
        self.assertIn(b"pi-rpc: ACPX_PI_PROVIDER and ACPX_PI_MODEL are required", result.stderr)
        self.assertEqual(result.stdout, b"")

    def test_pi_gateway_launch_requires_a_reachable_gateway_and_a_token(self):
        self.render_policy("work")
        snap = self.refresh({"pi-gateway": {"models": [
            {"id": "gemini-4-neon", "provider": "aigw-gpt", "default_effort": "medium", "efforts": ["medium", "high"]}]}})
        self.decide(snap, {"neon": (("pi-gateway", "gemini-4-neon"), None)})
        self.commit()
        env = self.fake_binary("pi-acp", "print('launched')\n")
        models = self.home / ".pi/agent/models.json"
        models.parent.mkdir(parents=True)
        listener = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(listener.close)
        port = listener.getsockname()[1]

        def provider(api_key, port=port):
            models.write_text(json.dumps({"providers": {"aigw-gpt": {
                "baseUrl": f"https://127.0.0.1:{port}/v1", "apiKey": api_key}}}))

        result = self.cli("run", "aneon", env=env, expected_status=2)
        self.assertIn(b"cannot read Pi's gateway providers", result.stderr)
        provider("!printf secret-gateway-token")
        result = self.cli("run", "aneon", env=env)
        self.assertEqual(result.stdout, b"launched\n")
        self.assertNotIn(b"secret-gateway-token", result.stderr)
        provider("!echo 'AI Gateway login needed. Run in a terminal: aigw-token --setup' >&2; exit 1")
        result = self.cli("run", "aneon", env=env, expected_status=2)
        self.assertIn(b"gateway token command failed: AI Gateway login needed", result.stderr)
        self.assertEqual(result.stdout, b"")
        closed = socket.create_server(("127.0.0.1", 0))
        closed_port = closed.getsockname()[1]
        closed.close()
        provider("!printf secret-gateway-token", port=closed_port)
        result = self.cli("run", "aneon", env=env, expected_status=2)
        self.assertIn(b"AI gateway 127.0.0.1 is unreachable", result.stderr)
        self.assertIn(b"corporate network", result.stderr)
        self.assertEqual(result.stdout, b"")

    def test_devbox_gateway_launch_checks_the_provider_agentd_links(self):
        self.render_policy("devbox")
        snap = self.refresh({"pi-agentd-gateway": {"models": [
            {"id": "gpt-6.2-astra", "provider": "aigw", "default_effort": "medium",
             "efforts": ["low", "medium", "high", "xhigh"]}]}})
        self.assertEqual({row["access"] for row in snap["candidates"].values()}, {"included"})
        self.decide(snap, {"gpt": (("pi-agentd-gateway", "gpt-6.2-astra"), None)})
        self.commit()
        selected = json.loads(self.cli("show", "agptx").stdout)
        self.assertIn("ACPX_PI_PROVIDER=aigw", selected["argv"])
        env = self.fake_binary("pi-acp", "print('launched')\n")
        models = self.home / ".pi/agent/models.json"
        models.parent.mkdir(parents=True)
        result = self.cli("run", "agptx", env=env, expected_status=2)
        self.assertIn(b"pi_agentd_gateway", result.stderr)
        listener = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(listener.close)
        models.write_text(json.dumps({"providers": {"aigw": {
            "baseUrl": f"https://127.0.0.1:{listener.getsockname()[1]}/v1",
            "apiKey": "!printf secret-gateway-token"}}}))
        result = self.cli("run", "agptx", env=env)
        self.assertEqual(result.stdout, b"launched\n")
        self.assertNotIn(b"secret-gateway-token", result.stderr)

    def test_family_without_a_previous_shortcut_needs_only_a_current_choice(self):
        self.render_policy("work")
        snap = self.refresh({"pi-gateway": {"models": [
            {"id": "gemini-4-neon", "provider": "aigw-gpt", "default_effort": "medium", "efforts": ["medium", "high"]}]}})
        keys = {row["family"]: key for key, row in snap["candidates"].items()}
        choice = {"reason": "The only model of that name.", "sources": ["catalog descriptions"]}
        self.selection.write_text(json.dumps({"snapshot_id": snap["snapshot_id"],
                                              "families": {"neon": choice | {"current": keys["neon"]}}}))
        self.commit()
        self.assertEqual(json.loads(self.cli("show", "aneon").stdout)["model"], "gemini-4-neon")
        self.selection.write_text(json.dumps({"snapshot_id": snap["snapshot_id"],
                                              "families": {"gemini": choice | {"current": keys["gemini"]}}}))
        result = self.commit(expected_status=2)
        self.assertIn(b"gemini/previous: provide a candidate or an explicit error", result.stderr)

    def test_pi_choice_can_use_same_model_thinking_on_an_included_external_harness(self):
        catalogs = self.gpt_catalog() | {"pi": {"models": [
            {"id": "gpt-6-astra", "provider": "openai-codex", "access": "included",
             "default_effort": "high", "efforts": ["medium", "high", "xhigh"]},
        ]}}
        snap = self.refresh(catalogs)
        self.decide(snap, {"gpt": (("pi", "gpt-6-astra"), ("codex", "gpt-6.1-sol"))})
        self.commit()
        chosen = json.loads(self.cli("show", "agpt").stdout)
        self.assertEqual(chosen["route"], "pi")
        self.assertEqual(chosen["external_route"], "codex")
        self.assertEqual(chosen["effective_effort"], "high")
        self.assertFalse(chosen["native_only"])
        config = json.loads(next(arg.split("=", 1)[1] for arg in chosen["argv"] if arg.startswith("CODEX_CONFIG=")))
        self.assertEqual(config["model_reasoning_effort"], "high")

    def test_selections_require_snapshot_membership_family_evidence_and_distinct_models(self):
        snap = self.refresh(self.gpt_catalog())
        original = self.decide(snap, {"gpt": (("codex", "gpt-6-astra"), ("codex", "gpt-6.1-sol"))})
        for field, value, error in (
            ("current", "invented", "not an eligible catalog candidate"),
            ("previous", original["families"]["gpt"]["current"], "different models"),
            ("sources", [], "evidence sources"),
            ("current_default_effort", "low", "contradicts catalog"),
        ):
            with self.subTest(field=field):
                decision = json.loads(json.dumps(original))
                decision["families"]["gpt"][field] = value
                self.selection.write_text(json.dumps(decision))
                self.assertIn(error.encode(), self.commit(expected_status=2).stderr)
                self.assertFalse(self.report.exists())
        original["snapshot_id"] = "another-refresh"
        self.selection.write_text(json.dumps(original))
        self.assertIn(b"does not match", self.commit(expected_status=2).stderr)

    def test_snapshot_tampering_and_changed_machine_configuration_invalidate_selection(self):
        snap = self.refresh(self.gpt_catalog())
        self.decide(snap, {"gpt": (("codex", "gpt-6-astra"), None)})
        corrupt = json.loads(self.snapshot.read_text())
        corrupt["created_at"] += 1
        self.snapshot.write_text(json.dumps(corrupt))
        self.assertIn(b"digest mismatch", self.commit(expected_status=2).stderr)
        self.snapshot.write_text(json.dumps(snap))
        self.commit()
        policy = json.loads(self.policy.read_text())
        policy["machine"] = "another-machine"
        self.policy.write_text(json.dumps(policy))
        self.assertIn(b"configuration changed", self.cli("show", "agpt", expected_status=2).stderr)
        self.assertIn(b"different machine", self.commit(expected_status=2).stderr)

    def test_cache_ttl_stale_grace_and_refresh_failure_preserve_last_success(self):
        self.select_gpt()
        self.assertIn(b"access mode", self.cli("show", "agpt", "--allow-paid", expected_status=2).stderr)
        original = self.report.read_text()
        self.catalogs.write_text(json.dumps({"codex": {"error": "temporary failure"}}))
        self.cli("refresh", "--catalogs", str(self.catalogs), expected_status=2)
        self.assertEqual(self.report.read_text(), original)
        report = json.loads(original)
        report["selected_at"] = time.time() - 90000
        self.report.write_text(json.dumps(report))
        self.assertIn(b"cache expired", self.cli("show", "agpt", expected_status=2).stderr)
        result = self.cli("show", "agpt", "--allow-stale")
        self.assertTrue(json.loads(result.stdout)["stale"])
        self.assertIn(b"25 hours old", result.stderr)
        report["selected_at"] = time.time() - 604801
        self.report.write_text(json.dumps(report))
        self.cli("show", "agpt", "--allow-stale", expected_status=2)

    def test_setup_preserves_custom_state_is_idempotent_migrates_ownership_and_retires_aliases(self):
        self.config_path.parent.mkdir()
        original = {"format": "json", "auth": {"fixture": "secret"},
                    "agents": {"custom": {"argv": ["custom"]}, "pgpt": {"argv": ["old"]}}}
        self.config_path.write_text(json.dumps(original))
        self.report.write_text(json.dumps({"version": 1, "managed_aliases": ["pgpt"]}))
        self.cli("setup")
        applied = json.loads(self.config_path.read_text())
        self.assertEqual(applied["format"], "json")
        self.assertEqual(applied["auth"], original["auth"])
        self.assertEqual(applied["agents"]["custom"], original["agents"]["custom"])
        self.assertEqual(applied["agents"]["agpt"]["argv"], [str(ROOT / "scripts/acpx/reconcile"), "run", "agpt"])
        before = self.config_path.stat().st_mtime_ns
        self.cli("setup")
        self.assertEqual(self.config_path.stat().st_mtime_ns, before)
        self.assertEqual(self.config_path.stat().st_mode & 0o777, 0o600)
        self.render_policy("ci")
        self.cli("setup")
        self.assertEqual(json.loads(self.config_path.read_text())["agents"], {"custom": original["agents"]["custom"]})

    def test_setup_collision_and_malformed_config_leave_files_untouched(self):
        self.config_path.parent.mkdir()
        original = '{"agents":{"pgpt":{"argv":["custom"]}}}'
        self.config_path.write_text(original)
        self.assertIn(b"conflicts with unmanaged", self.cli("setup", expected_status=2).stderr)
        self.assertEqual(self.config_path.read_text(), original)
        self.assertFalse(self.report.exists())
        self.config_path.write_text("bad json")
        self.cli("setup", expected_status=2)
        self.assertEqual(self.config_path.read_text(), "bad json")

    def test_commit_preserves_legacy_ownership_before_first_setup(self):
        self.config_path.parent.mkdir()
        self.config_path.write_text(json.dumps({"agents": {"pgpt": {"argv": ["old"]}}}))
        self.report.write_text(json.dumps({"version": 1, "managed_aliases": ["pgpt"]}))
        self.select_gpt()
        self.cli("setup")
        self.assertEqual(json.loads(self.config_path.read_text())["agents"]["pgpt"]["argv"][-2:], ["run", "pgpt"])

    def test_setup_and_commit_refuse_symlinks(self):
        target = self.work / "original.json"
        target.write_text('{"agents":{}}')
        self.config_path.parent.mkdir()
        self.config_path.symlink_to(target)
        self.assertIn(b"refusing to replace symlink", self.cli("setup", expected_status=2).stderr)
        self.assertEqual(target.read_text(), '{"agents":{}}')
        self.config_path.unlink()
        snap = self.refresh(self.gpt_catalog())
        self.decide(snap, {"gpt": (("codex", "gpt-6-astra"), None)})
        self.report.symlink_to(target)
        self.assertIn(b"refusing to replace symlink", self.commit(expected_status=2).stderr)
        self.assertEqual(target.read_text(), '{"agents":{}}')

    def fake_binary(self, name, body):
        directory = self.work / "bin"
        directory.mkdir(exist_ok=True)
        binary = directory / name
        binary.write_text(f"#!{sys.executable}\n" + body)
        binary.chmod(0o700)
        return {"PATH": str(directory) + os.pathsep + self.env["PATH"]}

    def test_guarded_execution_uses_selected_model_and_rejects_expired_cache_before_launch(self):
        self.select_gpt()
        env = self.fake_binary("codex-acp", "import os\nprint(os.environ['CODEX_CONFIG'])\n")
        result = self.cli("run", "agptx", env=env)
        self.assertEqual(json.loads(result.stdout)["model_reasoning_effort"], "high")
        report = json.loads(self.report.read_text())
        report["selected_at"] = time.time() - 90000
        self.report.write_text(json.dumps(report))
        result = self.cli("run", "agptx", env=env, expected_status=2)
        self.assertIn(b"cache expired", result.stderr)
        self.assertEqual(result.stdout, b"")

    def test_changed_codex_auth_cannot_turn_a_cached_subscription_into_api_usage(self):
        self.select_gpt()
        (self.home / ".codex/auth.json").write_text('{"auth_mode":"apikey","OPENAI_API_KEY":"fixture"}')
        env = self.fake_binary("codex-acp", "raise RuntimeError('Must not launch this adapter')\n")
        result = self.cli("run", "agpt", env=env, expected_status=2)
        self.assertIn(b"access source changed", result.stderr)
        self.assertEqual(result.stdout, b"")

    def test_guarded_command_rejects_a_model_selection_changed_after_inspection(self):
        self.select_gpt()
        inspected = json.loads(self.cli("show", "agpt").stdout)
        catalogs = self.gpt_catalog()
        catalogs["codex"]["models"].append({"id": "gpt-9-frontier", "description": "New frontier",
                                           "default_effort": "medium", "efforts": ["medium", "high"]})
        snap = self.refresh(catalogs)
        self.decide(snap, {"gpt": (("codex", "gpt-9-frontier"), ("codex", "gpt-6-astra"))})
        self.commit()
        result = self.command([sys.executable, *inspected["guard_argv"]], expected_status=2)
        self.assertIn(b"selection changed after inspection", result.stderr)
        self.assertEqual(result.stdout, b"")

    def test_cursor_missing_requested_variant_does_not_lower_effort(self):
        self.render_policy(agents=["cursor-agent"])
        snap = self.refresh({"cursor": {"models": [{"id": "gpt-5.6-sol", "default_effort": "low",
            "efforts": ["low", "high"], "variants": {"low": "gpt-5.6-sol-low"}}]}})
        self.decide(snap, {"gpt": (("cursor", "gpt-5.6-sol"), None)})
        self.commit()
        self.assertIn(b"no advertised default or effort variant", self.cli("show", "agptx", expected_status=2).stderr)

    def test_cursor_shim_marks_the_parameterized_picker_syncs_settings_and_propagates_exit(self):
        env = self.fake_binary("cursor-agent", '''import json, os, sys
assert sys.argv[1:] == ['--model', 'gpt-5.6-sol-high', 'acp']
with open(os.environ['CALLS'], 'a') as calls:
    for line in sys.stdin:
        calls.write(line)
        request = json.loads(line)
        print(json.dumps({'jsonrpc': '2.0', 'id': request['id'], 'result': {}}), flush=True)
sys.exit(3)
''')
        source = Path(self.env["XDG_CONFIG_HOME"]) / "cursor"
        source.mkdir()
        (source / "cli-config.json").write_text(json.dumps(
            {"permissions": {"allow": ["Shell(git)"]}, "model": {"modelId": "gpt-5.6-sol"}}))
        (source / "acp-config.json").write_text('{"selectedModelVariantId": "gpt-5.6-sol[reasoning=medium]"}')
        isolated = Path(self.env["XDG_STATE_HOME"]) / "dotfiles/acpx/cursor/cursor"
        calls = self.work / "calls"
        initialize = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                      "params": {"protocolVersion": 1, "clientCapabilities": {"fs": {"readTextFile": True}}}}
        null_params = '{"jsonrpc":"2.0","id":2,"method":"initialize","params":null}\n'
        session = '{"jsonrpc":"2.0","id":3,"method":"session/new","params":{"cwd":"/tmp"}}\n'
        raw = (json.dumps(initialize) + "\n" + null_params + session).encode()
        shim = str(ROOT / "scripts/acpx/cursor-acp")
        argv = [sys.executable, shim, "cursor-agent", "--model", "gpt-5.6-sol-high", "acp"]
        run_env = env | {"CALLS": str(calls), "CURSOR_CONFIG_DIR": str(isolated)}
        result = self.command(argv, raw, expected_status=3, env=run_env)
        first, second, third = calls.read_text().splitlines()
        sent = json.loads(first)
        self.assertTrue(sent["params"]["clientCapabilities"]["_meta"]["parameterizedModelPicker"])
        self.assertEqual(sent["params"]["clientCapabilities"]["fs"], {"readTextFile": True})
        self.assertEqual(second + "\n", null_params)
        self.assertEqual(third + "\n", session)
        self.assertEqual(result.stdout.decode().count('"result"'), 3)
        self.assertEqual(json.loads((isolated / "cli-config.json").read_text()), {"permissions": {"allow": ["Shell(git)"]}})
        self.assertFalse((isolated / "acp-config.json").exists())
        # Cursor owns the model keys it rewrites per run; every other setting follows the user's file.
        (isolated / "cli-config.json").write_text(json.dumps(
            {"model": {"modelId": "claude-opus-5-5"}, "permissions": {"allow": ["Shell(git)"]}}))
        (source / "cli-config.json").write_text(json.dumps({
            "permissions": {"allow": ["Shell(git)", "Shell(gh)"]}, "network": {"useHttp1ForAgent": True},
            "model": {"modelId": "gpt-5.6-sol"}}))
        calls.unlink()
        self.command(argv, raw, expected_status=3, env=run_env)
        self.assertEqual(json.loads((isolated / "cli-config.json").read_text()), {
            "model": {"modelId": "claude-opus-5-5"},
            "permissions": {"allow": ["Shell(git)", "Shell(gh)"]},
            "network": {"useHttp1ForAgent": True},
        })
        missing = self.command([sys.executable, shim, "absent-cursor-agent", "acp"], raw, expected_status=1, env=run_env)
        self.assertIn(b"cursor-acp: absent-cursor-agent: No such file or directory", missing.stderr)

    def test_show_and_run_reject_a_selection_made_under_an_older_launch_contract(self):
        self.select_gpt()
        self.cli("show", "agpt")
        report = json.loads(self.report.read_text())
        del report["launch_version"]
        self.report.write_text(json.dumps(report))
        for action in ("show", "run"):
            self.assertIn(b"launch contract changed", self.cli(action, "agpt", expected_status=2).stderr)

    def test_discovery_retains_codex_descriptions_defaults_and_never_sends_prompt(self):
        self.render_policy(agents=["codex"])
        account = self.home / "codex-active-account"
        account.mkdir()
        (account / "auth.json").write_text((self.home / ".codex/auth.json").read_text())
        self.env["CODEX_HOME"] = str(account)
        (self.home / ".codex/models_cache.json").write_text(json.dumps({"models": [
            {"slug": "gpt-6-astra", "description": "Other account", "default_reasoning_level": "high"},
        ]}))
        cache = account / "models_cache.json"
        cache.write_text(json.dumps({"models": [{"slug": "gpt-6-astra", "description": "Frontier intelligence",
                                                "default_reasoning_level": "medium", "priority": 2}]}))
        env = self.fake_binary("codex-acp", '''import json, os, sys
assert json.loads(os.environ['CODEX_CONFIG']) == {'model_provider':'openai','service_tier':'default'}
for line in sys.stdin:
    request = json.loads(line)
    assert request['method'] in ('initialize', 'session/new')
    result = {} if request['method'] == 'initialize' else {'models': {'availableModels': [
        {'modelId': 'gpt-6-astra[medium]', 'description': 'Frontier'},
        {'modelId': 'gpt-6-astra[high]', 'description': 'Frontier'},
        {'modelId': 'gpt-9-configured', 'description': 'Unadvertised configured default'},
    ]}}
    print(json.dumps({'jsonrpc': '2.0', 'id': request['id'], 'result': result}), flush=True)
''')
        result = self.cli("refresh", env=env | {"CODEX_CONFIG": "inherited bad config"})
        rows = list(json.loads(result.stdout)["candidates"].values())
        self.assertEqual(len(rows), 1)
        candidate = rows[0]
        self.assertEqual((candidate["description"], candidate["default_effort"], candidate["efforts"]),
                         ("Frontier intelligence", "medium", ["medium", "high"]))

    def test_cursor_discovery_keeps_default_variants_descriptions_and_excludes_fast(self):
        self.render_policy(agents=["cursor-agent"])
        env = self.fake_binary("cursor-agent", '''import os, sys
assert sys.argv[1:] == ['--list-models']
assert os.environ['CURSOR_CONFIG_DIR'].endswith('/dotfiles/acpx/cursor/cursor'), os.environ['CURSOR_CONFIG_DIR']
print("""Available models
gpt-5.6-sol - Workhorse (default)
gpt-5.6-sol-low - Low thinking
gpt-5.6-sol-high - More thinking
gpt-7-astra-high-fast - Fast
gemini-3.8-flash[effort=high,fast=false] - Alternative
gemini-5-pro[effort=high,fast=true] - Fast alternative""")
''')
        candidates = list(json.loads(self.cli("refresh", env=env).stdout)["candidates"].values())
        self.assertEqual({c["id"] for c in candidates}, {"gpt-5.6-sol", "gemini-3.8-flash"})
        gpt = next(c for c in candidates if c["family"] == "gpt")
        self.assertEqual(gpt["default_variant"], "gpt-5.6-sol")
        self.assertIn("Workhorse (default)", gpt["descriptions"])
        self.assertEqual(gpt["variants"]["high"], "gpt-5.6-sol-high")

    def test_omp_discovery_snapshots_once_and_preserves_subscription_provider(self):
        self.render_policy(agents=["omp"])
        calls = self.work / "calls"
        env = self.fake_binary("omp", '''import json, os, sys
assert sys.argv[1:] == ['models', 'refresh', '--json']
with open(os.environ['CALLS'], 'a') as f: f.write('catalog\\n')
print(json.dumps({'models': [
    {'provider': 'openai-codex', 'id': 'gpt-6-astra', 'thinking': ['medium','high']},
    {'provider': 'openai', 'id': 'gpt-7-astra', 'thinking': ['medium']},
]}))
''')
        result = self.cli("refresh", env=env | {"CALLS": str(calls)})
        self.assertEqual(calls.read_text(), "catalog\n")
        candidates = list(json.loads(result.stdout)["candidates"].values())
        self.assertEqual([(c["provider"], c["access"]) for c in candidates], [("openai-codex", "included")])

    def test_pi_helper_reads_installed_runtime_through_an_npm_shim_without_inference(self):
        self.render_policy(agents=["pi"])
        prefix = self.work / "pi-install"
        binary = prefix / "node_modules/.bin/pi"
        binary.parent.mkdir(parents=True)
        binary.write_text("#!/bin/sh\nexit 1\n")
        binary.chmod(0o700)
        package = prefix / "node_modules/@earendil-works/pi-coding-agent"
        core = package / "dist/core"
        core.mkdir(parents=True)
        (package / "package.json").write_text(json.dumps({"name": "@earendil-works/pi-coding-agent", "type": "module"}))
        (core / "model-runtime.js").write_text('''
export class ModelRuntime {
  static async create(options) {
    if (options.allowModelNetwork !== false || process.env.PI_OFFLINE !== '1' || process.env.PI_TELEMETRY !== '0')
      throw new Error('Discovery must be offline with telemetry disabled');
    return { getAvailableSnapshot: () => [
      {id: 'gpt-6-astra', provider: 'openai-codex', name: 'Frontier'},
      {id: 'gpt-7-astra', provider: 'openrouter', name: 'API frontier'},
      {id: 'gemini-4-neon', provider: 'aigw-gpt', name: 'Gemini 4 Neon'},
      {id: 'gemini-4-neon', provider: 'google-vertex', name: 'Neon'}],
      isUsingSubscription: (provider) => provider === 'openai-codex' };
  }
}
''')
        (core / "auth-storage.js").write_text("export class ReadOnlyAuthStorage {}\n")
        (core / "settings-manager.js").write_text('''export class SettingsManager {
  static create() { return {getModelThinkingLevel: () => 'high', getDefaultThinkingLevel: () => 'medium'}; }
}\n''')
        (core / "defaults.js").write_text("export const DEFAULT_THINKING_LEVEL = 'medium';\n")
        ai = prefix / "node_modules/@earendil-works/pi-ai"
        (ai / "dist").mkdir(parents=True)
        (ai / "package.json").write_text('{"type":"module"}')
        (ai / "dist/index.js").write_text('''
export const getSupportedThinkingLevels = () => ['medium', 'high', 'xhigh'];
export const clampThinkingLevel = (model, level) => level;
''')
        result = self.cli("refresh", env={"PATH": str(binary.parent) + os.pathsep + self.env["PATH"],
                                          "PI_TELEMETRY": "1"})
        rows = list(json.loads(result.stdout)["candidates"].values())
        self.assertEqual([(r["id"], r["access"], r["default_effort"]) for r in rows],
                         [("gpt-6-astra", "included", "high")])
        self.render_policy("work", agents=["pi"])
        (binary.parent / "pi-acp").write_text("#!/bin/sh\nexit 1\n")
        (binary.parent / "pi-acp").chmod(0o700)
        result = self.cli("refresh", env={"PATH": str(binary.parent) + os.pathsep + self.env["PATH"]})
        rows = json.loads(result.stdout)["candidates"].values()
        self.assertEqual({(r["route"], r["provider"], r["id"], r["access"]) for r in rows},
                         {("pi-gateway", "aigw-gpt", "gemini-4-neon", "included")})

    def antigravity(self):
        self.render_policy(agents=["agy"])
        return self.fake_binary("agy", '''import json, os, sys
assert sys.argv[1:] == ["acp", "--disable-telemetry"]
assert "GOOGLE_API_KEY" not in os.environ and "GEMINI_API_KEY" not in os.environ
assert os.environ["ANTIGRAVITY_DISABLE_TELEMETRY"] == "1"
assert "AGY_ADC_AUTH" not in os.environ and "AGY_LLM_GATEWAY_API_KEY" not in os.environ
models = {"gemini-4-neon": ["high", "xhigh"], "gemini-4-carbon": ["medium", "high"],
          "gemini-4-hydrogen": ["high"], "gemini-5-argon": ["low", "medium"]}
model = "gemini-4-neon"
level = "high"
def option(key, value, choices):
    return {"id": key, "currentValue": value, "options": [{"value": x} for x in choices]}
for line in sys.stdin:
    req = json.loads(line)
    method, params = req["method"], req["params"]
    reply = {"jsonrpc": "2.0", "id": req["id"]}
    result = {}
    if method == "session/new" and os.getenv("NO_AUTH"):
        reply["error"] = {"code": -32000, "message": "private login detail"}
    elif method in ("session/new", "session/load"):
        result = {"sessionId": "s", "models": {"availableModels": [{"modelId": "gemini-4-neon-high"}]}}
    elif method == "session/set_config_option":
        assert params["sessionId"] == "s"
        if params["configId"] == "model":
            if os.getenv("NO_CARBON") and params["value"] == "gemini-4-carbon":
                reply["error"] = {"code": -32000, "message": "private access detail"}
                print(json.dumps(reply), flush=True)
                continue
            model = params["value"]
            level = models[model][0]
        else:
            assert params["configId"] == "thought_level" and params["value"] in models[model]
            if not os.getenv("IGNORE_LEVEL"):
                level = params["value"]
    elif method == "session/prompt":
        result = {"served": [model, level]}
    else:
        assert method == "initialize"
    if "error" not in reply:
        if method in ("session/new", "session/load", "session/set_config_option"):
            result["configOptions"] = [option("model", model, models), option("thought_level", level, models[model])]
            if os.getenv("PAID_EXTRA") and model == "gemini-4-neon":
                result["configOptions"][1]["options"][1]["access"] = "paid"
            if os.getenv("BAD_PICKER"):
                result["configOptions"] = json.loads(os.environ["BAD_PICKER"])
        reply["result"] = result
    if os.getenv("DRIFT") and method == "session/set_config_option":
        level = "high"
        update = {"sessionUpdate": "config_option_update", "configOptions": [
            option("model", model, models), option("thought_level", level, models[model])]}
        print(json.dumps(reply))
        print(json.dumps({"jsonrpc": "2.0", "method": "session/update",
                          "params": {"sessionId": "s", "update": update}}), flush=True)
    else:
        print(json.dumps(reply), flush=True)
''') | {"GOOGLE_API_KEY": "ambient", "GEMINI_API_KEY": "ambient", "AGY_ADC_AUTH": "1",
        "AGY_LLM_GATEWAY_API_KEY": "ambient", "ANTIGRAVITY_DISABLE_TELEMETRY": "0"}

    def test_antigravity_partial_catalog_keeps_verified_siblings_and_reports_failure(self):
        env = self.antigravity()
        snap = json.loads(self.cli("refresh", env=env | {"NO_CARBON": "1"}).stdout)
        self.assertEqual({row["family"] for row in snap["candidates"].values()},
                         {"gemini", "neon", "argon", "hydrogen"})
        self.assertIn("gemini-4-carbon", snap["problems"]["agy"])
        self.assertNotIn("private", snap["problems"]["agy"])

    def test_antigravity_malformed_picker_is_a_route_error(self):
        env = self.antigravity()
        for bad in ("null", "[null]", '[{"id":"model","options":null}]'):
            result = self.cli("refresh", env=env | {"BAD_PICKER": bad}, expected_status=2)
            self.assertIn("picker", json.loads(result.stdout)["problems"]["agy"])

    def test_antigravity_does_not_upgrade_paid_or_unknown_catalog_entries(self):
        self.render_policy(agents=["agy"])
        rows = [{"id": "gemini-4-" + name, "access": access}
                for name, access in (("neon", "included"), ("carbon", "paid"), ("argon", "unknown"))]
        snap = self.refresh({"agy": {"models": rows}})
        self.assertEqual({row["id"] for row in snap["candidates"].values()}, {"gemini-4-neon"})

    def test_antigravity_omits_metered_effort_from_included_choices(self):
        snap = json.loads(self.cli("refresh", env=self.antigravity() | {"PAID_EXTRA": "1"}).stdout)
        self.decide(snap, {"neon": (("agy", "gemini-4-neon"), None)})
        self.commit()
        self.assertEqual(json.loads(self.cli("show", "aneon").stdout)["effective_effort"], "high")
        self.assertIn(b"exceeds supported maximum", self.cli("show", "aneonx", expected_status=2).stderr)

    def test_rendered_homelab_guard_works_without_gemini_cli_login(self):
        env = self.antigravity()
        self.fake_binary("gemini", "raise AssertionError('no Gemini settings')\n")
        data = {"machines_local": {"agent_clis": ["gemini", "agy"]}}
        policy = json.loads(self.render("home/dot_config/acpx/routing.json.tmpl", "homelab", data=data))
        launcher = Path(policy["launcher"])
        self.assertEqual(launcher, self.home / ".agents/bin/acpx-routing")
        launcher.parent.mkdir(parents=True)
        launcher.write_bytes(self.render("home/dot_agents/bin/executable_acpx-routing.tmpl", "homelab", data=data))
        launcher.chmod(0o700)
        self.policy.write_text(json.dumps(policy))
        self.command([launcher, "setup"], env=env)
        snap = json.loads(self.command([launcher, "refresh"], env=env).stdout)
        self.assertIn("usageStatisticsEnabled=false", snap["problems"]["gemini"])
        self.decide(snap, {"neon": (("agy", "gemini-4-neon"), None)})
        self.command([launcher, "commit", "--selection", self.selection], env=env)
        guard = json.loads(self.command([launcher, "show", "aneon"], env=env).stdout)["guard_argv"]
        raw = b'{"jsonrpc":"2.0","id":1,"method":"session/new","params":{}}\n'
        options = json.loads(self.command(guard, raw, env=env).stdout)["result"]["configOptions"]
        self.assertEqual({o["id"]: o["currentValue"] for o in options},
                         {"model": "gemini-4-neon", "thought_level": "high"})

    def test_antigravity_selectors_and_effort_come_from_each_models_acp_options(self):
        snap = json.loads(self.cli("refresh", env=self.antigravity()).stdout)
        models = {"neon": "gemini-4-neon", "carbon": "gemini-4-carbon",
                  "hydrogen": "gemini-4-hydrogen", "argon": "gemini-5-argon"}
        self.assertEqual({row["id"] for row in snap["candidates"].values()}, set(models.values()))
        self.decide(snap, {family: (("agy", model), None) for family, model in models.items()})
        self.commit()
        for alias, level in (("aneon", "high"), ("aneonx", "xhigh"), ("acarbon", "medium"),
                             ("acarbonx", "high"), ("ahydrogen", "high"), ("aargonx", "medium")):
            chosen = json.loads(self.cli("show", alias).stdout)
            self.assertEqual((chosen["model"], chosen["effective_effort"], chosen["access"]),
                             (models[alias[1:].rstrip("x")], level, "included"))
        self.assertIn(b"exceeds supported maximum", self.cli("show", "aneonxx", expected_status=2).stderr)

    def test_antigravity_guard_confirms_session_settings_before_forwarding_prompts(self):
        env = self.antigravity()
        snap = json.loads(self.cli("refresh", env=env).stdout)
        self.decide(snap, {"neon": (("agy", "gemini-4-neon"), None),
                           "carbon": (("agy", "gemini-4-carbon"), None)})
        self.commit()
        for alias, method, expected in (("aneonx", "session/new", ["gemini-4-neon", "xhigh"]),
                                        ("acarbon", "session/load", ["gemini-4-carbon", "medium"])):
            guard = json.loads(self.cli("show", alias).stdout)["guard_argv"]
            raw = b"".join(json.dumps({"jsonrpc": "2.0", "id": i, "method": name,
                                       "params": {"sessionId": "s"}}).encode() + b"\n"
                           for i, name in enumerate(("initialize", method, "session/prompt")))
            replies = [json.loads(line) for line in self.command(guard, raw, env=env).stdout.splitlines()]
            self.assertEqual([r["id"] for r in replies], [0, 1, 2])
            self.assertEqual(replies[-1]["result"]["served"], expected)
            self.assertEqual([o["currentValue"] for o in replies[1]["result"]["configOptions"]], expected)
        guard = json.loads(self.cli("show", "aneonx").stdout)["guard_argv"]
        result = self.command(guard, raw, env=env | {"IGNORE_LEVEL": "1"}, expected_status=2)
        self.assertIn(b"did not confirm", result.stderr)
        self.assertNotIn(b"served", result.stdout)

        result = self.command(guard, raw, env=env | {"DRIFT": "1"}, expected_status=2)
        self.assertIn(b"did not confirm", result.stderr)
        self.assertNotIn(b"served", result.stdout)

    def test_antigravity_unavailable_access_never_prompts_or_replaces_cached_choice(self):
        env = self.antigravity()
        snap = json.loads(self.cli("refresh", env=env).stdout)
        self.decide(snap, {"neon": (("agy", "gemini-4-neon"), None)})
        self.commit()
        saved = self.report.read_bytes()
        denied = env | {"NO_AUTH": "1"}
        result = self.cli("refresh", env=denied, expected_status=2)
        self.assertIn("sign-in", json.loads(result.stdout)["problems"]["agy"])
        self.assertNotIn(b"private login detail", result.stdout)
        self.assertEqual(self.report.read_bytes(), saved)
        guard = json.loads(self.cli("show", "aneon").stdout)["guard_argv"]
        raw = (b'{"jsonrpc":"2.0","id":1,"method":"session/new","params":{}}\n'
               b'{"jsonrpc":"2.0","id":2,"method":"session/prompt","params":{"sessionId":"s"}}\n')
        result = self.command(guard, raw, env=denied, expected_status=2)
        self.assertIn(b"sign-in", result.stderr)
        self.assertNotIn(b"served", result.stdout)

    def test_gemini_discovery_requires_included_auth_and_disables_reporting(self):
        self.render_policy(agents=["gemini"])
        env = self.fake_binary("gemini", '''import json, os, sys
assert sys.argv[1:] == ['--acp']
assert os.environ['GEMINI_TELEMETRY_ENABLED'] == 'false'
assert os.environ['GEMINI_TELEMETRY_TRACES_ENABLED'] == 'false'
assert 'GEMINI_API_KEY' not in os.environ and 'GOOGLE_API_KEY' not in os.environ
for line in sys.stdin:
    request = json.loads(line)
    assert request['method'] in ('initialize', 'session/new')
    result = {} if request['method'] == 'initialize' else {'models': {'availableModels': [
        {'modelId': 'gemini-3.8-pro', 'description': 'Frontier Gemini'}]}}
    print(json.dumps({'jsonrpc':'2.0','id':request['id'],'result':result}), flush=True)
''')
        result = self.cli("refresh", env=env, expected_status=2)
        self.assertIn("usageStatisticsEnabled=false", json.loads(result.stdout)["problems"]["gemini"])
        settings = self.home / ".gemini/settings.json"
        settings.parent.mkdir()
        settings.write_text(json.dumps({"privacy": {"usageStatisticsEnabled": False},
                                        "security": {"auth": {"selectedType": "gemini-api-key"}}}))
        result = self.cli("refresh", env=env, expected_status=2)
        self.assertIn("oauth-personal", json.loads(result.stdout)["problems"]["gemini"])
        settings.write_text(json.dumps({"privacy": {"usageStatisticsEnabled": False},
                                        "security": {"auth": {"selectedType": "oauth-personal"}}}))
        result = self.cli("refresh", env=env | {"GEMINI_API_KEY": "inherited-api", "GOOGLE_API_KEY": "inherited-api"})
        self.assertEqual([r["id"] for r in json.loads(result.stdout)["candidates"].values()], ["gemini-3.8-pro"])
        self.decide(json.loads(result.stdout), {"gemini": (("gemini", "gemini-3.8-pro"), None)})
        self.commit()
        env = self.fake_binary("gemini", "print('adapter launched')\n")
        settings.write_text(json.dumps({"privacy": {"usageStatisticsEnabled": False},
                                        "security": {"auth": {"selectedType": "vertex-ai"}}}))
        result = self.cli("run", "agemini", env=env, expected_status=2)
        self.assertIn(b"oauth-personal", result.stderr)
        self.assertEqual(result.stdout, b"")
        settings.write_text(json.dumps({"privacy": {"usageStatisticsEnabled": True},
                                        "security": {"auth": {"selectedType": "oauth-personal"}}}))
        result = self.cli("run", "agemini", env=env, expected_status=2)
        self.assertIn(b"usageStatisticsEnabled=false", result.stderr)
        self.assertEqual(result.stdout, b"")
        settings.write_text(json.dumps({"privacy": {"usageStatisticsEnabled": False},
                                        "security": {"auth": {"selectedType": "oauth-personal"}}}))
        project = self.work / "gemini-project"
        (project / ".gemini").mkdir(parents=True)
        override = project / ".gemini/settings.json"
        for contents, message in (
            ({"security": {"auth": {"selectedType": "vertex-ai"}}}, b"oauth-personal"),
            ({"security": {"auth": {"selectedType": None}}}, b"oauth-personal"),
            ({"privacy": {"usageStatisticsEnabled": True}}, b"usageStatisticsEnabled=false"),
            ({"security": {"auth": {"useExternal": True}}}, b"external authentication"),
        ):
            override.write_text(json.dumps(contents))
            result = self.cli("run", "agemini", env=env, cwd=project, expected_status=2)
            self.assertIn(message, result.stderr)
            self.assertEqual(result.stdout, b"")
        override.write_text('{"security":{"auth":{"selectedType":"vertex-ai"}}}')
        result = self.cli("run", "agemini", env=env | {"GEMINI_CLI_SYSTEM_SETTINGS_PATH": str(override)},
                          expected_status=2)
        self.assertIn(b"oauth-personal", result.stderr)
        self.assertEqual(result.stdout, b"")
        override.write_text('{"security":{"auth":{"useExternal":true}}}')
        result = self.cli("run", "agemini", env=env | {"GEMINI_CLI_SYSTEM_DEFAULTS_PATH": str(override)},
                          expected_status=2)
        self.assertIn(b"external authentication", result.stderr)
        self.assertEqual(result.stdout, b"")

    def fake_claude_sdk(self):
        prefix = self.work / "claude-install"
        binary = prefix / "node_modules/.bin/claude-agent-acp"
        binary.parent.mkdir(parents=True)
        binary.write_text('#!/bin/sh\necho "launched $ANTHROPIC_MODEL on $CLAUDE_CODE_EXECUTABLE"\n')
        binary.chmod(0o700)
        # The native Claude Code knows a newer Fable than the SDK's vendored CLI.
        native = self.home / ".local/bin/claude"
        native.parent.mkdir(parents=True)
        native.write_text('#!/bin/sh\necho claude-fable-5-2\n')
        native.chmod(0o700)
        adapter = prefix / "node_modules/@agentclientprotocol/claude-agent-acp"
        adapter.mkdir(parents=True)
        (adapter / "package.json").write_text('{"name":"@agentclientprotocol/claude-agent-acp"}')
        sdk = adapter / "node_modules/@anthropic-ai/claude-agent-sdk"
        sdk.mkdir(parents=True)
        (sdk / "package.json").write_text('{"type":"module","main":"index.js"}')
        (sdk / "index.js").write_text('''
import { execFileSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { join } from 'node:path';
const accounts = {
  subscription: { apiProvider: 'firstParty', apiKeySource: 'none', subscriptionType: 'max' },
  api: { apiProvider: 'firstParty', apiKeySource: 'user', subscriptionType: 'max' },
  gateway: { tokenSource: 'apiKeyHelper', apiProvider: 'firstParty' },
  vertex: { apiProvider: 'vertex' },
  enterprise: { apiProvider: 'gateway' },
};
export function query({ options }) {
  if (process.env.DISABLE_TELEMETRY !== '1' || process.env.DISABLE_ERROR_REPORTING !== '1')
    throw new Error('Reporting must be disabled');
  return {
    accountInfo: async () => options.settingSources.includes('project') && options.settingSources.includes('local') &&
      existsSync(join(options.cwd, '.claude/settings.local.json'))
      ? accounts.api : accounts[process.env.AUTH_KIND ?? 'subscription'],
    supportedModels: async () => [{value:'fable', resolvedModel: options.pathToClaudeCodeExecutable
      ? execFileSync(options.pathToClaudeCodeExecutable).toString().trim() : 'claude-fable-5-1',
      description:'Research flagship', supportsEffort:true, supportedEffortLevels:['medium','high']}],
    close() {},
  };
}
''')
        return {"PATH": str(binary.parent) + os.pathsep + self.env["PATH"], "DISABLE_TELEMETRY": "0"}

    def test_claude_sdk_reports_actual_access_and_preserves_capability_descriptions(self):
        self.render_policy(agents=["claude"])
        env = self.fake_claude_sdk()
        result = self.cli("refresh", env=env)
        candidate = next(iter(json.loads(result.stdout)["candidates"].values()))
        self.assertEqual((candidate["description"], candidate["access"]), ("Research flagship", "included"))
        self.decide(json.loads(result.stdout), {"fable": (("claude", "claude-fable-5-2"), None)})
        self.commit()
        result = self.cli("run", "afable", env=env | {"AUTH_KIND": "api"}, expected_status=2)
        self.assertIn(b"access source changed", result.stderr)
        result = self.cli("refresh", env=env | {"AUTH_KIND": "api"}, expected_status=2)
        self.assertEqual(json.loads(result.stdout)["candidates"], {})
        result = self.cli("refresh", "--allow-paid", env=env | {"AUTH_KIND": "api"})
        self.assertEqual(next(iter(json.loads(result.stdout)["candidates"].values()))["access"], "paid")
        project = self.work / "project"
        (project / ".claude").mkdir(parents=True)
        (project / ".claude/settings.local.json").write_text('{"apiKeyHelper":"project-key"}')
        result = self.cli("run", "afable", env=env, cwd=project, expected_status=2)
        self.assertIn(b"access source changed", result.stderr)
        self.assertEqual(result.stdout, b"")
        for employer_account in ("gateway", "vertex", "enterprise"):
            with self.subTest(account=employer_account):
                result = self.cli("refresh", "--allow-paid", env=env | {"AUTH_KIND": employer_account},
                                  expected_status=2)
                self.assertIn("account access source", json.loads(result.stdout)["problems"]["claude"])

    def test_work_claude_route_follows_the_provider_user_settings_select(self):
        policy = self.render_policy("work", agents=["claude"])
        self.assertEqual(policy["declared"], ["claude-work"])
        self.assertNotIn("gcloud", policy["routes"]["claude-work"]["requires"])
        env = self.fake_claude_sdk()
        for employer_account in ("gateway", "vertex", "enterprise"):
            with self.subTest(account=employer_account):
                result = self.cli("refresh", env=env | {"AUTH_KIND": employer_account})
                candidate = next(iter(json.loads(result.stdout)["candidates"].values()))
                self.assertEqual((candidate["route"], candidate["access"]), ("claude-work", "included"))
        for personal_account in ("subscription", "api"):
            with self.subTest(account=personal_account):
                result = self.cli("refresh", "--allow-paid", env=env | {"AUTH_KIND": personal_account},
                                  expected_status=2)
                self.assertIn("account access source", json.loads(result.stdout)["problems"]["claude-work"])
        snap = json.loads(self.cli("refresh", env=env | {"AUTH_KIND": "gateway"}).stdout)
        self.decide(snap, {"fable": (("claude-work", "claude-fable-5-2"), None)})
        self.commit()
        argv = json.loads(self.report.read_text())["shortcuts"]["afable"]["argv"]
        self.assertEqual([arg for arg in argv if "CLAUDE_CODE_USE_VERTEX" in arg], [])
        for employer_account in ("gateway", "vertex"):
            with self.subTest(launch=employer_account):
                result = self.cli("run", "afable", env=env | {"AUTH_KIND": employer_account})
                self.assertEqual(result.stdout.decode(),
                                 f"launched claude-fable-5-2 on {self.home}/.local/bin/claude\n")
        result = self.cli("run", "afable", env=env | {"AUTH_KIND": "subscription"}, expected_status=2)
        self.assertIn(b"access source changed", result.stderr)
        self.assertEqual(result.stdout, b"")

    def test_family_no_declared_route_serves_names_the_routes_instead_of_blaming_the_selection(self):
        self.render_policy(agents=["codex", "claude"])
        snap = self.refresh(self.gpt_catalog())
        self.decide(snap, {"gpt": (("codex", "gpt-6-astra"), ("codex", "gpt-6.1-sol"))})
        self.commit()
        result = self.cli("show", "afable", expected_status=2)
        self.assertIn(b"afable: no eligible fable model on the declared routes (codex, claude)", result.stderr)
        self.assertIn(b"--allow-paid", result.stderr)
        self.decide(snap, {})
        self.commit()
        result = self.cli("show", "agpt", expected_status=2)
        self.assertIn(b"gpt/current: selection required from calling agent", result.stderr)

    def test_missing_dependency_reports_unavailable_without_overwriting_selection(self):
        self.select_gpt()
        original = self.report.read_text()
        policy = json.loads(self.policy.read_text())
        policy["declared"] = ["codex"]
        policy["routes"]["codex"]["requires"] = [str(self.work / "absent")]
        self.policy.write_text(json.dumps(policy))
        result = self.cli("refresh", expected_status=2)
        self.assertIn("missing dependencies", json.loads(result.stdout)["problems"]["codex"])
        self.assertEqual(self.report.read_text(), original)

    def test_partial_refresh_cannot_replace_a_known_model_after_its_catalog_fails(self):
        self.render_policy(agents=["codex", "cursor-agent"])
        self.select_gpt()
        original = self.report.read_text()
        catalogs = {"codex": {"error": "catalog timed out"}, "cursor": {"models": [
            {"id": "gpt-5.6-sol", "efforts": [], "default_variant": "gpt-5.6-sol"},
        ]}}
        snap = self.refresh(catalogs)
        self.decide(snap, {"gpt": (("cursor", "gpt-5.6-sol"), None)})
        result = self.commit(expected_status=2)
        self.assertIn(b"catalog failed for previously selected model", result.stderr)
        self.assertEqual(self.report.read_text(), original)
        catalogs["cursor"]["models"] = [
            {"id": model, "efforts": [], "default_variant": model}
            for model in ("gpt-6-astra", "gpt-6.1-sol")
        ]
        snap = self.refresh(catalogs)
        self.decide(snap, {"gpt": (("cursor", "gpt-6-astra"), ("cursor", "gpt-6.1-sol"))})
        self.commit()
        self.assertEqual(json.loads(self.cli("show", "agpt").stdout)["route"], "cursor")
