"""Regression tests for honest audit evidence and standalone report generation."""

from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location(
    "platform_audit", Path(__file__).resolve().parents[1] / "platform_audit.py"
)
assert SPEC is not None and SPEC.loader is not None
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


class AuditEvidenceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.context = {
            "environment": "DEV",
            "git_commit": "abc123",
            "workspace_fingerprint": "source-v1",
            "run_id": "run-one",
            "started_at": "2026-01-01T00:00:00+00:00",
            "completed_at": "2026-01-01T00:00:01+00:00",
        }
        self.case = {
            "application": "backend",
            "module": "identity",
            "category": "unit",
            "suite": "auth",
            "name": "login",
            "status": "PASSED",
            "duration_seconds": 1,
        }

    def manifest(self, context: dict | None = None, cases: list | None = None) -> Path:
        path = self.root / "results.json"
        path.write_text(
            json.dumps(
                {
                    "provenance": context or self.context,
                    "results": cases if cases is not None else [self.case],
                }
            ),
            encoding="utf-8",
        )
        return path

    def test_empty_evidence_never_implies_pass(self) -> None:
        self.assertEqual(audit.load_results(self.manifest(cases=[]), self.context), [])
        self.assertIsNone(audit.summary([])["pass_percentage"])
        self.assertEqual(audit.summary([])["total_recorded_cases"], 0)

    def test_mismatched_commit_is_rejected(self) -> None:
        context = {**self.context, "git_commit": "old-commit"}
        with self.assertRaisesRegex(ValueError, "git_commit"):
            audit.load_results(self.manifest(context), self.context)

    def test_mismatched_source_is_rejected(self) -> None:
        context = {**self.context, "workspace_fingerprint": "old-source"}
        with self.assertRaisesRegex(ValueError, "workspace_fingerprint"):
            audit.load_results(self.manifest(context), self.context)

    def test_changing_workspace_preserves_outcome_but_blocks_current_verification(
        self,
    ) -> None:
        context = {
            **self.context,
            "workspace_fingerprint_before": "old-source",
            "workspace_fingerprint_after": "source-v1",
        }
        result = audit.load_results(self.manifest(context), self.context)[0]
        self.assertEqual(result["recorded_status"], "PASSED")
        self.assertEqual(result["status"], "BLOCKED")
        self.assertIn("Workspace changed", result["details"])

    def test_missing_run_identity_is_rejected(self) -> None:
        context = {**self.context, "run_id": ""}
        with self.assertRaisesRegex(ValueError, "run_id"):
            audit.load_results(self.manifest(context), self.context)

    def test_naive_and_reversed_timestamps_are_rejected(self) -> None:
        for timestamp in ("2026-01-01T00:00:01", "2025-12-31T23:59:59+00:00"):
            context = {**self.context, "completed_at": timestamp}
            with self.subTest(timestamp=timestamp), self.assertRaises(ValueError):
                audit.load_results(self.manifest(context), self.context)

    def test_unknown_status_and_invalid_duration_are_rejected(self) -> None:
        for updates in (
            {"status": "SUCCESS"},
            {"duration_seconds": -1},
            {"duration_seconds": float("nan")},
        ):
            with self.subTest(updates=updates), self.assertRaises(ValueError):
                audit.load_results(
                    self.manifest(cases=[{**self.case, **updates}]), self.context
                )

    def test_case_cannot_override_environment(self) -> None:
        case = {**self.case, "environment": "PROD"}
        result = audit.load_results(self.manifest(cases=[case]), self.context)[0]
        self.assertEqual(result["environment"], "DEV")

    def test_common_credentials_are_redacted_before_json_or_html(self) -> None:
        case = {
            **self.case,
            "details": 'Authorization: Bearer example-token; password="example-password" https://user:example-value@host/path',
        }
        result = audit.load_results(self.manifest(cases=[case]), self.context)[0]
        self.assertNotIn("example-token", result["details"])
        self.assertNotIn("example-password", result["details"])
        self.assertNotIn("example-value", result["details"])
        self.assertIn("[REDACTED]", result["details"])

    def test_failure_skip_and_block_are_preserved(self) -> None:
        cases = [
            {**self.case, "name": status, "status": status}
            for status in ("FAILED", "ERROR", "SKIPPED", "BLOCKED")
        ]
        results = audit.load_results(self.manifest(cases=cases), self.context)
        self.assertEqual(
            [case["status"] for case in results],
            ["FAILED", "ERROR", "SKIPPED", "BLOCKED"],
        )
        self.assertEqual(audit.summary(results)["pass_percentage"], 0)

    def test_absent_environments_are_not_tested(self) -> None:
        results = audit.load_results(self.manifest(), self.context)
        comparison = audit.environment_comparison(results)[0]
        self.assertEqual(
            (comparison["DEV"], comparison["QA"], comparison["PROD"]),
            ("PASSED", "NOT TESTED", "NOT TESTED"),
        )

    def test_duplicate_environment_case_is_rejected(self) -> None:
        results = audit.load_results(
            self.manifest(cases=[self.case, self.case]), self.context
        )
        with self.assertRaisesRegex(ValueError, "duplicate"):
            audit.environment_comparison(results)

    def test_junit_parses_individual_nested_cases(self) -> None:
        path = self.root / "junit.xml"
        path.write_text(
            '<testsuites><testsuite><testcase name="pass"/><testcase name="fail"><failure message="bad"/></testcase><testcase name="skip"><skipped/></testcase><testsuite><testcase name="error"><error>broken</error></testcase></testsuite></testsuite></testsuites>',
            encoding="utf-8",
        )
        cases = audit.parse_junit(path, {})
        self.assertEqual(
            [case["status"] for case in cases], ["PASSED", "FAILED", "SKIPPED", "ERROR"]
        )

    def test_changed_artifact_is_rejected(self) -> None:
        path = self.manifest(cases=[])
        artifact = self.root / "junit.xml"
        artifact.write_text("<testsuite/>", encoding="utf-8")
        payload = json.loads(path.read_text(encoding="utf-8"))
        payload["artifacts"] = [
            {"format": "junit", "path": "junit.xml", "sha256": "wrong"}
        ]
        path.write_text(json.dumps(payload), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "digest"):
            audit.load_results(path, self.context)

    def test_flaky_browser_case_is_not_counted_as_pass(self) -> None:
        path = self.root / "playwright.json"
        payload = {
            "suites": [
                {
                    "title": "suite",
                    "specs": [
                        {
                            "title": "login",
                            "tests": [
                                {
                                    "status": "flaky",
                                    "results": [{"duration": 1000}, {"duration": 2000}],
                                }
                            ],
                        }
                    ],
                }
            ]
        }
        path.write_text(json.dumps(payload), encoding="utf-8")
        case = audit.parse_playwright(path, {})[0]
        self.assertEqual(case["status"], "FAILED")
        self.assertEqual(case["duration_seconds"], 3)

    def test_html_escapes_evidence_and_contains_accessible_filters(self) -> None:
        document = audit.render_report(
            "<script>alert(1)</script>",
            {"provenance": {**self.context, "dirty": True}, "generated_at": "now"},
            [
                (
                    "Test",
                    audit.table(
                        [{"details": '<img src=x onerror="alert(1)">'}], ["details"]
                    ),
                )
            ],
        )
        self.assertNotIn("<img src=x", document)
        self.assertNotIn("<script>alert(1)</script>", document)
        self.assertIn("&lt;script&gt;", document)
        self.assertIn("<label>Status", document)
        self.assertIn("<details>", document)

    def test_no_prompt_is_fully_verified_without_workflow_verification(
        self,
    ) -> None:
        rows = audit.prompt_matrix(self.root, [])
        self.assertEqual(len(rows), 32)
        self.assertTrue(all(row["status"] == "NOT TESTED" for row in rows))
        self.assertTrue(
            all(
                row["classification"] != "Fully Implemented and Verified"
                for row in rows
            )
        )
        self.assertTrue(all(not row["classification_final"] for row in rows))

    def write_capability_guards(self) -> None:
        billing = self.root / "apps/backend/app/modules/billing/gateways/factory.py"
        billing.parent.mkdir(parents=True)
        billing.write_text(
            'def live_payment():\n    raise BasePlatformException(code="BILLING_PROVIDER_UNAVAILABLE", status_code=503)\n',
            encoding="utf-8",
        )
        for environment, filename in (
            ("QA", "promote-qa.yml"),
            ("PROD", "deploy-prod.yml"),
        ):
            workflow = self.root / ".github/workflows" / filename
            workflow.parent.mkdir(parents=True, exist_ok=True)
            workflow.write_text(
                "steps:\n  - name: Block incomplete remote deployment\n    run: |\n"
                f'      echo "{environment} deployment is BLOCKED. No remote artifact delivery."\n'
                "      exit 1\n",
                encoding="utf-8",
            )

    def test_capability_guards_are_distinct_from_unsafe_source_defects(self) -> None:
        self.write_capability_guards()
        requirements = self.root / "docs/product/PRD.md"
        requirements.parent.mkdir(parents=True)
        requirements.write_text("# Requirements\n", encoding="utf-8")
        blockers = audit.capability_blockers(self.root)
        self.assertEqual(len(blockers), 3)
        self.assertTrue(all(item["status"] == "BLOCKED" for item in blockers))
        self.assertTrue(
            all(item["evidence_kind"] == "Source inspection" for item in blockers)
        )
        self.assertEqual(audit.static_findings(self.root), [])

    def test_passing_safe_refusal_cases_leave_affected_prompts_partial(self) -> None:
        self.write_capability_guards()
        cases = [
            {**self.case, "module": module} for module in ("billing", "platform_ops")
        ]
        rows = audit.prompt_matrix(self.root, cases)
        for number in (15, 31):
            row = rows[number - 1]
            self.assertEqual(row["classification"], "Partially Implemented")
            self.assertFalse(row["classification_final"])
            self.assertEqual(row["status"], "PARTIAL EVIDENCE")
            self.assertTrue(row["capability_blockers"])

    def test_comments_and_unrelated_workflow_failures_do_not_declare_blockers(
        self,
    ) -> None:
        billing = self.root / "apps/backend/app/modules/billing/gateways/factory.py"
        billing.parent.mkdir(parents=True)
        billing.write_text(
            '# BILLING_PROVIDER_UNAVAILABLE status_code=503\ndef live_payment():\n    return "provider-result"\n',
            encoding="utf-8",
        )
        workflow = self.root / ".github/workflows/promote-qa.yml"
        workflow.parent.mkdir(parents=True)
        workflow.write_text(
            "steps:\n  - name: Check tests\n    run: |\n      exit 1\n",
            encoding="utf-8",
        )
        self.assertEqual(audit.capability_blockers(self.root), [])

    def test_removed_guard_does_not_leave_a_stale_capability_blocker(self) -> None:
        self.write_capability_guards()
        billing = self.root / "apps/backend/app/modules/billing/gateways/factory.py"
        billing.write_text(
            'def live_payment():\n    return "provider-result"\n', encoding="utf-8"
        )
        blockers = audit.capability_blockers(self.root)
        self.assertFalse(any(item["module"] == "billing" for item in blockers))
        self.assertEqual(len(blockers), 2)

    def test_capability_blockers_do_not_inflate_test_counts_and_html_is_escaped(
        self,
    ) -> None:
        blocker = {
            "id": "P33-CAP-BILLING",
            "application": "backend",
            "module": "billing",
            "capability": '<img src=x onerror="alert(1)">',
            "status": "BLOCKED",
            "details": "Source-only unavailable capability",
            "evidence_kind": "Source inspection",
        }
        with (
            patch.object(audit, "source_inventory", return_value=[]),
            patch.object(
                audit, "provenance", return_value={**self.context, "dirty": False}
            ),
            patch.object(audit, "capability_blockers", return_value=[blocker]),
        ):
            directory = audit.write_reports(self.root, self.root / "reports", "DEV", [])
        payload = json.loads((directory / "audit.json").read_text(encoding="utf-8"))
        self.assertEqual(payload["summary"]["total_recorded_cases"], 0)
        self.assertEqual(payload["summary"]["counts"], {})
        self.assertEqual(payload["test_results"], [])
        self.assertEqual(payload["capability_blockers"], [blocker])
        report = (directory / "repository-audit.html").read_text(encoding="utf-8")
        self.assertIn("Source-declared capability blockers", report)
        self.assertNotIn('<img src=x onerror="alert(1)">', report)
        self.assertIn("&lt;img", report)

    def test_generation_retains_history_and_writes_all_seven_categories(self) -> None:
        with (
            patch.object(audit, "source_inventory", return_value=[]),
            patch.object(
                audit, "provenance", return_value={**self.context, "dirty": False}
            ),
        ):
            first = audit.write_reports(self.root, self.root / "reports", "DEV", [])
            second = audit.write_reports(self.root, self.root / "reports", "DEV", [])
        self.assertNotEqual(first, second)
        self.assertEqual(len(list(first.glob("*.html"))), 8)
        payload = json.loads((first / "audit.json").read_text(encoding="utf-8"))
        self.assertEqual(
            payload["environment_status"],
            {"DEV": "NOT TESTED", "QA": "NOT TESTED", "PROD": "NOT TESTED"},
        )
        self.assertEqual(payload["test_results"], [])


