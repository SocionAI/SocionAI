"""Verify that browser checks reject stale or altered portal bundles."""

from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location(
    "portal_build_provenance",
    Path(__file__).resolve().parents[1] / "build_provenance.py",
)
assert SPEC is not None and SPEC.loader is not None
proof = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(proof)


class PortalBuildEvidenceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        (self.root / ".node-version").write_text("26.13.1", encoding="utf-8")
        (self.root / "package.json").write_text(
            json.dumps({"packageManager": "pnpm@12.25.1"}), encoding="utf-8"
        )
        for name in (
            "pnpm-lock.yaml",
            "pnpm-workspace.yaml",
            "tsconfig.base.json",
            "turbo.json",
        ):
            (self.root / name).write_text("original", encoding="utf-8")
        for app in proof.APPLICATIONS:
            directory = self.root / "apps" / app / ".next"
            (directory / "static").mkdir(parents=True)
            (directory / "server").mkdir()
            (directory / "BUILD_ID").write_text(app + "-build", encoding="utf-8")
            (directory / "static" / "client.js").write_text("client", encoding="utf-8")
            (directory / "server" / "page.js").write_text("server", encoding="utf-8")
            (directory.parent / "src").mkdir()
            (directory.parent / "src/page.tsx").write_text("portal", encoding="utf-8")
        self.addCleanup(patch.stopall)
        patch.object(proof, "_source_inventory", side_effect=self.inventory).start()
        self.context = {
            "workspace_fingerprint": self.fingerprint(),
            "run_id": "original-build",
        }
        self.versions = {"node": "v26.13.1", "pnpm": "12.25.1"}
        self.build_environment = {
            name: value
            for name, value in proof.DEFAULT_BUILD_PROFILE.items()
            if value is not None
        }

    def inventory(self, root: Path) -> list[str]:
        return sorted(
            path.relative_to(root).as_posix()
            for path in root.rglob("*")
            if path.is_file()
            and not {".next", ".local"}.intersection(path.relative_to(root).parts)
            and not path.name.startswith(".env")
        )

    def fingerprint(self) -> str:
        return proof.current_workspace_fingerprint(self.root)

    def write(self, versions: dict | None = None) -> Path:
        self.context = {**self.context, "workspace_fingerprint": self.fingerprint()}
        return proof.write_build_context(
            self.root,
            self.context,
            self.versions if versions is None else versions,
            proof.compile_input_context(self.root, self.build_environment),
            self.build_environment,
        )

    def verify(self, expected_environment: dict | None = None) -> dict:
        return proof.verify_build_context(
            self.root, self.fingerprint(), expected_environment
        )

    def test_current_complete_bundles_verify(self) -> None:
        self.write()
        payload = self.verify()
        self.assertEqual(set(payload["bundles"]), set(proof.APPLICATIONS))

    def test_changed_asset_is_rejected_even_when_build_id_is_unchanged(self) -> None:
        self.write()
        (self.root / "apps/admin-portal/.next/static/client.js").write_text("changed")
        with self.assertRaisesRegex(ValueError, "assets changed"):
            self.verify()

    def test_next_runtime_route_cache_does_not_change_immutable_build_evidence(
        self,
    ) -> None:
        self.write()
        marker = (self.root / proof.MARKER).read_bytes()
        cache = (
            self.root
            / "apps/admin-portal/.next/server/route-cache/APP_PAGE/key/index.html"
        )
        cache.parent.mkdir(parents=True)
        for content in ("first response", "regenerated response"):
            cache.write_text(content, encoding="utf-8")
            self.assertEqual(self.verify()["provenance"], self.context)
            self.assertEqual((self.root / proof.MARKER).read_bytes(), marker)
        (self.root / "apps/admin-portal/.next/server/page.js").write_text("tampered")
        with self.assertRaisesRegex(ValueError, "assets changed"):
            self.verify()

    def test_old_schema_or_different_exclusion_policy_requires_a_new_build(
        self,
    ) -> None:
        for field, value in (
            ("schema_version", 2),
            ("bundle_hash_policy", "different"),
        ):
            with self.subTest(field=field):
                marker = self.write()
                payload = json.loads(marker.read_text(encoding="utf-8"))
                payload.pop("payload_sha256")
                payload[field] = value
                payload["payload_sha256"] = proof._json_digest(payload)
                marker.write_text(json.dumps(payload), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "old or altered"):
                    self.verify()

    def test_stale_source_and_wrong_runtime_are_rejected(self) -> None:
        self.write()
        with self.assertRaisesRegex(ValueError, "current source"):
            proof.verify_build_context(self.root, "new-source")
        (self.root / ".node-version").write_text("27.0.0")
        with self.assertRaisesRegex(ValueError, "different Node"):
            self.verify()

    def test_incomplete_build_does_not_write_evidence(self) -> None:
        (self.root / "apps/customer-portal/.next/static/client.js").unlink()
        (self.root / "apps/customer-portal/.next/static").rmdir()
        with self.assertRaisesRegex(ValueError, "assets are missing"):
            self.write()
        self.assertFalse((self.root / proof.MARKER).exists())

    def test_missing_or_different_package_manager_evidence_is_rejected(self) -> None:
        for version in (None, "11.25.0"):
            versions = {**self.versions, "pnpm": version}
            self.write(versions)
            with self.assertRaisesRegex(ValueError, "different pnpm"):
                self.verify()

    def test_preview_or_unpinned_package_manager_is_rejected(self) -> None:
        for value in ("pnpm@12", "pnpm@12.25.1-rc.1", "npm@12.25.1", None):
            (self.root / "package.json").write_text(
                json.dumps({"packageManager": value}), encoding="utf-8"
            )
            with self.assertRaisesRegex(ValueError, "exact stable pnpm"):
                proof.package_manager_version(self.root)

    def test_unrelated_changes_keep_original_build_context_and_outputs(self) -> None:
        self.write()
        marker = (self.root / proof.MARKER).read_bytes()
        for name in (
            "docs/guide.md",
            "apps/backend/app/main.py",
            "scripts/testing/fixture.py",
        ):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("changed", encoding="utf-8")
            payload = self.verify()
            self.assertEqual(payload["provenance"], self.context)
            self.assertNotEqual(
                self.fingerprint(), self.context["workspace_fingerprint"]
            )
            self.assertEqual((self.root / proof.MARKER).read_bytes(), marker)

    def test_app_shared_lock_local_env_and_unknown_config_changes_reject(self) -> None:
        for name in (
            "apps/admin-portal/src/page.tsx",
            "apps/customer-portal/src/page.tsx",
            "packages/ui/src/theme.ts",
            "packages/config/tsconfig.json",
            "packages/ts-types/src/index.ts",
            "tests/unit/browser-session-contract.ts",
            "pnpm-lock.yaml",
            "apps/admin-portal/.env.production.local",
            ".env.local",
            "apps/admin-portal/compiler.local.mjs",
            "compiler.config.mjs",
        ):
            with self.subTest(name=name):
                self.write()
                path = self.root / name
                existed = path.exists()
                original = path.read_bytes() if existed else b""
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("changed", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "compile inputs changed"):
                    self.verify()
                if existed:
                    path.write_bytes(original)
                else:
                    path.unlink()

    def test_compile_inputs_must_be_captured_before_unchanged_build(self) -> None:
        before = proof.compile_input_context(self.root, self.build_environment)
        (self.root / "apps/admin-portal/src/page.tsx").write_text("changed")
        with self.assertRaisesRegex(ValueError, "during the build"):
            proof.write_build_context(
                self.root, self.context, self.versions, before, self.build_environment
            )
        self.assertFalse((self.root / proof.MARKER).exists())

    def test_legacy_proof_and_payload_tampering_are_rejected(self) -> None:
        for field in ("compile_inputs", "bundles", "provenance"):
            self.write()
            path = self.root / proof.MARKER
            payload = json.loads(path.read_text(encoding="utf-8"))
            if field == "compile_inputs":
                del payload[field]
            elif field == "bundles":
                payload[field]["admin-portal"]["sha256"] = "tampered"
            else:
                payload[field]["run_id"] = "tampered"
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "old or altered"):
                self.verify()

    def test_build_id_replacement_is_rejected(self) -> None:
        self.write()
        (self.root / "apps/admin-portal/.next/BUILD_ID").write_text("replacement")
        with self.assertRaisesRegex(ValueError, "build was replaced"):
            self.verify()

    def test_runtime_environment_does_not_replace_expected_build_profile(self) -> None:
        self.write()
        with patch.object(
            proof.os,
            "environ",
            {
                **proof.os.environ,
                "API_URL": "http://127.0.0.1:50000",
                "NEXT_PUBLIC_API_URL": "runtime-only",
            },
        ):
            self.verify()

    def test_optional_portal_settings_must_be_unset_in_default_profile(self) -> None:
        variables = (
            "API_INTERNAL_URL",
            "NEXT_PUBLIC_CUSTOMER_PORTAL_URL",
            "NEXT_PUBLIC_PARTNER_PORTAL_URL",
            "NEXT_PUBLIC_SITE_URL",
            "NEXT_PUBLIC_SUPPORT_EMAIL",
            "NEXT_PUBLIC_FACEBOOK_URL",
            "NEXT_PUBLIC_INSTAGRAM_URL",
            "NEXT_PUBLIC_LINKEDIN_URL",
            "NEXT_PUBLIC_X_URL",
            "NEXT_PUBLIC_YOUTUBE_URL",
        )
        (self.root / "apps/admin-portal/src/page.tsx").write_text(
            "\n".join(f"process.env.{name}" for name in variables), encoding="utf-8"
        )
        self.write()
        self.verify()
        for name in variables:
            with self.subTest(name=name):
                self.build_environment[name] = "unexpected"
                self.write()
                with self.assertRaisesRegex(ValueError, "environment differs"):
                    self.verify()
                self.verify({name: "unexpected"})
                del self.build_environment[name]

    def test_different_or_unknown_consumed_build_environment_requires_profile(
        self,
    ) -> None:
        self.build_environment["NEXT_PUBLIC_API_URL"] = "https://example.test"
        self.write()
        with self.assertRaisesRegex(ValueError, "environment differs"):
            self.verify()
        self.verify({"NEXT_PUBLIC_API_URL": "https://example.test"})
        self.build_environment["NEXT_PUBLIC_EXTRA"] = "value"
        self.write()
        with self.assertRaisesRegex(ValueError, "explicit expected build profile"):
            self.verify()
        self.verify(
            {
                "NEXT_PUBLIC_API_URL": "https://example.test",
                "NEXT_PUBLIC_EXTRA": "value",
            }
        )

    def test_referenced_nonpublic_variable_requires_explicit_expected_profile(
        self,
    ) -> None:
        (self.root / "apps/admin-portal/src/page.tsx").write_text(
            "process.env.BUILD_REGION"
        )
        self.build_environment["BUILD_REGION"] = "region-a"
        self.write()
        with self.assertRaisesRegex(ValueError, "explicit expected build profile"):
            self.verify()
        self.verify({"BUILD_REGION": "region-a"})
        with self.assertRaisesRegex(ValueError, "environment differs"):
            self.verify({"BUILD_REGION": "region-b"})

    def test_secret_inputs_are_stored_as_hashes_only(self) -> None:
        secret = "private-build-value-123"
        (self.root / "apps/admin-portal/.env.local").write_text(
            "PRIVATE_VALUE=" + secret
        )
        (self.root / "apps/admin-portal/src/page.tsx").write_text(
            "process.env.PRIVATE_VALUE"
        )
        self.build_environment["PRIVATE_VALUE"] = secret
        marker = self.write()
        self.assertNotIn(secret, marker.read_text(encoding="utf-8"))

    def test_generated_files_do_not_invalidate_compile_inputs(self) -> None:
        self.write()
        for name in (
            "apps/admin-portal/.next/cache/generated",
            "packages/ui/node_modules/dependency/index.js",
            "packages/ui/tsconfig.tsbuildinfo",
        ):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("generated")
        self.verify()

    def test_runtime_root_manifest_changes_invalidate_bundles(self) -> None:
        for name in (
            "prerender-manifest.json",
            "required-server-files.json",
            "package.json",
        ):
            with self.subTest(name=name):
                self.write()
                path = self.root / "apps/admin-portal/.next" / name
                path.write_text("changed")
                with self.assertRaisesRegex(ValueError, "assets changed"):
                    self.verify()
                path.unlink()

    def test_runtime_file_boundaries_cannot_hide_deletion(self) -> None:
        directory = self.root / "apps/admin-portal/.next"
        first = directory / "a"
        second = directory / "b"
        first.write_bytes(b"X")
        second.write_bytes(b"Y")
        original = proof.bundle_digest(directory)
        first.write_bytes(b"Xb\0Y")
        second.unlink()
        self.assertNotEqual(proof.bundle_digest(directory), original)


if __name__ == "__main__":
    unittest.main()
