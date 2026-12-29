"""Exercise validation orchestration without executing the platform suites."""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

SCRIPT_DIR = Path(__file__).resolve().parents[1]
AUDIT_SPEC = importlib.util.spec_from_file_location(
    "platform_audit", SCRIPT_DIR / "platform_audit.py"
)
assert AUDIT_SPEC is not None and AUDIT_SPEC.loader is not None
audit = importlib.util.module_from_spec(AUDIT_SPEC)
AUDIT_SPEC.loader.exec_module(audit)
PROOF_SPEC = importlib.util.spec_from_file_location(
    "build_provenance", SCRIPT_DIR / "build_provenance.py"
)
assert PROOF_SPEC is not None and PROOF_SPEC.loader is not None
proof = importlib.util.module_from_spec(PROOF_SPEC)
PROOF_SPEC.loader.exec_module(proof)
RUNNER_SPEC = importlib.util.spec_from_file_location(
    "run_platform_checks", SCRIPT_DIR / "run_platform_checks.py"
)
assert RUNNER_SPEC is not None and RUNNER_SPEC.loader is not None
runner = importlib.util.module_from_spec(RUNNER_SPEC)
with patch.dict(sys.modules, {"platform_audit": audit, "build_provenance": proof}):
    RUNNER_SPEC.loader.exec_module(runner)
actual_tool_versions = runner.tool_versions


class PlatformCheckRunnerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.context = {
            "environment": "DEV",
            "git_commit": "abc123",
            "workspace_fingerprint": "stable-source",
            "run_id": "context",
            "started_at": "2026-01-01T00:00:00+00:00",
            "dirty": True,
        }
        self.addCleanup(patch.stopall)
        patch.object(runner, "current_context", return_value=self.context).start()
        patch.object(
            runner, "write_build_context", return_value=self.root / "proof.json"
        ).start()
        patch.object(
            runner, "tool_versions", return_value={"python": "3.12", "node": "22"}
        ).start()
        patch("builtins.print").start()

    def run_selected(self, selected: list[str]) -> dict:
        return runner.run_checks(self.root, self.root / "reports", selected, 30)

    def test_successful_command_without_build_evidence_stays_blocked(self) -> None:
        with (
            patch.object(
                runner, "execute_check", return_value=(0, "command succeeded")
            ),
            patch.object(runner, "write_build_context", side_effect=FileNotFoundError),
        ):
            result = self.run_selected(["build"])
        self.assertEqual(result["checks"][-1]["status"], "BLOCKED")

    def test_failed_build_never_stamps_browser_evidence(self) -> None:
        with (
            patch.object(
                runner, "execute_check", side_effect=[(0, "clean"), (1, "failed")]
            ),
            patch.object(runner, "write_build_context") as writer,
        ):
            self.run_selected(["build"])
        writer.assert_not_called()

    def test_fixed_allowlist_contains_no_start_deploy_install_or_e2e(self) -> None:
        commands = runner.commands(self.root, self.root / "reports")
        self.assertEqual(set(commands), set(runner.SUITES))
        self.assertEqual(commands["spell"][1:], ["cspell"])
        self.assertTrue(
            all(
                not {"install", "deploy", "start", "e2e"}.intersection(command[1:])
                for command in commands.values()
            )
        )
        self.assertIn("--ignore=apps/backend/tests/e2e", commands["backend"])

    def test_default_python_uses_the_invoking_runtime(self) -> None:
        with patch.object(runner.sys, "executable", str(self.root / "selected-python")):
            command_map = runner.commands(self.root, self.root / "reports")
        self.assertEqual(command_map["backend"][0], str(self.root / "selected-python"))

    def test_pytest_temporary_files_are_confined_to_each_new_run(self) -> None:
        report = self.root / "new run with spaces"
        command_map = runner.commands(self.root, report)
        temporary_paths = []
        for suite in ("backend", "reporting"):
            option = next(
                value for value in command_map[suite] if value.startswith("--basetemp=")
            )
            temporary_path = Path(option.split("=", 1)[1]).resolve()
            self.assertEqual(temporary_path.parent, report.resolve())
            temporary_paths.append(temporary_path)
        self.assertNotEqual(*temporary_paths)
        self.assertFalse(report.exists())

    def test_package_runner_is_resolved_against_child_path_without_cmd_preference(
        self,
    ) -> None:
        selected = str(self.root / "private" / "pnpm.exe")
        with patch.object(runner.shutil, "which", return_value=selected) as which:
            command_map = runner.commands(
                self.root, self.root / "reports", environment={"PATH": "child-path"}
            )
        which.assert_called_once_with("pnpm", path="child-path")
        self.assertEqual(command_map["spell"][0], selected)

    def test_package_manager_mismatch_blocks_all_suites(self) -> None:
        (self.root / "package.json").write_text(
            json.dumps({"packageManager": "pnpm@12.25.1"}), encoding="utf-8"
        )
        with (
            patch.object(runner, "execute_check") as execute,
            self.assertRaisesRegex(ValueError, "Select pnpm 12.25.1"),
        ):
            self.run_selected(["ruff"])
        execute.assert_not_called()
        runner.validate_tool_versions(self.root, {"pnpm": "12.25.1"})

    def test_package_manager_version_probe_cannot_auto_switch_from_workspace(
        self,
    ) -> None:
        with (
            patch.object(runner.shutil, "which", side_effect=lambda name, **_: name),
            patch.object(
                runner.subprocess,
                "run",
                return_value=SimpleNamespace(returncode=0, stdout="12.25.1\n"),
            ) as execute,
        ):
            versions = actual_tool_versions(self.root, "python", {"PATH": "private"})
        self.assertEqual(versions["pnpm"], "12.25.1")
        self.assertEqual(execute.call_args.kwargs["cwd"], tempfile.gettempdir())
        self.assertNotEqual(execute.call_args.kwargs["cwd"], self.root)

    @unittest.skipUnless(sys.platform == "win32", "Private Windows native selection")
    def test_existing_private_pnpm_matches_root_manifest_pin(self) -> None:
        (self.root / "package.json").write_text(
            json.dumps({"packageManager": "pnpm@12.25.1"}), encoding="utf-8"
        )
        selected = self.root / ".local/tools/pnpm-12.25.1/native"
        selected.mkdir(parents=True)
        (selected / "pnpm.exe").touch()
        self.assertEqual(runner.selected_pnpm_directory(self.root), selected)
        (selected / "pnpm.exe").unlink()
        self.assertIsNone(runner.selected_pnpm_directory(self.root))

    def test_mismatched_runtime_pin_blocks_before_any_suite(self) -> None:
        (self.root / ".python-version").write_text("3.15.2", encoding="utf-8")
        with (
            patch.object(runner, "execute_check") as execute,
            self.assertRaisesRegex(ValueError, "Select python >= 3.15.2"),
        ):
            self.run_selected(["ruff"])
        execute.assert_not_called()

    def test_matching_runtime_pins_are_accepted(self) -> None:
        (self.root / ".python-version").write_text("3.15.2", encoding="utf-8")
        (self.root / ".node-version").write_text("26.13.1", encoding="utf-8")
        runner.validate_tool_versions(
            self.root, {"python": "Python 3.15.2", "node": "v26.13.1"}
        )
        runner.validate_tool_versions(
            self.root, {"python": "Python 3.15.2", "node": "v26.15.1"}
        )

    def test_unknown_suite_is_rejected_without_execution(self) -> None:
        with (
            patch.object(runner, "execute_check") as execute,
            self.assertRaises(ValueError),
        ):
            self.run_selected(["arbitrary-command"])
        execute.assert_not_called()

    def test_spell_always_runs_first_and_selectors_are_deduplicated(self) -> None:
        with patch.object(
            runner, "execute_check", return_value=(0, "clean")
        ) as execute:
            outcome = self.run_selected(["lint", "spell", "lint", "build"])
        self.assertEqual(
            [check["suite"] for check in outcome["checks"]], ["spell", "lint", "build"]
        )
        self.assertEqual(execute.call_count, 3)

    def test_spell_failure_blocks_dependent_suites(self) -> None:
        with patch.object(
            runner, "execute_check", return_value=(1, "Spelling failure")
        ) as execute:
            outcome = self.run_selected(["lint", "unit"])
        self.assertEqual(
            [check["status"] for check in outcome["checks"]],
            ["FAILED", "BLOCKED", "BLOCKED"],
        )
        execute.assert_called_once()

    def test_nonzero_exit_is_recorded_as_failure(self) -> None:
        with patch.object(
            runner, "execute_check", side_effect=[(0, "clean"), (7, "type errors")]
        ):
            outcome = self.run_selected(["type-check"])
        case = outcome["checks"][-1]
        self.assertEqual((case["status"], case["exit_code"]), ("FAILED", 7))
        manifest = json.loads(
            Path(outcome["manifests"][-1]).read_text(encoding="utf-8")
        )
        self.assertEqual(manifest["results"][0]["exit_code"], 7)

    def test_unavailable_prerequisite_is_blocked(self) -> None:
        with patch.object(runner, "execute_check", return_value=(None, "Unavailable")):
            outcome = self.run_selected(["ruff"])
        self.assertTrue(
            all(check["status"] == "BLOCKED" for check in outcome["checks"])
        )

    def test_moving_workspace_retains_exit_but_blocks_current_verification(
        self,
    ) -> None:
        changed = {**self.context, "workspace_fingerprint": "changed-source"}
        with (
            patch.object(
                runner,
                "current_context",
                side_effect=[self.context, self.context, self.context, changed],
            ),
            patch.object(runner, "execute_check", return_value=(0, "clean")),
        ):
            outcome = self.run_selected(["ruff"])
        self.assertEqual(outcome["checks"][-1]["status"], "BLOCKED")
        imported = audit.load_results(Path(outcome["manifests"][-1]), changed)
        self.assertEqual(imported[0]["recorded_status"], "PASSED")
        self.assertEqual(imported[0]["status"], "BLOCKED")

    def test_logs_are_redacted_and_not_counted_as_individual_test_cases(self) -> None:
        with patch.object(
            runner,
            "execute_check",
            return_value=(
                0,
                "Authorization: Bearer example-token\npassword=example-password",
            ),
        ):
            outcome = self.run_selected(["lint"])
        log = (Path(outcome["run_dir"]) / "lint.log").read_text(encoding="utf-8")
        self.assertNotIn("example-token", log)
        self.assertNotIn("example-password", log)
        results = audit.load_results(Path(outcome["manifests"][-1]), self.context)
        self.assertEqual(audit.summary(results)["total_recorded_cases"], 0)
        self.assertEqual(audit.summary(results)["total_recorded_commands"], 1)

    def test_missing_executable_is_not_installed(self) -> None:
        with (
            patch.object(runner.shutil, "which", return_value=None),
            patch.object(runner.subprocess, "run") as execute,
        ):
            exit_code, detail = runner.execute_check(
                ["missing-validator"], self.root, 10
            )
        self.assertIsNone(exit_code)
        self.assertIn("not installed", detail)
        execute.assert_not_called()

    def test_color_overrides_are_removed_and_runtime_path_is_local_to_children(
        self,
    ) -> None:
        parent = {
            "NO_COLOR": "1",
            "FORCE_COLOR": "1",
            "PATH": "original",
            "SOCIONAI_ENV_FILE": "parent-config",
            "GIT_CONFIG_VALUE_0": "",
        }
        with patch.object(runner.os, "environ", parent):
            environment = runner.child_environment(self.root / "node")
            self.assertNotIn("NO_COLOR", environment)
            self.assertNotIn("FORCE_COLOR", environment)
            self.assertNotIn("SOCIONAI_ENV_FILE", environment)
            self.assertEqual(environment["GIT_CONFIG_VALUE_0"], "")
            self.assertEqual(environment["PNPM_CONFIG_PM_ON_FAIL"], "ignore")
            self.assertTrue(environment["PATH"].startswith(str(self.root / "node")))
            self.assertEqual(runner.os.environ["PATH"], "original")
        self.assertEqual(parent["GIT_CONFIG_VALUE_0"], "")

    def test_python_override_and_evidence_use_requested_runtime_and_run_directory(
        self,
    ) -> None:
        selected_python = self.root / "runtime" / "python.exe"
        command_map = runner.commands(self.root, self.root / "reports", selected_python)
        self.assertEqual(
            command_map["backend"][:3], [str(selected_python), "-m", "pytest"]
        )
        self.assertEqual(command_map["ruff"][:3], [str(selected_python), "-m", "ruff"])
        for suite in ("backend", "reporting"):
            command = command_map[suite]
            self.assertEqual(command[command.index("-p") + 1], "no:cacheprovider")
            self.assertFalse(any("cache_dir=" in argument for argument in command))
            self.assertIn(
                f"--junitxml={self.root / 'reports' / (suite + '-junit.xml')}",
                command,
            )


