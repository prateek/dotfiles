import tomllib

from tests.support.python import ROOT


def package_policy(*, retired=True, off=(), harness=None):
    """A client's expected enabled state: every plugin goes to every selected harness.

    Retired official installs are pinned disabled only in Claude, whose config is
    merged into live settings; Codex never installed them and Pi's config is
    rendered whole, so both omit them.
    A local plugin the machine keeps off (agent_plugins_off) is pinned disabled.
    For a ``harness``, plugins whose unsupported_harnesses names it are left out.
    """
    skip = lambda entry: harness in entry.get("unsupported_harnesses", [])
    result = {}
    policy = tomllib.loads((ROOT / "home/.chezmoidata/agent_plugins.toml").read_text())["agent_plugins"]
    for name, package in policy.items():
        if not skip(package):
            result[f"{name}@prateek-local"] = package["default_loaded"] and name not in off
    upstream = tomllib.loads((ROOT / "home/.chezmoidata/agent_upstream_plugins.toml").read_text())
    for entry in upstream["agent_upstream_plugins"]:
        if not skip(entry):
            result[f"{entry['plugin']}@{entry['marketplace']}"] = entry["default_loaded"]
    for entry in upstream.get("retired_agent_upstream_plugins", []) if retired else ():
        result[f"{entry['plugin']}@{entry['marketplace']}"] = False
    return result
