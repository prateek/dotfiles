from __future__ import annotations

import importlib.machinery
import importlib.util
import os
import sys
import unittest
from unittest import mock

from tests.support.python import ROOT

SCRIPT = ROOT / "home/dot_local/bin/executable_gcloud-reauth"


def _load_module():
    loader = importlib.machinery.SourceFileLoader("gcloud_reauth", str(SCRIPT))
    spec = importlib.util.spec_from_loader("gcloud_reauth", loader)
    assert spec is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["gcloud_reauth"] = mod
    loader.exec_module(mod)
    return mod


MOD = _load_module()


class GcloudReauthDecisionTests(unittest.TestCase):
    def test_account_chooser_picks_matching_account(self) -> None:
        nodes = [
            MOD.AccessibleNode(0, "AXLink", "Other other@example.com", True),
            MOD.AccessibleNode(1, "AXLink", "Prateek user@example.com", True),
        ]
        action = MOD.decide(
            "https://accounts.google.com/v3/signin/accountchooser?client_id=test",
            nodes,
            account="user@example.com",
        )
        self.assertEqual(action, MOD.Action("press", 1, "pick-account"))

    def test_account_chooser_without_configured_account_requests_human(self) -> None:
        nodes = [MOD.AccessibleNode(0, "AXButton", "Continue", True)]
        action = MOD.decide(
            "https://accounts.google.com/o/oauth2/auth/oauthchooseaccount?client_id=test",
            nodes,
            account=None,
        )
        self.assertEqual(action.kind, "human")

    def test_account_chooser_mismatch_waits_instead_of_clicking_consent(self) -> None:
        nodes = [
            MOD.AccessibleNode(0, "AXLink", "Other other@example.com", True),
            MOD.AccessibleNode(1, "AXButton", "Continue", True),
        ]
        action = MOD.decide(
            "https://accounts.google.com/o/oauth2/auth/oauthchooseaccount?client_id=test",
            nodes,
            account="user@example.com",
        )
        self.assertEqual(action, MOD.Action("wait"))

    def test_consent_clicks_allow_only_on_google_accounts(self) -> None:
        google_nodes = [
            MOD.AccessibleNode(0, "AXButton", "Cancel", True),
            MOD.AccessibleNode(1, "AXButton", "Allow", True),
        ]
        self.assertEqual(
            MOD.decide(
                "https://accounts.google.com/signin/oauth/v3/consent?authuser=0",
                google_nodes,
                account="user@example.com",
            ),
            MOD.Action("press", 1, "google-consent:Allow"),
        )

        non_google_nodes = [MOD.AccessibleNode(0, "AXButton", "Continue", True)]
        self.assertEqual(
            MOD.decide("https://sso.example.com/consent", non_google_nodes, account="user@example.com"),
            MOD.Action("wait"),
        )

    def test_cyberark_push_fires_once_or_requests_human(self) -> None:
        push_nodes = [MOD.AccessibleNode(5, "AXButton", "Send me a push", True)]
        self.assertEqual(
            MOD.decide(
                "https://tenant.id.cyberark.cloud/login",
                push_nodes,
                account="user@example.com",
                auto_push=True,
                already_pushed=False,
            ),
            MOD.Action("push", 5, "cyberark-push"),
        )
        self.assertEqual(
            MOD.decide(
                "https://tenant.id.cyberark.cloud/login",
                push_nodes,
                account="user@example.com",
                auto_push=True,
                already_pushed=True,
            ),
            MOD.Action("wait"),
        )

        password_nodes = [MOD.AccessibleNode(0, "AXStaticText", "Password", False)]
        action = MOD.decide(
            "https://tenant.id.cyberark.cloud/login",
            password_nodes,
            account="user@example.com",
            auto_push=True,
            already_pushed=False,
        )
        self.assertEqual(action.kind, "human")

    def test_completion_urls_return_done(self) -> None:
        for url in (
            "https://docs.cloud.google.com/sdk/auth_success",
            "https://cloud.google.com/sdk/auth_success",
            "http://localhost:8085/?code=abc",
            "http://127.0.0.1:8085/?code=abc",
        ):
            self.assertEqual(MOD.decide(url, [], account="user@example.com"), MOD.Action("done"))

    def test_cli_parse_env_overrides_and_passthrough_args(self) -> None:
        with mock.patch.dict(
            os.environ,
            {"GCLOUD_REAUTH_AUTO_PUSH": "0", "GCLOUD_REAUTH_TIMEOUT": "not-a-number"},
            clear=False,
        ):
            args = MOD.parse_args(
                [
                    "--adc-only",
                    "--if-expired",
                    "--keep-window",
                    "--auto-push",
                    "--account",
                    "alice@example.com",
                    "--",
                    "--billing-project",
                    "demo",
                ]
            )
        self.assertTrue(args.adc_only)
        self.assertTrue(args.if_expired)
        self.assertTrue(args.keep_window)
        self.assertTrue(args.auto_push)
        self.assertEqual(args.account, "alice@example.com")
        self.assertEqual(args.timeout, 180.0)
        self.assertEqual(args.extra_args, ["--billing-project", "demo"])

    def test_close_window_skips_preexisting_window(self) -> None:
        driver = MOD.PrismaDriver.__new__(MOD.PrismaDriver)
        driver.oauth_window = object()
        driver.created_window = False
        driver.log_path = ROOT / "/dev/null"
        driver.AS = mock.MagicMock()
        with mock.patch.object(MOD, "log"):
            driver.close_window()
        driver.AS.AXUIElementPerformAction.assert_not_called()
        self.assertIsNone(driver.oauth_window)


if __name__ == "__main__":
    unittest.main()