class ReusedPortalBuildRunnerTests(unittest.TestCase):
    """Use real temporary portal proof while mocking only platform execution."""

    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        (self.root / ".node-version").write_text("26.13.1", encoding="utf-8")
        (self.root / "package.json").write_text(
            '{"packageManager":"pnpm@12.25.1"}', encoding="utf-8"
        )
        for app in proof.APPLICATIONS:
            directory = self.root / "apps" / app
            for folder in ("src", ".next/server", ".next/static"):
                (directory / folder).mkdir(parents=True, exist_ok=True)
            (directory / "src/page.tsx").write_text("portal", encoding="utf-8")
            for name, value in (
                ("BUILD_ID", app + "-original"),
                ("server/page.js", "server"),
                ("static/client.js", "client"),
            ):
                (directory / ".next" / name).write_text(value, encoding="utf-8")
        self.versions = {
            "python": "Python 3.15.2",
            "node": "v26.13.1",
            "pnpm": "12.25.1",
        }
        self.addCleanup(patch.stopall)
        patch.object(proof, "_source_inventory", side_effect=self.inventory).start()
        patch.object(runner, "current_context", side_effect=self.context).start()
        patch.object(runner, "tool_versions", return_value=self.versions).start()
        self.writer = patch.object(runner, "write_build_context").start()
        patch("builtins.print").start()
        environment = {
            key: value
            for key, value in proof.DEFAULT_BUILD_PROFILE.items()
            if value is not None
        }
        self.original_context = {
            **self.context(self.root),
            "run_id": "original-full-build",
        }
        self.marker = proof.write_build_context(
            self.root,
            self.original_context,
            self.versions,
            proof.compile_input_context(self.root, environment),
            environment,
        )
        self.original_marker = self.marker.read_bytes()

    def inventory(self, root: Path) -> list[str]:
        return sorted(
            path.relative_to(root).as_posix()
            for path in root.rglob("*")
            if path.is_file()
            and not {".next", ".local", "reports", "dist"}.intersection(
                path.relative_to(root).parts
            )
        )

    def context(self, root: Path) -> dict:
        return {
            "workspace_fingerprint": proof.current_workspace_fingerprint(root),
            "environment": "DEV",
            "git_commit": "fixture",
        }

    def run_build(self, reuse: bool = True) -> tuple[dict, dict]:
        outcome = runner.run_checks(
            self.root, self.root / "reports", ["build"], 30, reuse_portal_builds=reuse
        )
        manifest = json.loads(
            Path(outcome["manifests"][-1]).read_text(encoding="utf-8")
        )
        return outcome, manifest

    def test_reuse_checks_real_proof_before_and_after_actual_mobile_command(
        self,
    ) -> None:
        with patch.object(
            runner, "verify_build_context", wraps=proof.verify_build_context
        ) as verify:

            def execute(command: list[str], *args: object) -> tuple[int, str]:
                if "--filter" in command:
                    self.assertEqual(verify.call_count, 1)
                    self.assertEqual(command[1:], ["--filter", "mobile", "build"])
                    generated = self.root / "apps/mobile/dist/metadata.json"
                    generated.parent.mkdir(parents=True)
                    generated.write_text("fresh mocked export", encoding="utf-8")
                return 0, "clean"

            with patch.object(runner, "execute_check", side_effect=execute) as executed:
                outcome, manifest = self.run_build()
        self.assertEqual(verify.call_count, 2)
        self.assertEqual(executed.call_count, 2)
        self.assertEqual(outcome["checks"][-1]["status"], "PASSED")
        result = manifest["results"][0]
        self.assertEqual(result["command"][1:], ["--filter", "mobile", "build"])
        self.assertEqual(
            result["method"],
            "existing portal input/asset/tool verification and fresh mobile export",
        )
        self.assertEqual(
            result["portal_verification"],
            {"before": "PASSED", "after": "PASSED", "mobile_export_executed": True},
        )
        self.assertEqual(
            result["portal_build_evidence"]["original_provenance"],
            self.original_context,
        )
        self.assertEqual(
            result["portal_build_evidence"]["payload_sha256"],
            json.loads(self.original_marker)["payload_sha256"],
        )
        self.assertEqual(self.marker.read_bytes(), self.original_marker)
        self.writer.assert_not_called()

    def test_missing_or_stale_portal_proof_blocks_before_mobile_execution(self) -> None:
        for mutation in ("missing", "input", "asset"):
            with self.subTest(mutation=mutation):
                source = self.root / "apps/admin-portal/src/page.tsx"
                asset = self.root / "apps/admin-portal/.next/static/client.js"
                if mutation == "missing":
                    self.marker.unlink()
                elif mutation == "input":
                    source.write_text("changed", encoding="utf-8")
                else:
                    asset.write_text("changed", encoding="utf-8")
                with patch.object(
                    runner, "execute_check", return_value=(0, "spell clean")
                ) as executed:
                    outcome, manifest = self.run_build()
                self.assertEqual(outcome["checks"][-1]["status"], "BLOCKED")
                self.assertIsNone(outcome["checks"][-1]["exit_code"])
                executed.assert_called_once()
                self.assertFalse(
                    manifest["results"][0]["portal_verification"][
                        "mobile_export_executed"
                    ]
                )
                self.marker.write_bytes(self.original_marker)
                source.write_text("portal", encoding="utf-8")
                asset.write_text("client", encoding="utf-8")
        self.writer.assert_not_called()

    def test_mobile_failure_stays_failed_and_still_rechecks_portals(self) -> None:
        with (
            patch.object(
                runner, "verify_build_context", wraps=proof.verify_build_context
            ) as verify,
            patch.object(
                runner,
                "execute_check",
                side_effect=[(0, "spell"), (7, "mobile failed")],
            ),
        ):
            outcome, manifest = self.run_build()
        self.assertEqual(verify.call_count, 2)
        self.assertEqual(
            (outcome["checks"][-1]["status"], outcome["checks"][-1]["exit_code"]),
            ("FAILED", 7),
        )
        self.assertEqual(manifest["results"][0]["exit_code"], 7)
        self.writer.assert_not_called()

    def test_post_export_asset_tampering_blocks_even_when_mobile_exits_zero(
        self,
    ) -> None:
        def execute(command: list[str], *args: object) -> tuple[int, str]:
            if "--filter" in command:
                (self.root / "apps/admin-portal/.next/static/client.js").write_text(
                    "tampered", encoding="utf-8"
                )
            return 0, "clean"

        with patch.object(runner, "execute_check", side_effect=execute):
            outcome, manifest = self.run_build()
        self.assertEqual(outcome["checks"][-1]["status"], "BLOCKED")
        self.assertEqual(
            manifest["results"][0]["portal_verification"]["after"], "BLOCKED"
        )
        self.assertEqual(self.marker.read_bytes(), self.original_marker)

    def test_valid_proof_replacement_during_export_is_rejected(self) -> None:
        original = proof.verify_build_context(
            self.root, self.context(self.root)["workspace_fingerprint"]
        )
        replacement = {**original, "payload_sha256": "different-valid-proof"}
        with (
            patch.object(
                runner, "verify_build_context", side_effect=[original, replacement]
            ),
            patch.object(runner, "execute_check", return_value=(0, "clean")),
        ):
            outcome, _ = self.run_build()
        self.assertEqual(outcome["checks"][-1]["status"], "BLOCKED")
        self.writer.assert_not_called()

    def test_source_drift_blocks_even_when_reused_compile_inputs_are_unchanged(
        self,
    ) -> None:
        def execute(command: list[str], *args: object) -> tuple[int, str]:
            if "--filter" in command:
                directory = self.root / "docs"
                directory.mkdir()
                (directory / "changed.md").write_text("source moved", encoding="utf-8")
            return 0, "clean"

        with patch.object(runner, "execute_check", side_effect=execute):
            outcome, manifest = self.run_build()
        self.assertEqual(outcome["checks"][-1]["status"], "BLOCKED")
        self.assertNotEqual(
            manifest["provenance"]["workspace_fingerprint_before"],
            manifest["provenance"]["workspace_fingerprint_after"],
        )
        self.assertEqual(
            manifest["results"][0]["portal_verification"]["after"], "PASSED"
        )
        self.writer.assert_not_called()

    def test_default_build_executes_full_command_and_writes_new_portal_proof(
        self,
    ) -> None:
        with (
            patch.object(runner, "verify_build_context") as verify,
            patch.object(
                runner, "execute_check", return_value=(0, "clean")
            ) as executed,
        ):
            outcome, manifest = self.run_build(reuse=False)
        self.assertEqual(
            executed.call_args.args[0][1:],
            [
                "--workspace-concurrency=1",
                "--filter",
                "admin-portal",
                "--filter",
                "customer-portal",
                "--filter",
                "partner-portal",
                "run",
                "build",
            ],
        )
        self.assertEqual(outcome["checks"][-1]["status"], "PASSED")
        self.assertNotIn("method", manifest["results"][0])
        self.writer.assert_called_once()
        verify.assert_not_called()

    def test_spell_failure_still_prevents_reuse_and_mobile_export(self) -> None:
        with (
            patch.object(runner, "verify_build_context") as verify,
            patch.object(
                runner, "execute_check", return_value=(1, "spell failed")
            ) as executed,
        ):
            outcome, _ = self.run_build()
        executed.assert_called_once()
        verify.assert_not_called()
        self.assertEqual(outcome["checks"][-1]["status"], "BLOCKED")

    def test_cli_reuse_is_optional_and_keeps_all_default_suites(self) -> None:
        for extra, expected in (([], False), (["--reuse-portal-builds"], True)):
            with (
                patch.object(sys, "argv", ["run_platform_checks.py", *extra]),
                patch.object(runner, "run_checks", return_value={"checks": []}) as run,
            ):
                self.assertEqual(runner.main(), 0)
            self.assertEqual(run.call_args.kwargs["reuse_portal_builds"], expected)
            self.assertEqual(
                run.call_args.args[2],
                [suite for suite in runner.SUITES if suite != "unit"],
            )


if __name__ == "__main__":
    unittest.main()
