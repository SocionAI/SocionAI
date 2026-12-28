"""Build three local images sequentially and bind immutable IDs to scoped inputs."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Any

from build_provenance import (
    DEFAULT_BUILD_PROFILE,
    compile_input_context,
    package_manager_version,
)
from platform_audit import provenance, redact_details, source_inventory, utc_now

ROOT = Path(__file__).resolve().parents[2]
MARKER = Path(".local/run/container-build-context.json")
INPUT_LABEL = "com.socionai.build-input-sha256"
TARGETS = {
    "backend": (
        "infrastructure/docker/Dockerfile.backend",
        "socionai/backend:audit-local",
    ),
    "web-admin": (
        "infrastructure/docker/Dockerfile.web-admin",
        "socionai/web-admin:audit-local",
    ),
    "web-customer": (
        "infrastructure/docker/Dockerfile.web-customer",
        "socionai/web-customer:audit-local",
    ),
}
BUILD_ENVIRONMENT = {
    **{
        name: value
        for name, value in DEFAULT_BUILD_PROFILE.items()
        if value is not None
    },
    "NEXT_OUTPUT": "standalone",
    "NEXT_TELEMETRY_DISABLED": "1",
}
BUILD_ARGUMENTS = {
    name: BUILD_ENVIRONMENT[name]
    for name in ("NEXT_PUBLIC_API_URL", "NEXT_PUBLIC_APP_ENV")
}


def digest(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def full_source_context(root: Path) -> dict[str, Any]:
    return provenance(root, source_inventory(root), "DEV")


def declared_versions(root: Path) -> dict[str, str]:
    return {
        "python_pin": (root / ".python-version").read_text(encoding="utf-8").strip(),
        "node_pin": (root / ".node-version").read_text(encoding="utf-8").strip(),
        "pnpm_pin": package_manager_version(root),
    }


def container_input_context(root: Path, target: str) -> dict[str, Any]:
    """Conservatively capture COPY inputs; record hashes rather than secret values."""
    if target not in TARGETS:
        raise ValueError("Unknown container build target.")
    if target == "backend":
        files = {}
        directory = root / "apps/backend"
        if not directory.is_dir():
            raise ValueError("Backend build inputs are missing.")
        # Exclude only recursive rules present in the repository Docker ignore.
        # Keep other copied files conservatively, including unfamiliar local config.
        excluded = {
            "node_modules",
            ".next",
            "dist",
            ".turbo",
            "__pycache__",
            ".pytest_cache",
            ".ruff_cache",
            ".expo",
            "reports",
            "secrets",
            ".aws",
            ".codex",
        }
        for parent, children, names in os.walk(directory):
            children[:] = sorted(
                name for name in children if name.lower() not in excluded
            )
            for name in sorted(names):
                path = Path(parent) / name
                if (
                    name.startswith(".env")
                    or name in {"credentials.json", "token.json"}
                    or path.suffix in {".pem", ".key", ".pfx"}
                ):
                    continue
                if not path.is_file():
                    continue
                if not path.resolve().is_relative_to(root.resolve()):
                    raise ValueError("A build input escapes this workspace.")
                files[path.relative_to(root).as_posix()] = hashlib.sha256(
                    path.read_bytes()
                ).hexdigest()
        context = {"files": files, "environment_sha256": {}, "build_arguments": {}}
        extra = [TARGETS[target][0]]
    else:
        captured = compile_input_context(root, BUILD_ENVIRONMENT)
        context = {
            "files": captured["files"],
            "environment_sha256": captured["environment_sha256"],
            "build_arguments": BUILD_ARGUMENTS.copy(),
        }
        extra = [TARGETS[name][0] for name in ("web-admin", "web-customer")]
    for name in [".dockerignore", *extra]:
        path = root / name
        if not path.is_file():
            raise ValueError("A required Docker build input is missing.")
        context["files"][name] = hashlib.sha256(path.read_bytes()).hexdigest()
        specific = root / (name + ".dockerignore")
        if name != ".dockerignore" and specific.is_file():
            context["files"][name + ".dockerignore"] = hashlib.sha256(
                specific.read_bytes()
            ).hexdigest()
    context["schema_version"] = 1
    context["fingerprint"] = digest(context)
    return context


def verify_container_builds(
    root: Path, image_metadata: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    """Verify existing proof without rewriting it or trusting a mutable image tag."""
    payload = json.loads((root / MARKER).read_text(encoding="utf-8"))
    checksum = payload.pop("payload_sha256", None)
    if payload.get("schema_version") != 1 or checksum != digest(payload):
        raise ValueError("Container build evidence is missing, old or altered.")
    payload["payload_sha256"] = checksum
    if payload["build_environment"] != BUILD_ENVIRONMENT:
        raise ValueError(
            "Container build environment is not the canonical DEV profile."
        )
    if payload["declared_versions"] != declared_versions(root):
        raise ValueError("Container build runtime pins changed; rebuild the images.")
    if set(payload["images"]) != set(TARGETS) or set(image_metadata) != set(TARGETS):
        raise ValueError("All three application image records are required.")
    for target, (_, tag) in TARGETS.items():
        record = payload["images"][target]
        inputs = container_input_context(root, target)
        metadata = image_metadata[target]
        image_id = metadata.get("Id", "")
        labels = metadata.get("Config", {}).get("Labels") or {}
        if (
            record["inputs"] != inputs
            or record["input_sha256"] != inputs["fingerprint"]
        ):
            raise ValueError(
                "Container COPY or compile inputs changed; rebuild the images."
            )
        if (
            record["tag"] != tag
            or not re.fullmatch(r"sha256:[0-9a-f]{64}", image_id)
            or record["image_id"] != image_id
        ):
            raise ValueError("Container image identity changed; rebuild the images.")
        if labels.get(INPUT_LABEL) != record["input_sha256"]:
            raise ValueError("Container image input label is missing or altered.")
    return payload


def build_container_images(root: Path, timeout_seconds: int = 3600) -> Path:
    """Only this real build path may replace proof; every image is built in sequence."""
    run_id = uuid.uuid4().hex
    report = root / "reports/test-reports" / ("container-build-" + run_id)
    report.mkdir(parents=True, exist_ok=False)
    marker = root / MARKER
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.unlink(missing_ok=True)
    environment = os.environ.copy()
    for name in ("NO_COLOR", "FORCE_COLOR"):
        environment.pop(name, None)
    versions = declared_versions(root)
    before = full_source_context(root)
    started = utc_now()
    records = {}
    metadata = {}

    def execute(arguments: list[str], label: str, timeout: int = 60) -> str:
        try:
            result = subprocess.run(
                ["docker", *arguments],
                cwd=root,
                env=environment,
                capture_output=True,
                text=True,
                errors="replace",
                timeout=timeout,
                check=False,
            )
            output = result.stdout + result.stderr
        except subprocess.TimeoutExpired as error:
            output = str(error.stdout or "") + str(error.stderr or "")
            result = None
        (report / (label + ".log")).write_text(
            "\n".join(redact_details(line) for line in output.splitlines()) + "\n",
            encoding="utf-8",
        )
        if result is None or result.returncode:
            raise RuntimeError(
                "Container " + label + " failed; inspect its sanitized build log."
            )
        return result.stdout.strip()

    docker_version = execute(["--version"], "docker-version")
    for target, (dockerfile, tag) in TARGETS.items():
        print(json.dumps({"image": target, "status": "BUILDING"}), flush=True)
        inputs = container_input_context(root, target)
        source_before = full_source_context(root)
        image_started = utc_now()
        command = [
            "build",
            "--file",
            str(root / dockerfile),
            "--tag",
            tag,
            "--label",
            INPUT_LABEL + "=" + inputs["fingerprint"],
        ]
        if target != "backend":
            for name, value in BUILD_ARGUMENTS.items():
                command.extend(("--build-arg", name + "=" + value))
        command.append(str(root))
        execute(command, target + "-build", timeout_seconds)
        if inputs != container_input_context(root, target):
            raise ValueError("Container inputs changed during the actual build.")
        source_after = full_source_context(root)
        if (
            source_before["workspace_fingerprint"]
            != source_after["workspace_fingerprint"]
        ):
            raise ValueError("Full source changed during the actual build.")
        inspected = json.loads(execute(["image", "inspect", tag], target + "-inspect"))
        if not isinstance(inspected, list) or len(inspected) != 1:
            raise ValueError("The newly built image could not be inspected.")
        item = inspected[0]
        if (
            not re.fullmatch(r"sha256:[0-9a-f]{64}", item.get("Id", ""))
            or (item.get("Config", {}).get("Labels") or {}).get(INPUT_LABEL)
            != inputs["fingerprint"]
        ):
            raise ValueError("The newly built image has no matching input label.")
        metadata[target] = item
        records[target] = {
            "tag": tag,
            "image_id": item["Id"],
            "input_sha256": inputs["fingerprint"],
            "inputs": inputs,
            "provenance": source_before,
            "started_at": image_started,
            "completed_at": utc_now(),
            "command": ["docker", *command],
        }
    after = full_source_context(root)
    if before["workspace_fingerprint"] != after["workspace_fingerprint"]:
        raise ValueError("Full source changed during the build sequence.")
    if any(
        record["inputs"] != container_input_context(root, target)
        for target, record in records.items()
    ):
        raise ValueError("Container inputs changed before recording build proof.")
    payload = {
        "schema_version": 1,
        "run_id": run_id,
        "started_at": started,
        "completed_at": utc_now(),
        "provenance": before,
        "declared_versions": versions,
        "tool_versions": {
            "docker_client": docker_version,
            "python_runner": platform.python_version(),
        },
        "build_environment": BUILD_ENVIRONMENT,
        "images": records,
    }
    payload["payload_sha256"] = digest(payload)
    temporary = marker.with_suffix(".tmp")
    temporary.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    temporary.replace(marker)
    try:
        verify_container_builds(root, metadata)
    except (OSError, ValueError, KeyError, TypeError):
        marker.unlink(missing_ok=True)
        raise
    (report / "build-context.json").write_bytes(marker.read_bytes())
    print(
        json.dumps({"status": "PASSED", "proof": str(marker), "report": str(report)}),
        flush=True,
    )
    return marker


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout-seconds", type=int, default=3600)
    arguments = parser.parse_args()
    if arguments.timeout_seconds <= 0:
        parser.error("--timeout-seconds must be positive")
    try:
        build_container_images(ROOT, arguments.timeout_seconds)
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        RuntimeError,
        subprocess.SubprocessError,
    ):
        print(
            "Container build proof was not recorded; inspect the new sanitized build logs.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
