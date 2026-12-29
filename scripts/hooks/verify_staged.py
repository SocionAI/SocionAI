"""Validate staged Git blobs without reading replacement working-tree content."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory


class HookFailure(RuntimeError):
    """A required staged check failed or could not run."""


@dataclass(frozen=True)
class StagedFile:
    name: str
    content: bytes


SECRET_PATTERNS = (
    (
        "private key",
        rb"-----BEGIN (?:(?:RSA|EC|DSA|OPENSSH|ENCRYPTED) )?PRIVATE KEY-----",
    ),
    ("PGP private key", rb"-----BEGIN\x20PGP\x20PRIVATE\x20KEY\x20BLOCK-----"),
    ("AWS access key", rb"AKIA[0-9A-Z]{16}"),
    ("GitHub token", rb"ghp_[A-Za-z0-9_]{36,}"),
    ("OpenAI key", rb"sk-proj-[A-Za-z0-9_-]{48,}"),
    ("Google key", rb"AIzaSy[A-Za-z0-9_-]{33}"),
)
TEXT_SUFFIXES = {
    ".py",
    ".json",
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".mjs",
    ".cjs",
    ".md",
    ".txt",
    ".toml",
    ".yaml",
    ".yml",
    ".ps1",
    ".sh",
    ".css",
    ".html",
    ".example",
}


def run_process(
    arguments: list[str], root: Path, content: bytes | None = None
) -> subprocess.CompletedProcess[bytes]:
    """Capture tool diagnostics so credentials and source lines never reach hook logs."""
    try:
        return subprocess.run(
            arguments,
            cwd=root,
            input=content,
            capture_output=True,
            check=False,
            timeout=120,
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise HookFailure(
            "A required local check could not run; no tool was installed."
        ) from error


def git(root: Path, *arguments: str, content: bytes | None = None) -> bytes:
    result = run_process(["git", "-C", str(root), *arguments], root, content)
    if result.returncode:
        raise HookFailure("Git failed while reading the staged index.")
    return result.stdout


def staged_files(root: Path) -> list[StagedFile]:
    actual = Path(
        git(root, "rev-parse", "--show-toplevel").decode("utf-8").rstrip("\r\n")
    )
    if actual.resolve() != root.resolve():
        raise HookFailure("The hook repository root does not match the Git index.")
    names = [
        os.fsdecode(name)
        for name in git(
            root, "diff", "--cached", "--name-only", "-z", "--diff-filter=ACMRT"
        ).split(b"\0")
        if name
    ]
    if not names:
        return []
    entries: dict[str, tuple[bytes, bytes]] = {}
    for entry in git(root, "ls-files", "--stage", "-z").split(b"\0"):
        if not entry:
            continue
        metadata, raw_name = entry.split(b"\t", 1)
        mode, object_id, stage = metadata.split()
        if stage != b"0":
            raise HookFailure("Resolve the unmerged Git index before committing.")
        entries[os.fsdecode(raw_name)] = (mode, object_id)
    object_ids: list[bytes] = []
    for name in names:
        if name not in entries or entries[name][0] not in {b"100644", b"100755"}:
            raise HookFailure("A staged entry is not a supported regular file.")
        object_ids.append(entries[name][1])
    blobs = git(root, "cat-file", "--batch", content=b"\n".join(object_ids) + b"\n")
    result: list[StagedFile] = []
    position = 0
    for name, object_id in zip(names, object_ids, strict=True):
        header_end = blobs.find(b"\n", position)
        if header_end < 0:
            raise HookFailure("Git returned incomplete staged content.")
        header = blobs[position:header_end].split()
        if len(header) != 3 or header[0] != object_id or header[1] != b"blob":
            raise HookFailure("Git did not return the requested staged blob.")
        size = int(header[2])
        position = header_end + 1
        content = blobs[position : position + size]
        if (
            len(content) != size
            or blobs[position + size : position + size + 1] != b"\n"
        ):
            raise HookFailure("Git returned incomplete staged content.")
        result.append(StagedFile(name, content))
        position += size + 1
    return result


def blocked_filename(name: str) -> bool:
    basename = PurePosixPath(name).name.lower()
    if re.fullmatch(r"\.env(?:\.[a-z0-9_-]+)*\.example", basename):
        return False
    if basename == "mcp_config.example.json":
        return False
    return (
        basename == ".env"
        or basename.startswith(".env.")
        or PurePosixPath(basename).suffix in {".pem", ".key", ".cert", ".pfx", ".p12"}
        or basename
        in {"credentials", "credentials.json", "token.json", "mcp_config.json"}
        or bool(re.fullmatch(r"service[-_]account.*\.json", basename))
    )


def validate_content(files: list[StagedFile]) -> list[str]:
    problems: list[str] = []
    for file in files:
        label = json.dumps(file.name, ensure_ascii=False)
        if blocked_filename(file.name):
            problems.append(f"Forbidden credential filename: {label}")
        for category, pattern in SECRET_PATTERNS:
            if re.search(pattern, file.content):
                problems.append(
                    f"Staged {category} detected in {label}; content withheld."
                )
        suffix = PurePosixPath(file.name).suffix.lower()
        try:
            if suffix == ".py":
                compile(file.content, file.name, "exec", dont_inherit=True)
            elif suffix == ".json":
                json.loads(file.content)
        except (SyntaxError, ValueError, UnicodeError):
            problems.append(
                f"Invalid staged {suffix} syntax: {label}; content withheld."
            )
    return problems


def quality_checks(root: Path, files: list[StagedFile]) -> None:
    """Check staged bytes with installed tools; failures and missing tools block."""
    spell_files = [
        file
        for file in files
        if PurePosixPath(file.name).suffix.lower() in TEXT_SUFFIXES
        and PurePosixPath(file.name).name.lower() != "pnpm-lock.yaml"
    ]
    if spell_files:
        if any("\r" in file.name or "\n" in file.name for file in spell_files):
            raise HookFailure(
                "Staged text filenames containing line breaks cannot be safely spell checked."
            )
        version = (root / ".node-version").read_text(encoding="utf-8").strip()
        node = root / ".local" / "tools" / f"node-v{version}-win-x64" / "node.exe"
        if not node.is_file():
            import shutil

            system_node = shutil.which("node")
            if system_node:
                node = Path(system_node)
        spell = root / "node_modules" / "cspell" / "bin.mjs"
        config = root / "cspell.json"
        if not node.is_file() or not spell.is_file() or not config.is_file():
            raise HookFailure(
                "Installed project Node/cSpell configuration is required; no tool was installed."
            )
        observed = run_process([str(node), "--version"], root)
        actual_raw = observed.stdout.decode("utf-8").strip()
        if observed.returncode or not actual_raw.startswith("v"):
            raise HookFailure("The Node runtime failed its version probe.")
        try:
            actual_tuple = tuple(int(p) for p in actual_raw[1:].split("."))
            expected_tuple = tuple(int(p) for p in version.split("."))
        except ValueError as exc:
            raise HookFailure("The Node runtime version could not be parsed.") from exc
        if actual_tuple < expected_tuple:
            raise HookFailure(
                f"The Node runtime ({actual_raw}) is older than .node-version (v{version})."
            )
        with TemporaryDirectory(prefix="socionai-staged-spell-") as directory:
            mirror = Path(directory).resolve()
            spell_paths: list[str] = []
            for file in spell_files:
                relative = PurePosixPath(file.name)
                target = mirror.joinpath(*relative.parts).resolve()
                if (
                    relative.is_absolute()
                    or ".." in relative.parts
                    or "\\" in file.name
                    or ":" in file.name
                    or not target.is_relative_to(mirror)
                    or target == mirror
                    or target.exists()
                ):
                    raise HookFailure(
                        "A staged filename cannot be safely mirrored for spelling checks."
                    )
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(file.content)
                if target.read_bytes() != file.content:
                    raise HookFailure(
                        "A staged spelling copy did not preserve its bytes."
                    )
                spell_paths.append(str(target))
            result = run_process(
                [
                    str(node),
                    str(spell),
                    "lint",
                    "--file-list",
                    "stdin",
                    "--config",
                    str(config),
                    "--no-progress",
                    "--no-cache",
                ],
                root,
                ("\n".join(spell_paths) + "\n").encode("utf-8"),
            )
            if result.returncode:
                raise HookFailure("Staged spelling check failed; diagnostics withheld.")
    for file in files:
        if PurePosixPath(file.name).suffix.lower() != ".py":
            continue
        result = run_process(
            [
                sys.executable,
                "-m",
                "ruff",
                "check",
                "--no-cache",
                "--stdin-filename",
                str(root / file.name),
                "--output-format=json",
                "-",
            ],
            root,
            file.content,
        )
        if result.returncode:
            raise HookFailure(
                f"Staged Python lint failed for {json.dumps(file.name)}; diagnostics withheld."
            )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    try:
        expected = (root / ".python-version").read_text(encoding="utf-8").strip()
        if expected != ".".join(map(str, sys.version_info[:3])):
            raise HookFailure(
                "Use the private Python runtime selected by .python-version."
            )
        files = staged_files(root)
        problems = validate_content(files)
        if problems:
            for problem in problems:
                print(f"[Pre-Commit] {problem}")
            return 1
        quality_checks(root, files)
    except (HookFailure, OSError, ValueError) as error:
        message = (
            str(error)
            if isinstance(error, HookFailure)
            else "Required staged input could not be validated."
        )
        print(f"[Pre-Commit] {message}")
        return 1
    print(
        f"[Pre-Commit] Staged checks passed for {len(files)} file(s). Full release checks remain separate."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