class DiagnosticRedactionTests(unittest.TestCase):
    def test_bare_session_token_is_removed_without_hiding_versions(self) -> None:
        token = "eyJ" + "a" * 20 + "." + "b" * 30 + "." + "c" * 43
        safe = audit.redact_details("Rejected " + token + "; runtime 3.15.2")
        self.assertNotIn(token, safe)
        self.assertIn("runtime 3.15.2", safe)

    def test_oauth_query_credentials_are_removed(self) -> None:
        safe = audit.redact_details(
            "GET /callback?state=private-nonce&code=private-code&safe=value"
        )
        self.assertNotIn("private-nonce", safe)
        self.assertNotIn("private-code", safe)
        self.assertIn("safe=value", safe)


class AutomationEvidenceClassificationTests(unittest.TestCase):
    def test_automation_cases_are_visible_in_the_marketing_report(self) -> None:
        for classname, fallback in (
            ("tests.test_automation_contracts", "all-backend"),
            ("tests.e2e.test_e2e_automation", "all-backend"),
            ("src/__tests__/automation_workspace.test.tsx", "platform-quality"),
        ):
            with self.subTest(classname=classname):
                self.assertEqual(
                    audit.infer_test_module(classname, fallback), "automation"
                )
        self.assertEqual(
            audit.infer_test_module("tests.test_campaigns", "all-backend"), "campaigns"
        )


if __name__ == "__main__":
    unittest.main()
