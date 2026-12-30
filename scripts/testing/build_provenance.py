"""Bind browser verification to current portal bundles and source evidence."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any

APPLICATIONS = ("admin-portal", "customer-portal", "partner-portal")
MARKER = Path(".local/run/portal-build-context.json")
BUNDLE_POLICY = "next16-immutable-excluding-server-route-cache-v1"
DEFAULT_BUILD_PROFILE: dict[str, str | None] = {
    "NODE_ENV": "production",
    "NEXT_PUBLIC_API_URL": "http://localhost:8000",
    "NEXT_PUBLIC_APP_ENV": "DEV",
    "NEXT_OUTPUT": None,
    # Optional portal settings are unset in the default DEV build.
    "API_INTERNAL_URL": None,
    "NEXT_PUBLIC_CUSTOMER_PORTAL_URL": None,
    "NEXT_PUBLIC_PARTNER_PORTAL_URL": None,
    "NEXT_PUBLIC_SITE_URL": None,
    "NEXT_PUBLIC_SUPPORT_EMAIL": None,
    "NEXT_PUBLIC_FACEBOOK_URL": None,
    "NEXT_PUBLIC_INSTAGRAM_URL": None,
    "NEXT_PUBLIC_LINKEDIN_URL": None,
    "NEXT_PUBLIC_X_URL": None,
    "NEXT_PUBLIC_YOUTUBE_URL": None,
}
INPUT_DIRECTORIES = (
    "apps/admin-portal",
    "apps/customer-portal",
    "apps/partner-portal",
    "packages",
    "config",
    "configs",
    "patches",
    "tests/unit",
)
GENERATED_DIRECTORIES = {
    ".git",
    ".local",
    ".next",
    ".turbo",
    ".cache",
    ".pytest_cache",
    "node_modules",
    "dist",
    "build",
    "coverage",
    "reports",
    "test-results",
    "playwright-report",
}


def _source_inventory(root: Path) -> list[str]:
    # Lazy import keeps this module usable by isolated tool tests.
    from platform_audit import source_inventory

    return source_inventory(root)


def current_workspace_fingerprint(root: Path) -> str:
    """Independently check the caller's full-source claim using the audit algorithm."""
    digest = hashlib.sha256()
    for name in _source_inventory(root):
        digest.update(name.encode("utf-8"))
        digest.update(b"\0")
        digest.update(hashlib.sha256((root / name).read_bytes()).digest())
    return digest.hexdigest()


