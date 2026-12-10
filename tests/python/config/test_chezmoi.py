import json
import tomllib

from tests.support.python import ROOT, RepoTestCase, declared_os


class ChezmoiConfigTests(RepoTestCase):
    def test_session_archive_alias_requires_explicit_host_registration(self):
        source = "home/dot_config/wiki-agent-sessions/config.toml.tmpl"
        missing = tomllib.loads(self.render(source).decode())
        self.assertEqual(missing, {"host_alias": ""})
        configured = tomllib.loads(self.render(source, data={
            "machines_local": {"wiki_host_alias": "buildbox"},
        }).decode())
        self.assertEqual(configured, {"host_alias": "buildbox"})

    def chezmoi(self, *args, expected_status=0):
        return self.command([
            "chezmoi", "--source", str(ROOT), "--config", str(self.config),
            "--destination", str(self.home), "--cache", str(self.work / "cache"),
            "--persistent-state", str(self.work / "state.boltdb"), "--no-tty", *args,
        ], expected_status=expected_status)

    def test_initialization_persists_machine_identity_disables_pager_and_pins_umask(self):
        self.chezmoi("init", "--promptDefaults", "--promptChoice", "machine_type=ci")
        text = self.config.read_text()
        config = tomllib.loads(text)
        self.assertEqual(config["pager"], "")
        self.assertEqual(config["data"]["machine_type"], "ci")
        self.assertNotIn("install_profile", text)
        effective = json.loads(self.chezmoi("dump-config", "--format=json").stdout)
        self.assertEqual(effective["pager"], "")
        self.assertEqual(effective["umask"], 0o022)
        self.assertEqual(effective["data"]["machine_type"], "ci")

    def managed(self, data):
        data = {"chezmoi": {"os": declared_os(data["machine_type"])}} | data
        return self.chezmoi(
            "--override-data", json.dumps(data), "managed", "--path-style=relative",
            "--include=files,symlinks,scripts", "--exclude=externals",
        ).stdout.decode().splitlines()

    def cat(self, data, target):
        data = {"chezmoi": {"os": declared_os(data["machine_type"])}} | data
        return self.chezmoi("--override-data", json.dumps(data), "cat", str(self.home / target)).stdout

    def test_devbox_manages_the_agent_surface_but_no_macos_targets(self):
        managed = set(self.managed({"machine_type": "devbox"}))
        wanted = {
            ".zshenv", ".config/zsh/.zshrc", ".config/git/config", ".config/mise/config.toml",
            ".agents/AGENTS.md", ".claude/settings.json",
            ".chezmoiscripts/35-agent-skill-roots.sh", ".chezmoiscripts/36-agent-plugins.sh",
            ".local/bin/orca-devpod-reconcile",
        }
        self.assertLessEqual(wanted, managed)
        # The asset sync owns ~/.claude/commands; ~/.zshrc and Library are Mac-only.
        self.assertEqual([p for p in managed if p.startswith(("Library/", ".claude/commands/"))], [])
        for path in (".zshrc", ".config/karabiner.edn", ".chezmoiscripts/30-macos-defaults.sh",
                     ".chezmoiscripts/15-xcode.sh", ".chezmoiscripts/22-setapp-apps.sh"):
            self.assertNotIn(path, managed)
        personal = set(self.managed({"machine_type": "personal"}))
        self.assertNotIn(".local/bin/orca-devpod-reconcile", personal)
        self.assertIn(".claude/commands/q.md", personal)
        self.assertIn("Library", {p.split("/")[0] for p in personal})

    def test_a_machine_type_refuses_a_host_running_another_os(self):
        template = self.work / "features.tmpl"
        template.write_text('{{ includeTemplate "features.tmpl" . }}')
        result = self.chezmoi(
            "--override-data", json.dumps({"machine_type": "devbox", "chezmoi": {"os": "darwin"}}),
            "execute-template", "--file", str(template), expected_status=1,
        )
        self.assertIn(b'machine type "devbox" runs on linux, but this host runs darwin', result.stderr)

    def test_devbox_apply_leaves_other_owners_files_alone(self):
        owned = [".zshrc", "bin/gh", ".claude/commands/setup.md", ".agents/docs/acpx.md"]
        for path in owned:
            (self.home / path).parent.mkdir(parents=True, exist_ok=True)
            (self.home / path).write_text("owned elsewhere\n")
        self.env["DOTFILES_ROOT"] = str(ROOT)
        self.chezmoi("init", "--promptDefaults", "--promptChoice", "machine_type=devbox")
        self.chezmoi(
            "--override-data", json.dumps({"chezmoi": {"os": declared_os("devbox")}}),
            "apply", "--exclude=scripts,externals",
        )
        self.assertEqual([p for p in owned if not (self.home / p).exists()], [])

    def test_linux_brewfile_carries_formulae_but_no_casks_or_mac_only_formulae(self):
        brewfile = self.render("home/.chezmoitemplates/brewfile.tmpl", "devbox").decode()
        for entry in ('brew "git"', 'brew "fzf"', 'brew "git-spice"', 'brew "crit"', 'brew "llm"',
                      # Homebrew refuses a tap formula unless the Brewfile trusts its tap.
                      'tap "raine/aven", trusted: true', 'brew "raine/aven/aven"',
                      'tap "sourcegraph/src-cli", trusted: true', 'brew "sourcegraph/src-cli/src-cli"'):
            self.assertIn(entry, brewfile)
        for entry in ("cask ", "mas ", 'brew "qcachegrind"', 'brew "wireshark"', "agent-safehouse", 'brew "fontforge"'):
            self.assertNotIn(entry, brewfile)
        gate = "{{ includeTemplate \"package-cask-enabled.tmpl\" (dict \"root\" . \"name\" \"gcloud-cli\") }}"
        template = self.work / "gate.tmpl"
        template.write_text(gate)
        self.assertEqual(self.render(template, "devbox"), b"false")
        self.assertEqual(self.render(template, "personal"), b"true")
        self.assertIn('brew "qcachegrind"', self.render("home/.chezmoitemplates/brewfile.tmpl", "personal").decode())

    def test_git_config_renders_to_one_path_per_machine(self):
        mac = self.managed({"machine_type": "personal"})
        self.assertIn(".gitconfig", mac)
        self.assertNotIn(".config/git/config", mac)
        devbox = self.managed({"machine_type": "devbox"})
        self.assertIn(".config/git/config", devbox)
        self.assertNotIn(".gitconfig", devbox)
        self.assertEqual(
            self.cat({"machine_type": "devbox"}, ".config/git/config"),
            self.cat({"machine_type": "personal"}, ".gitconfig"),
        )

    def test_pi_gateway_config_links_from_the_work_overlay_on_work_laptops_only(self):
        overlay = {"repo": "git@github.com:dayjob/work.git", "subdir": "me/dotfiles"}
        work = {"machine_type": "work", "work_overlay": overlay}
        models = ".pi/agent/models.json"
        extensions = [".pi/agent/extensions/anthropic-models.ts", ".pi/agent/extensions/no-bedrock.ts"]
        targets = [models, *extensions]

        def linked(data):
            return [t for t in targets if t in self.managed(data)]

        pi = self.home / ".local/share/dotfiles/work-overlay/me/dotfiles/pi"
        (pi / "extensions").mkdir(parents=True)
        for extension in extensions:
            (pi / extension.removeprefix(".pi/agent/")).write_text("export default () => {};\n")
        # Extensions take their endpoint from models.json, so none link without it.
        self.assertEqual(linked(work), [])
        (pi / "models.json").write_text("{}\n")
        (pi / "extensions/no-bedrock.ts").unlink()
        # Each link needs its own file, so the clone never yields a dangling link.
        self.assertEqual(linked(work), targets[:2])
        (pi / "extensions/no-bedrock.ts").write_text("export default () => {};\n")
        self.assertEqual(linked(work), targets)
        for target in targets:
            self.assertEqual(self.cat(work, target).decode().strip(),
                             str(pi / target.removeprefix(".pi/agent/")))
        for data in ({"machine_type": "devbox", "work_overlay": overlay}, {"machine_type": "personal"},
                     work | {"machines_local": {"pi_ai_gateway": False}}):
            with self.subTest(data=data):
                self.assertEqual(linked(data), [])

    def test_pi_gateway_cleanup_removes_only_links_into_the_overlay_once_their_gate_is_off(self):
        clone = self.home / ".local/share/dotfiles/work-overlay"
        agent = self.home / ".pi/agent"
        (agent / "extensions").mkdir(parents=True)
        (agent / "models.json").symlink_to(clone / "me/dotfiles/pi/models.json")
        (agent / "extensions/no-bedrock.ts").symlink_to(self.work / "own-extension.ts")
        script = self.work / "cleanup.sh"
        script.write_bytes(self.render("home/.chezmoiscripts/run_onchange_after_42-pi-gateway-links.sh.tmpl",
                                       "personal"))
        self.command(["bash", str(script)])
        self.assertFalse((agent / "models.json").is_symlink())
        self.assertTrue((agent / "extensions/no-bedrock.ts").is_symlink())

    def test_work_github_https_routes_only_the_work_org_over_https(self):
        def git_config(machine_type, repo="git@github.com:dayjob/work.git"):
            data = {"machine_type": machine_type, "work_overlay": {"repo": repo}}
            path = self.work / f"{machine_type}.gitconfig"
            path.write_bytes(self.cat(data, ".gitconfig"))
            listing = self.command(["git", "config", "--file", str(path), "--list"]).stdout.decode()
            return path, listing.splitlines()

        path, work = git_config("work")
        self.assertIn("url.https://github.com/dayjob/.insteadof=git@github.com:dayjob/", work)
        self.assertIn("url.https://github.com/dayjob/.insteadof=ssh://git@github.com/dayjob/", work)
        helpers = [line.split("=", 1)[1] for line in work if line.startswith("credential.https://github.com.helper=")]
        self.assertEqual(helpers[0], "")
        self.assertRegex(helpers[1], r"^!/\S*gh auth git-credential$")
        self.assertEqual(work[-1], "include.path=~/.config/git/config.local")

        def resolved(url):
            return self.command(["git", "-c", f"include.path={path}", "ls-remote", "--get-url", url]).stdout.decode().strip()

        self.assertEqual(resolved("git@github.com:dayjob/work.git"), "https://github.com/dayjob/work.git")
        self.assertEqual(resolved("git@github.com:prateek/dotfiles.git"), "git@github.com:prateek/dotfiles.git")
        self.assertEqual(resolved("https://github.com/openclaw/acpx.git"), "git@github.com:openclaw/acpx.git")

        for machine_type, repo in (("personal", "git@github.com:dayjob/work.git"), ("work", "")):
            _, listing = git_config(machine_type, repo)
            self.assertEqual([line for line in listing if line.startswith(("url.", "credential."))], [])

    def test_reinitialization_carries_legacy_jamf_identity_to_the_top_level(self):
        self.config.write_text('[data]\nmachine_type = "work"\n[data.elevation]\njamf_policy_id = "LEGACY777"\n')
        self.chezmoi("init", "--promptDefaults")
        data = tomllib.loads(self.config.read_text())["data"]
        self.assertEqual(data["machine_type"], "work")
        self.assertEqual(data["jamf_policy_id"], "LEGACY777")

    def test_reinitialization_keeps_host_local_overrides_without_copying_committed_data(self):
        self.config.write_text(
            '[data]\nmachine_type = "homelab"\n'
            '[data.machines_local]\nsecrets_enabled = true\ngroups = ["core", "developer"]\n'
            '[data.secrets.refs]\nmoom_license = "op://Shared/Moom/license"\n'
        )
        self.chezmoi("init", "--promptDefaults")
        data = tomllib.loads(self.config.read_text())["data"]
        self.assertEqual(data["machines_local"], {"secrets_enabled": True, "groups": ["core", "developer"]})
        self.assertEqual(data["secrets"], {"refs": {"moom_license": "op://Shared/Moom/license"}})

        self.config.write_text('[data]\nmachine_type = "homelab"\n')
        self.chezmoi("init", "--promptDefaults")
        data = tomllib.loads(self.config.read_text())["data"]
        self.assertNotIn("machines_local", data)
        self.assertNotIn("secrets", data)

    def test_unmanaged_listing_excludes_local_and_secret_state_but_reports_unrelated_files(self):
        excluded = (
            ".zprofile.local", ".zshrc.local", ".config/chezmoi/chezmoi.toml",
            ".config/cmux/settings.json", ".config/op/config", ".gnupg/gpg.conf", ".ssh/config", ".ssh/id_ed25519",
        )
        for name in (*excluded, ".local-unmanaged-marker"):
            path = self.home / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        listing = self.chezmoi("--override-data", '{"machine_type":"personal"}', "unmanaged", "--path-style=relative").stdout.decode().splitlines()
        self.assertIn(".local-unmanaged-marker", listing)
        for prefix in (".zprofile.local", ".zshrc.local", ".config/chezmoi", ".config/cmux/settings.json", ".config/op", ".gnupg", ".ssh"):
            self.assertFalse(any(path == prefix or path.startswith(prefix + "/") for path in listing), listing)
