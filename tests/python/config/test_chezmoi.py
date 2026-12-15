import json
import shutil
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

    def test_pi_gateway_config_links_reviewed_copies_on_work_laptops_only(self):
        overlay = {"repo": "git@github.com:dayjob/work.git", "subdir": "me/dotfiles"}
        work = {"machine_type": "work", "work_overlay": overlay}
        targets = [".pi/agent/models.json", ".pi/agent/extensions/anthropic-models.ts",
                   ".pi/agent/extensions/no-bedrock.ts"]

        def linked(data):
            return [t for t in targets if t in self.managed(data)]

        # The gate never looks at the clone, which .chezmoiignore would see
        # before the apply refreshes it: here there is no clone at all. Pi
        # reads the reviewed copies, never the clone the apply pulls.
        state = self.home / ".local/state/dotfiles/pi-gateway"
        self.assertEqual(linked(work), targets)
        for target in targets:
            self.assertEqual(self.cat(work, target).decode().strip(),
                             str(state / target.removeprefix(".pi/agent/")))
        for data in ({"machine_type": "devbox", "work_overlay": overlay,
                      "machines_local": {"pi_agentd_gateway": False}}, {"machine_type": "personal"},
                     work | {"machines_local": {"pi_ai_gateway": False}}):
            with self.subTest(data=data):
                self.assertEqual(linked(data), [])

    def test_devbox_pi_links_the_gateway_models_agentd_generates_while_agentd_has_them(self):
        overlay = {"repo": "git@github.com:dayjob/work.git", "subdir": "me/dotfiles"}
        devbox = {"machine_type": "devbox", "work_overlay": overlay}
        target = ".pi/agent/models.json"
        homes = self.home / "agentd/homes"
        # agentd writes no models.json while its gateway is off: Pi links the
        # devbox models the apply derives, and none without the overlay.
        (homes / "ondemand/.pi/agent").mkdir(parents=True)
        self.assertEqual(self.cat(devbox, target).decode().strip(),
                         str(self.home / ".local/state/dotfiles/pi-gateway/devbox/models.json"))
        self.assertNotIn(target, self.managed({"machine_type": "devbox"}))
        for name in ("reviewer", "foundry"):
            (homes / name / ".pi/agent").mkdir(parents=True)
            (homes / name / ".pi/agent/models.json").write_text('{"providers": {"aigw": {}}}\n')
        self.assertIn(target, self.managed(devbox))
        self.assertEqual(self.cat(devbox, target).decode().strip(),
                         str(homes / "foundry/.pi/agent/models.json"))
        self.assertNotIn(".pi/agent/extensions/no-bedrock.ts", self.managed(devbox))
        dirs = self.chezmoi("--override-data", json.dumps({"chezmoi": {"os": "linux"}} | devbox), "managed",
                            "--path-style=relative", "--include=dirs").stdout.decode().splitlines()
        self.assertIn(".pi/agent", dirs)
        self.assertNotIn(".pi/agent/extensions", dirs)
        self.assertNotIn(target, self.managed(devbox | {"machines_local": {"pi_agentd_gateway": False}}))
        # Each feature names its own provider and route, so both on is refused.
        both = self.chezmoi("--override-data", json.dumps({"chezmoi": {"os": "linux"}} | devbox |
                            {"machines_local": {"pi_ai_gateway": True}}), "managed", expected_status=1)
        self.assertIn(b"pi_ai_gateway and pi_agentd_gateway are both on", both.stderr)
        # The work laptop's link to its reviewed copy is unchanged by agentd homes on the box.
        work = {"machine_type": "work", "work_overlay": overlay}
        self.assertEqual(self.cat(work, target).decode().strip(),
                         str(self.home / ".local/state/dotfiles/pi-gateway/models.json"))

    def test_devbox_keeps_agentd_models_through_the_overlay_review_and_drops_them_once_gone(self):
        overlay = {"repo": "git@github.com:dayjob/work.git", "subdir": "me/dotfiles"}
        generated = self.home / "agentd/homes/foundry/.pi/agent/models.json"
        generated.parent.mkdir(parents=True)
        generated.write_text(json.dumps({"providers": {"aigw": {
            "baseUrl": "https://gateway.example/v1", "apiKey": "!droidcli ai-gateway token"}}}))
        # The devbox has the overlay too, whose upstream models.json the laptop reviews.
        pi = self.home / ".local/share/dotfiles/work-overlay/me/dotfiles/pi"
        pi.mkdir(parents=True)
        (pi / "models.json").symlink_to("../../../team/pi/models.json")
        (pi / "reviewed.json").write_text('{"commands": [], "hosts": []}')
        models = self.home / ".pi/agent/models.json"
        models.parent.mkdir(parents=True)
        models.symlink_to(generated)
        script = self.work / "links.sh"
        script.write_bytes(self.render("home/.chezmoiscripts/run_after_42-pi-gateway-links.sh.tmpl", "devbox",
                                       data={"work_overlay": overlay}))
        self.assertEqual(self.command(["bash", str(script)]).stderr, b"")
        self.assertEqual(models.readlink(), generated)
        # agentd's gateway turned off on a box without the overlay, so nothing
        # can be derived: the next apply drops the link it left. With the
        # overlay, chezmoi retargets it to the derived models instead.
        generated.unlink()
        script.write_bytes(self.render("home/.chezmoiscripts/run_after_42-pi-gateway-links.sh.tmpl", "devbox"))
        self.command(["bash", str(script)])
        self.assertFalse(models.is_symlink())

    def git(self, *args, cwd):
        return self.command(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                             "-c", "init.defaultBranch=main", *args], cwd=cwd).stdout.decode().strip()

    def commit(self, repo, files):
        for name, text in files.items():
            (repo / name).parent.mkdir(parents=True, exist_ok=True)
            (repo / name).write_text(text)
        self.git("add", "-A", cwd=repo)
        self.git("commit", "-qm", "update", cwd=repo)
        return self.git("rev-parse", "HEAD", cwd=repo)

    def test_devbox_derives_gateway_models_only_while_agentd_writes_none(self):
        overlay = {"repo": "git@github.com:dayjob/work.git", "subdir": "me/dotfiles"}
        clone = self.home / ".local/share/dotfiles/work-overlay"
        pi = clone / "me/dotfiles/pi"
        team = clone / "team/pi"
        pi.mkdir(parents=True)
        team.mkdir(parents=True)
        provider = {"baseUrl": "https://laptop-gateway.example/v1", "api": "openai-completions",
                    "apiKey": "!laptop-token", "headers": {"x-config": "pc-1"}}
        anthropic = {"baseUrl": "https://laptop-gateway.example", "apiKey": "!laptop-token"}
        (team / "models.json").write_text(json.dumps({"providers": {
            "anthropic": anthropic, "aigw-gpt": provider | {"models": [{"id": "gpt-6.2-sol"}]}}}))
        (pi / "models.json").symlink_to("../../../team/pi/models.json")
        (pi / "reviewed.json").write_text(json.dumps({"providers": {"anthropic": anthropic, "aigw-gpt": provider}}))
        (pi / "devbox-gateway.json").write_text(json.dumps({
            "from": "aigw-gpt", "provider": "aigw", "baseUrl": "https://devbox-gateway.example/v1",
            "apiKey": "!devbox-token"}))
        derived = self.home / ".local/state/dotfiles/pi-gateway/devbox/models.json"
        script = self.work / "links.sh"

        def run():
            script.write_bytes(self.render("home/.chezmoiscripts/run_after_42-pi-gateway-links.sh.tmpl", "devbox",
                                           data={"work_overlay": overlay}))
            return self.command(["bash", str(script)])

        # With agentd's file present the derived step does not run.
        generated = self.home / "agentd/homes/foundry/.pi/agent/models.json"
        generated.parent.mkdir(parents=True)
        generated.write_text("{}")
        self.assertEqual(run().stderr, b"")
        self.assertFalse(derived.exists())
        # agentd removed it: the devbox's own endpoint and command, upstream's
        # reviewed headers and models, and no anthropic override.
        generated.unlink()
        self.assertIn(b"updated", run().stdout)
        self.assertEqual(json.loads(derived.read_text()), {"providers": {"aigw": {
            "baseUrl": "https://devbox-gateway.example/v1", "api": "openai-completions",
            "apiKey": "!devbox-token", "headers": {"x-config": "pc-1"}, "models": [{"id": "gpt-6.2-sol"}]}}})

    def test_one_plain_apply_refreshes_the_work_overlay_and_links_pi_to_it(self):
        # A source tree holding the real externals, ignore rules, templates, and
        # the scripts around them, so a plain `chezmoi apply` runs them in
        # chezmoi's own order without every other script in the repo.
        source = self.work / "source"
        for name in (".chezmoiignore", ".chezmoiexternal.toml.tmpl"):
            (source / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / "home" / name, source / name)
        for name in (".chezmoitemplates", ".chezmoidata", "dot_pi/agent/extensions"):
            shutil.copytree(ROOT / "home" / name, source / name)
        shutil.copy(ROOT / "home/dot_pi/agent/symlink_models.json.tmpl", source / "dot_pi/agent")
        (source / ".chezmoiscripts").mkdir()
        for name in ("run_before_06-refresh-externals.sh.tmpl", "run_after_36a-work-overlay-sparse.sh.tmpl",
                     "run_after_42-pi-gateway-links.sh.tmpl"):
            shutil.copy(ROOT / "home/.chezmoiscripts" / name, source / ".chezmoiscripts" / name)
        # Script 42 runs the snapshot helper from beside the source directory.
        shutil.copytree(ROOT / "scripts/pi", self.work / "scripts/pi")

        upstream = self.work / "upstream"
        upstream.mkdir()
        self.git("init", "-q", cwd=upstream)
        self.git("config", "uploadpack.allowFilter", "true", cwd=upstream)
        self.commit(upstream, {"me/dotfiles/README.md": "overlay\n", "elsewhere/big.txt": "not mine\n"})
        # zinit is the other external; a local clone keeps its refresh offline.
        zinit = self.home / ".local/share/zinit/zinit.git"
        zinit.parent.mkdir(parents=True)
        self.git("clone", "-q", str(upstream), str(zinit), cwd=self.work)

        self.config.write_text(
            "[data]\nmachine_type = \"work\"\n[data.work_overlay]\n"
            f"repo = \"file://{upstream}\"\nref = \"main\"\nsubdir = \"me/dotfiles\"\n"
        )
        override = json.dumps({"chezmoi": {"os": "darwin", "hostname": "dotfiles-test-host"}})

        def chezmoi(*args, expected_status=0):
            return self.command([
                "chezmoi", "--source", str(source), "--config", str(self.config),
                "--destination", str(self.home), "--cache", str(self.work / "cache"),
                "--persistent-state", str(self.work / "state.boltdb"), "--no-tty",
                "--override-data", override, *args,
            ], expected_status=expected_status)

        clone = self.home / ".local/share/dotfiles/work-overlay"
        state = self.home / ".local/state/dotfiles/pi-gateway"
        names = ("models.json", "extensions/anthropic-models.ts", "extensions/no-bedrock.ts")
        links = {self.home / ".pi/agent" / name: state / name for name in names}

        # The first apply clones an overlay that has no pi/ yet: the links are
        # managed anyway, and the apply says they dangle.
        first = chezmoi("apply")
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=clone), self.git("rev-parse", "HEAD", cwd=upstream))
        self.assertFalse((clone / "elsewhere").exists())
        self.assertEqual({path.readlink() for path in links}, set(links.values()))
        self.assertIn(b"the work overlay does not hold", first.stderr)
        self.assertIn(b"Pi has no copy of it until this is fixed", first.stderr)

        head = self.commit(upstream, {
            "me/dotfiles/pi/models.json": "{}\n",
            "me/dotfiles/pi/extensions/anthropic-models.ts": "export default () => {};\n",
            "me/dotfiles/pi/extensions/no-bedrock.ts": "export default () => {};\n",
        })

        # One plain apply pulls the stale overlay and fills every reviewed copy.
        second = chezmoi("apply")
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=clone), head)
        for path, target in links.items():
            with self.subTest(path=path):
                self.assertEqual(path.readlink(), target)
                self.assertTrue(path.resolve().is_file())
        self.assertEqual(links[self.home / ".pi/agent/models.json"].read_text(), "{}\n")
        self.assertNotIn(b"warning", second.stderr)

        # The next apply has nothing left to do.
        self.assertEqual(chezmoi("status", "--exclude=scripts").stdout, b"")
        third = chezmoi("apply")
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=clone), head)
        self.assertNotIn(b"updated", third.stdout)
        self.assertEqual(third.stderr, b"")

        # An unreachable overlay warns and the apply still finishes.
        self.commit(upstream, {"me/dotfiles/pi/models.json": "{\"newer\": true}\n"})
        upstream.rename(self.work / "upstream-gone")
        offline = chezmoi("apply")
        self.assertIn(b"work-overlay: could not pull", offline.stderr)
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=clone), head)
        self.assertTrue(all(path.resolve().is_file() for path in links))

    def test_pi_gateway_cleanup_removes_only_its_own_links_once_their_gate_is_off(self):
        clone = self.home / ".local/share/dotfiles/work-overlay"
        state = self.home / ".local/state/dotfiles/pi-gateway"
        agent = self.home / ".pi/agent"
        (agent / "extensions").mkdir(parents=True)
        (agent / "models.json").symlink_to(clone / "me/dotfiles/pi/models.json")
        (agent / "extensions/anthropic-models.ts").symlink_to(state / "extensions/anthropic-models.ts")
        (agent / "extensions/no-bedrock.ts").symlink_to(self.work / "own-extension.ts")
        script = self.work / "cleanup.sh"
        script.write_bytes(self.render("home/.chezmoiscripts/run_after_42-pi-gateway-links.sh.tmpl",
                                       "personal"))
        self.command(["bash", str(script)])
        self.assertFalse((agent / "models.json").is_symlink())
        self.assertFalse((agent / "extensions/anthropic-models.ts").is_symlink())
        self.assertTrue((agent / "extensions/no-bedrock.ts").is_symlink())

    def sparse_script(self, upstream, subdir="me/dotfiles"):
        script = self.work / "sparse.sh"
        script.write_bytes(self.render("home/.chezmoiscripts/run_after_36a-work-overlay-sparse.sh.tmpl", "work",
                                       data={"work_overlay": {"repo": f"file://{upstream}", "subdir": subdir}}))
        return ["bash", str(script)]

    def test_overlay_sparse_paths_join_the_checkout_but_never_leave_the_repo(self):
        upstream = self.work / "upstream"
        upstream.mkdir()
        self.git("init", "-q", cwd=upstream)
        listing = "# linked from pi/\r\nteam/pi\r\n\r\n../outside\r\n--no-cone\r\n"
        self.commit(upstream, {"me/dotfiles/README.md": "overlay\n", "me/dotfiles/sparse-paths": listing,
                               "team/pi/models.json": "{}\n", "elsewhere/big.txt": "not mine\n"})
        clone = self.home / ".local/share/dotfiles/work-overlay"
        self.git("clone", "-q", "--sparse", f"file://{upstream}", str(clone), cwd=self.work)
        # A trailing slash on the configured directory changes nothing.
        result = self.command(self.sparse_script(upstream, "me/dotfiles/"))
        self.assertIn(b"ignoring sparse path ../outside", result.stderr)
        self.assertIn(b"ignoring sparse path --no-cone", result.stderr)
        self.assertEqual(self.git("config", "core.sparseCheckoutCone", cwd=clone), "true")
        self.assertTrue((clone / "team/pi/models.json").is_file())
        self.assertTrue((clone / "me/dotfiles/README.md").is_file())
        self.assertFalse((clone / "elsewhere").exists())

        # A listed file, or a path HEAD lacks, warns and keeps the directories that are there.
        self.commit(upstream, {"me/dotfiles/sparse-paths": "team/pi\nteam/pi/models.json\nteam/gone\n"})
        self.git("pull", "-q", cwd=clone)
        result = self.command(self.sparse_script(upstream))
        self.assertIn(b"lists team/pi/models.json, which is not a directory at HEAD", result.stderr)
        self.assertIn(b"lists team/gone, which is not a directory at HEAD", result.stderr)
        self.assertTrue((clone / "team/pi/models.json").is_file())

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