def _json_digest(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def compile_input_context(
    root: Path, environment: dict[str, str] | None = None
) -> dict[str, Any]:
    """Capture source, local configuration and environment hashes before compilation.

    Walk the input trees rather than relying on Git alone: ignored local config
    and Next environment files can affect a build. Never serialize their values.
    """
    names: set[str] = set()
    for prefix in INPUT_DIRECTORIES:
        directory = root / prefix
        if not directory.is_dir():
            continue
        for parent, children, files in os.walk(directory):
            children[:] = sorted(
                name for name in children if name.lower() not in GENERATED_DIRECTORIES
            )
            for name in files:
                path = Path(parent) / name
                if not name.endswith(".tsbuildinfo") and path.is_file():
                    names.add(path.relative_to(root).as_posix())
    for path in root.iterdir():
        if path.is_file() and (
            path.suffix
            in {".json", ".yaml", ".yml", ".js", ".mjs", ".cjs", ".ts", ".mts", ".cts"}
            or path.name.startswith((".env", ".babelrc", ".browserslistrc", ".swcrc"))
            or path.name in {".node-version", ".npmrc", ".pnpmfile.cjs"}
        ):
            names.add(path.name)
    files = {}
    consumed_names = set(DEFAULT_BUILD_PROFILE)
    for name in sorted(names):
        content = (root / name).read_bytes()
        files[name] = hashlib.sha256(content).hexdigest()
        if not Path(name).name.startswith(
            ("playwright.config.", "vitest.config.", "jest.config.")
        ) and Path(name).suffix in {
            ".js",
            ".mjs",
            ".cjs",
            ".ts",
            ".mts",
            ".cts",
            ".tsx",
            ".jsx",
        }:
            for direct, indexed in re.findall(
                r"process\.env(?:\.([A-Za-z_][A-Za-z0-9_]*)|\[['\"]([A-Za-z_][A-Za-z0-9_]*)['\"]\])",
                content.decode("utf-8", errors="replace"),
            ):
                consumed_names.add(direct or indexed)
    selected_environment = os.environ if environment is None else environment
    consumed_names.update(
        name for name in selected_environment if name.startswith("NEXT_PUBLIC_")
    )
    environment_hashes = {}
    for name in sorted(consumed_names):
        value = selected_environment.get(name)
        if name == "NODE_ENV" and value is None:
            value = "production"  # Next production builds set this implicitly.
        environment_hashes[name] = _json_digest(value)
    return {
        "schema_version": 1,
        "files": files,
        "fingerprint": _json_digest(files),
        "environment_sha256": environment_hashes,
    }


def package_manager_version(root: Path) -> str:
    """Use the root manifest as the single package manager version authority."""
    manifest = json.loads((root / "package.json").read_text(encoding="utf-8"))
    pin = manifest.get("packageManager")
    match = re.fullmatch(r"pnpm@(\d+\.\d+\.\d+)", pin) if isinstance(pin, str) else None
    if not match:
        raise ValueError(
            "package.json requires an exact stable pnpm packageManager pin."
        )
    return match.group(1)


def bundle_files(directory: Path) -> dict[str, str]:
    """Record immutable output, excluding Next's precisely located runtime cache."""
    if not (directory / "BUILD_ID").is_file():
        raise ValueError("Both portals require a successful production build.")
    # Next reads root manifests (including prerender and required-server-files)
    # at runtime. Hash all root files except known diagnostic traces.
    files = [
        path
        for path in directory.iterdir()
        if path.is_file()
        and path.name not in {"trace", "trace-build", "trace-turbopack"}
    ]
    for name in ("server", "static"):
        parent = directory / name
        if not parent.is_dir():
            raise ValueError("Portal production assets are missing.")
        for base, children, names in os.walk(parent):
            if name == "server" and Path(base) == parent:
                children[:] = [child for child in children if child != "route-cache"]
            files.extend(
                Path(base) / entry for entry in names if (Path(base) / entry).is_file()
            )
    result: dict[str, str] = {}
    for path in sorted(files):
        content_digest = hashlib.sha256()
        with path.open("rb") as source:
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                content_digest.update(chunk)
        result[path.relative_to(directory).as_posix()] = content_digest.hexdigest()
    return result


def _bundle_digest(files: dict[str, str]) -> str:
    digest = hashlib.sha256()
    for name, content_digest in sorted(files.items()):
        digest.update(name.encode("utf-8"))
        digest.update(b"\0")
        digest.update(bytes.fromhex(content_digest))
    return digest.hexdigest()


def bundle_digest(directory: Path) -> str:
    return _bundle_digest(bundle_files(directory))


def write_build_context(
    root: Path,
    context: dict[str, object],
    versions: dict[str, str],
    inputs_before: dict[str, Any],
    environment: dict[str, str] | None = None,
) -> Path:
    """Write after a successful build whose captured compile inputs stayed fixed."""
    if inputs_before != compile_input_context(root, environment):
        raise ValueError("Portal compile inputs changed during the build.")
    if context.get("workspace_fingerprint") != current_workspace_fingerprint(root):
        raise ValueError(
            "Build context does not match the current full source snapshot."
        )
    bundles = {}
    for app in APPLICATIONS:
        directory = root / "apps" / app / ".next"
        files = bundle_files(directory)
        bundles[app] = {
            "build_id": (directory / "BUILD_ID").read_text(encoding="utf-8").strip(),
            "sha256": _bundle_digest(files),
            "files": files,
        }
    payload = {
        "schema_version": 3,
        "bundle_hash_policy": BUNDLE_POLICY,
        "provenance": context,
        "tool_versions": versions,
        "compile_inputs": inputs_before,
        "bundles": bundles,
    }
    payload["payload_sha256"] = _json_digest(payload)
    marker = root / MARKER
    marker.parent.mkdir(parents=True, exist_ok=True)
    temporary = marker.with_suffix(".tmp")
    temporary.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    temporary.replace(marker)
    return marker


def verify_build_context(
    root: Path,
    fingerprint: str,
    expected_environment: dict[str, str | None] | None = None,
) -> dict[str, object]:
    """Check current caller context, compile inputs, immutable outputs and tools."""
    if current_workspace_fingerprint(root) != fingerprint:
        raise ValueError("The caller fingerprint does not match the current source.")
    payload = json.loads((root / MARKER).read_text(encoding="utf-8"))
    checksum = payload.pop("payload_sha256", None)
    if (
        payload.get("schema_version") != 3
        or payload.get("bundle_hash_policy") != BUNDLE_POLICY
        or checksum != _json_digest(payload)
    ):
        raise ValueError("Portal build evidence is old or altered. Run a fresh build.")
    payload["payload_sha256"] = checksum
    node_version = (root / ".node-version").read_text(encoding="utf-8").strip()
    if payload["tool_versions"].get("node", "").removeprefix("v") != node_version:
        raise ValueError(
            "Portal bundles used a different Node runtime. Run a fresh build."
        )
    if payload["tool_versions"].get("pnpm") != package_manager_version(root):
        raise ValueError(
            "Portal bundles used a different pnpm version. Run a fresh build."
        )
    current_inputs = compile_input_context(root)
    recorded_inputs = payload["compile_inputs"]
    if (
        recorded_inputs.get("schema_version") != 1
        or recorded_inputs.get("files") != current_inputs["files"]
        or recorded_inputs.get("fingerprint") != current_inputs["fingerprint"]
    ):
        raise ValueError("Portal compile inputs changed. Run a fresh build.")
    profile = {**DEFAULT_BUILD_PROFILE, **(expected_environment or {})}
    if any(
        not isinstance(name, str)
        or re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name) is None
        or (value is not None and not isinstance(value, str))
        for name, value in profile.items()
    ):
        raise ValueError(
            "Expected build profile must map environment names to strings or null."
        )
    captured_environment = recorded_inputs["environment_sha256"]
    required_names = set(captured_environment) | {
        name for name in profile if name.startswith("NEXT_PUBLIC_")
    }
    if any(name not in profile for name in required_names):
        raise ValueError(
            "A consumed variable requires an explicit expected build profile."
        )
    if captured_environment != {
        name: _json_digest(profile[name]) for name in sorted(required_names)
    }:
        raise ValueError(
            "Portal build environment differs from the expected build profile."
        )
    if set(payload["bundles"]) != set(APPLICATIONS):
        raise ValueError("Both portal build records are required.")
    for app in APPLICATIONS:
        directory = root / "apps" / app / ".next"
        record = payload["bundles"][app]
        if (directory / "BUILD_ID").read_text(encoding="utf-8").strip() != record[
            "build_id"
        ]:
            raise ValueError("A portal build was replaced. Run a fresh verified build.")
        current_files = bundle_files(directory)
        if (
            current_files != record["files"]
            or _bundle_digest(current_files) != record["sha256"]
        ):
            raise ValueError("Portal assets changed after their verified build.")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", required=True)
    parser.add_argument("--fingerprint", required=True)
    parser.add_argument(
        "--expected-build-profile",
        type=Path,
        help="JSON object of expected compile-time environment values (null means unset); independent of runtime service endpoints.",
    )
    args = parser.parse_args()
    try:
        profile = None
        if args.expected_build_profile:
            profile = json.loads(
                args.expected_build_profile.read_text(encoding="utf-8")
            )
            if not isinstance(profile, dict):
                raise ValueError("Expected build profile must be a JSON object.")
        result = verify_build_context(
            Path(__file__).resolve().parents[2], args.fingerprint, profile
        )
    except (OSError, ValueError, KeyError, TypeError):
        raise SystemExit(
            "Portal build evidence is missing, stale or invalid. Run the current build checks first."
        ) from None
    print(json.dumps(result["bundles"], sort_keys=True))


if __name__ == "__main__":
    main()
