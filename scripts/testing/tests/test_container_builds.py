"""Container proof requires real build calls, matching images and unchanged inputs."""

from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1]
with patch.object(sys, "path", [str(SCRIPTS), *sys.path]):
    SPEC = importlib.util.spec_from_file_location(
        "container_build_evidence", SCRIPTS / "build_container_images.py"
    )
    assert SPEC is not None and SPEC.loader is not None
    builds = importlib.util.module_from_spec(SPEC)
    SPEC.loader.exec_module(builds)


class ContainerBuildEvidenceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        files = {
            ".python-version": "3.15.2",
            ".node-version": "26.15.1",
            "package.json": '{"packageManager":"pnpm@12.25.1"}',
            "pnpm-lock.yaml": "lock",
            ".dockerignore": "node_modules/\n.local/\n",
            "apps/backend/app/main.py": "backend",
            "apps/backend/README.md": "backend readme",
            "apps/backend/pyproject.toml": "backend metadata",
            "apps/backend/alembic.ini": "migrations",
            "apps/admin-portal/src/page.tsx": "admin",
            "apps/customer-portal/src/page.tsx": "customer",
            "packages/ui/src/index.tsx": "shared",
            "infrastructure/docker/Dockerfile.backend": "FROM python:3.15.2-slim\nCOPY apps/backend /app/apps/backend",
            "infrastructure/docker/Dockerfile.web-admin": "FROM node:26.15.1-alpine\nCOPY . .",
            "infrastructure/docker/Dockerfile.web-customer": "FROM node:26.15.1-alpine\nCOPY . .",
        }
        for name, value in files.items():
            self.write(name, value)
        self.commands: list[list[str]] = []
        self.images: dict[str, dict] = {}
        self.fail_target: str | None = None
        self.mutate_target: str | None = None
        self.addCleanup(patch.stopall)
        patch.object(
            builds, "full_source_context", side_effect=self.source_context
        ).start()
        patch.object(builds.subprocess, "run", side_effect=self.execute).start()

    def write(self, name: str, value: str) -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value, encoding="utf-8")

    def source_context(self, root: Path) -> dict[str, str]:
        files = {
            path.relative_to(root).as_posix(): hashlib.sha256(
                path.read_bytes()
            ).hexdigest()
            for path in root.rglob("*")
            if path.is_file()
            and not {".local", "reports"}.intersection(path.relative_to(root).parts)
        }
        return {
            "workspace_fingerprint": builds.digest(files),
            "environment": "DEV",
            "git_commit": "fixture",
        }

    def execute(
        self, command: list[str], **kwargs: object
    ) -> subprocess.CompletedProcess:
        self.commands.append(command.copy())
        self.assertEqual(command[0], "docker")
        if command[1:] == ["--version"]:
            return subprocess.CompletedProcess(
                command, 0, "Docker fixture version\n", ""
            )
        if command[1] == "build":
            tag = command[command.index("--tag") + 1]
            target = next(
                name for name, (_, value) in builds.TARGETS.items() if value == tag
            )
            if self.fail_target == target:
                return subprocess.CompletedProcess(command, 1, "", "Build failed")
            label = command[command.index("--label") + 1]
            name, value = label.split("=", 1)
            self.images[target] = {
                "Id": "sha256:" + hashlib.sha256(tag.encode()).hexdigest(),
                "Config": {"Labels": {name: value}},
            }
            if self.mutate_target == target:
                self.write("apps/backend/app/main.py", "changed during compilation")
            return subprocess.CompletedProcess(command, 0, "Built fixture image\n", "")
        if command[1:3] == ["image", "inspect"]:
            target = next(
                name for name, (_, tag) in builds.TARGETS.items() if tag == command[3]
            )
            return subprocess.CompletedProcess(
                command, 0, json.dumps([self.images[target]]), ""
            )
        self.fail("Unexpected Docker action: " + " ".join(command[1:3]))

    def build(self) -> Path:
        with contextlib.redirect_stdout(io.StringIO()):
            return builds.build_container_images(self.root, timeout_seconds=30)

    def test_sequential_actual_build_calls_are_required_before_proof(self) -> None:
        marker = self.build()
        self.assertTrue(marker.is_file())
        commands = [command for command in self.commands if command[1] == "build"]
        self.assertEqual(
            [command[command.index("--tag") + 1] for command in commands],
            [tag for _, tag in builds.TARGETS.values()],
        )
        for command in commands:
            self.assertNotIn("--pull", command)
            self.assertNotIn("run", command)
            self.assertIn("--label", command)
        proof = builds.verify_container_builds(self.root, self.images)
        self.assertEqual(set(proof["images"]), set(builds.TARGETS))
        self.assertEqual(proof["build_environment"]["NEXT_PUBLIC_APP_ENV"], "DEV")
        self.assertEqual(
            proof["build_environment"]["NEXT_PUBLIC_API_URL"], "http://localhost:8000"
        )

    def test_unrelated_source_edits_preserve_original_build_proof(self) -> None:
        marker = self.build()
        original = marker.read_bytes()
        for name in ("docs/guide.md", "scripts/testing/fixture.py"):
            self.write(name, "unrelated change")
            builds.verify_container_builds(self.root, self.images)
            self.assertEqual(marker.read_bytes(), original)

    def test_backend_copied_input_change_is_rejected(self) -> None:
        self.build()
        for name in (
            "apps/backend/app/main.py",
            "apps/backend/README.md",
            "apps/backend/pyproject.toml",
        ):
            path = self.root / name
            original = path.read_text(encoding="utf-8")
            self.write(name, "changed")
            with self.assertRaisesRegex(ValueError, "COPY or compile inputs"):
                builds.verify_container_builds(self.root, self.images)
            self.write(name, original)

    def test_shared_frontend_and_docker_inputs_are_rejected(self) -> None:
        self.build()
        for name in (
            "packages/ui/src/index.tsx",
            "apps/admin-portal/src/page.tsx",
            "pnpm-lock.yaml",
            "infrastructure/docker/Dockerfile.web-customer",
            ".dockerignore",
        ):
            with self.subTest(name=name):
                path = self.root / name
                original = path.read_text(encoding="utf-8")
                self.write(name, "changed")
                with self.assertRaisesRegex(ValueError, "COPY or compile inputs"):
                    builds.verify_container_builds(self.root, self.images)
                self.write(name, original)

    def test_missing_legacy_and_tampered_proof_is_rejected(self) -> None:
        with self.assertRaises(FileNotFoundError):
            builds.verify_container_builds(self.root, {})
        marker = self.build()
        original = marker.read_bytes()
        for mutation in ({"schema_version": 0}, {"run_id": "altered"}):
            payload = json.loads(original)
            payload.update(mutation)
            marker.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "old or altered"):
                builds.verify_container_builds(self.root, self.images)
        marker.write_bytes(original)

    def test_immutable_image_or_label_drift_is_rejected(self) -> None:
        self.build()
        original = json.dumps(self.images)
        self.images["backend"]["Id"] = "sha256:" + "a" * 64
        with self.assertRaisesRegex(ValueError, "identity changed"):
            builds.verify_container_builds(self.root, self.images)
        self.images = json.loads(original)
        self.images["web-admin"]["Config"]["Labels"][builds.INPUT_LABEL] = "wrong"
        with self.assertRaisesRegex(ValueError, "input label"):
            builds.verify_container_builds(self.root, self.images)

    def test_failed_new_build_cannot_leave_or_restamp_old_proof(self) -> None:
        marker = self.build()
        self.fail_target = "backend"
        with self.assertRaisesRegex(RuntimeError, "build failed"):
            self.build()
        self.assertFalse(marker.exists())

    def test_input_mutation_during_build_blocks_proof(self) -> None:
        self.mutate_target = "backend"
        with self.assertRaisesRegex(ValueError, "during the actual build"):
            self.build()
        self.assertFalse((self.root / builds.MARKER).exists())

    def test_generated_backend_files_do_not_force_rebuild(self) -> None:
        self.build()
        self.write("apps/backend/__pycache__/generated.pyc", "generated")
        self.write("apps/backend/reports/generated.json", "generated")
        builds.verify_container_builds(self.root, self.images)

    def test_unfamiliar_backend_copied_configuration_is_included(self) -> None:
        self.build()
        self.write("apps/backend/logs/runtime.json", "copied configuration")
        with self.assertRaisesRegex(ValueError, "COPY or compile inputs"):
            builds.verify_container_builds(self.root, self.images)

    def test_runtime_pin_changes_require_new_build(self) -> None:
        self.build()
        self.write(".python-version", "3.16.0")
        with self.assertRaisesRegex(ValueError, "runtime pins changed"):
            builds.verify_container_builds(self.root, self.images)

    def test_missing_image_record_is_rejected(self) -> None:
        self.build()
        self.images.pop("web-customer")
        with self.assertRaisesRegex(ValueError, "All three"):
            builds.verify_container_builds(self.root, self.images)


if __name__ == "__main__":
    unittest.main()
