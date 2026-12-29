"""Real disposable Git indexes and mocked hook children; never execute release suites."""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

ROOT = Path(__file__).resolve().parents[3]
SPEC = importlib.util.spec_from_file_location(
    "socionai_staged_hook", ROOT / "scripts/hooks/verify_staged.py"
)
assert SPEC is not None and SPEC.loader is not None
HOOK = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = HOOK
SPEC.loader.exec_module(HOOK)


def git(root: Path, *arguments: str) -> bytes:
    result = subprocess.run(
        ["git", "-C", str(root), *arguments],
        env={
            key: value
            for key, value in os.environ.items()
            if not key.startswith("GIT_")
        },
        capture_output=True,
        check=True,
        timeout=15,
    )
    return result.stdout


@pytest.fixture
def repository(tmp_path: Path) -> Path:
    root = tmp_path / "repository with spaces"
    root.mkdir()
    git(root, "init")
    git(root, "config", "user.name", "Hook Test")
    git(root, "config", "user.email", "hook@example.com")
    git(root, "config", "commit.gpgsign", "false")
    git(root, "config", "core.autocrlf", "false")
    git(root, "config", "core.hooksPath", str(root / "unused-hooks"))
    return root


def test_git_fixture_cleans_only_the_child_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    parent_environment = {
        "PATH": os.environ.get("PATH", ""),
        "PRESERVE_PARENT": "unchanged",
        "GIT_CONFIG_COUNT": "1",
        "GIT_CONFIG_KEY_0": "safe.directory",
        "GIT_CONFIG_VALUE_0": "",
        "GIT_DIR": "parent-repository",
        "GIT_INDEX_FILE": "parent-index",
    }
    before = parent_environment.copy()
    observed: list[dict[str, str]] = []

    def child(
        arguments: list[str], **options: object
    ) -> subprocess.CompletedProcess[bytes]:
        environment = options["env"]
        assert isinstance(environment, dict)
        observed.append(environment)
        return subprocess.CompletedProcess(arguments, 0, b"", b"")

    # Replacing this Python mapping does not mutate native Windows environment entries.
    monkeypatch.setattr(os, "environ", parent_environment)
    monkeypatch.setattr(subprocess, "run", child)
    assert git(tmp_path, "init") == b""
    assert observed == [{"PATH": before["PATH"], "PRESERVE_PARENT": "unchanged"}]
    assert parent_environment == before


def stage(root: Path, name: str, content: bytes) -> Path:
    target = root / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    git(root, "add", "--force", "--", name)
    return target


def test_scanner_source_is_safe_and_pgp_private_headers_are_blocked() -> None:
    source = (ROOT / "scripts/hooks/verify_staged.py").read_bytes()
    assert HOOK.validate_content([HOOK.StagedFile("scanner.py", source)]) == []
    header = b"-----BEGIN " + b"PGP PRIVATE KEY BLOCK-----"
    problems = HOOK.validate_content([HOOK.StagedFile("payload.txt", header)])
    assert len(problems) == 1
    assert "PGP private key" in problems[0]


@pytest.mark.parametrize(
    ("name", "invalid", "valid"),
    [
        ("staged.py", b"def invalid(:\n", b"value = 1\n"),
        ("staged.json", b'{"invalid": }', b'{"valid": true}'),
    ],
)
def test_unstaged_fix_cannot_hide_invalid_index_content(
    repository: Path, name: str, invalid: bytes, valid: bytes
) -> None:
    target = stage(repository, name, invalid)
    target.write_bytes(valid)
    files = HOOK.staged_files(repository)
    assert files[0].content == invalid
    assert HOOK.validate_content(files)
    assert target.read_bytes() == valid


@pytest.mark.parametrize(
    ("name", "valid", "invalid"),
    [
        ("staged.py", b"value = 1\n", b"def invalid(:\n"),
        ("staged.json", b'{"valid": true}', b'{"invalid": }'),
    ],
)
def test_unstaged_invalid_edit_does_not_replace_valid_index_content(
    repository: Path, name: str, valid: bytes, invalid: bytes
) -> None:
    stage(repository, name, valid).write_bytes(invalid)
    assert HOOK.validate_content(HOOK.staged_files(repository)) == []


def test_whitespace_and_unicode_filenames_use_unquoted_index_bytes(
    repository: Path,
) -> None:
    names = ["nested/naïve file.py", "another folder/配置.json"]
    for name in names:
        stage(repository, name, b"{}")
    files = HOOK.staged_files(repository)
    assert {file.name for file in files} == set(names)
    assert HOOK.validate_content(files) == []


@pytest.mark.parametrize(
    "name",
    [
        "apps/backend/.env",
        "apps/backend/.env.qa",
        "nested/credentials.json",
        "nested/token.json",
        "nested/service-account-prod.json",
        "nested/.aws/credentials",
        "nested/mcp_config.json",
        "nested/private.key",
    ],
)
def test_nested_credential_files_are_blocked(repository: Path, name: str) -> None:
    stage(repository, name, b"{}")
    assert any(
        "Forbidden credential filename" in item
        for item in HOOK.validate_content(HOOK.staged_files(repository))
    )


@pytest.mark.parametrize(
    "name",
    [
        ".env.example",
        ".env.dev.example",
        ".env.qa.example",
        ".env.production.example",
        "nested/.env.test.example",
        "nested/mcp_config.example.json",
    ],
)
def test_documented_templates_remain_allowed(repository: Path, name: str) -> None:
    stage(repository, name, b"{}")
    assert HOOK.validate_content(HOOK.staged_files(repository)) == []


def test_renaming_into_a_credential_filename_is_checked(repository: Path) -> None:
    stage(repository, "template.txt", b"PUBLIC_EXAMPLE=true\n")
    git(repository, "commit", "-m", "fixture")
    (repository / "nested").mkdir()
    git(repository, "mv", "template.txt", "nested/.env")
    assert git(repository, "diff", "--cached", "--name-status").startswith(b"R")
    files = HOOK.staged_files(repository)
    assert [file.name for file in files] == ["nested/.env"]
    assert HOOK.validate_content(files)


@pytest.mark.parametrize("kind", [b"", b"RSA ", b"ENCRYPTED "])
def test_private_key_headers_are_blocked_without_logging_content(
    repository: Path, kind: bytes
) -> None:
    marker = b"-----BEGIN " + kind + b"PRIVATE KEY-----"
    sensitive = b"synthetic-sensitive-key-material"
    stage(repository, "notes.txt", marker + b"\n" + sensitive)
    problems = HOOK.validate_content(HOOK.staged_files(repository))
    assert any("private key" in item for item in problems)
    assert sensitive.decode() not in "".join(problems)
    assert marker.decode() not in "".join(problems)


def test_removing_an_old_secret_is_not_blocked_by_removed_diff_lines(
    repository: Path,
) -> None:
    marker = b"-----BEGIN " + b"PRIVATE KEY-----"
    stage(repository, "notes.txt", marker)
    git(repository, "commit", "-m", "fixture")
    stage(repository, "notes.txt", b"Removed obsolete credential.\n")
    assert HOOK.validate_content(HOOK.staged_files(repository)) == []


def test_git_failure_cannot_masquerade_as_an_empty_index(
    repository: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = HOOK.run_process

    def fail_diff(
        arguments: list[str], root: Path, content: bytes | None = None
    ) -> subprocess.CompletedProcess[bytes]:
        if "diff" in arguments:
            return subprocess.CompletedProcess(
                arguments, 128, b"", b"synthetic-sensitive-error"
            )
        return original(arguments, root, content)

    monkeypatch.setattr(HOOK, "run_process", fail_diff)
    with pytest.raises(HOOK.HookFailure, match="Git failed"):
        HOOK.staged_files(repository)


def test_subprocess_start_failure_blocks(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def unavailable(*args: object, **kwargs: object) -> None:
        raise FileNotFoundError("synthetic-sensitive-error")

    monkeypatch.setattr(HOOK.subprocess, "run", unavailable)
    with pytest.raises(HOOK.HookFailure, match="could not run") as error:
        HOOK.run_process(["missing"], tmp_path)
    assert "synthetic-sensitive" not in str(error.value)


def prepare_quality_tools(root: Path) -> None:
    """Create inert tool paths; each test intercepts their execution."""
    (root / ".node-version").write_text("1.2.3", encoding="utf-8")
    for name in [
        ".local/tools/node-v1.2.3-win-x64/node.exe",
        "node_modules/cspell/bin.mjs",
        "cspell.json",
    ]:
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("{}", encoding="utf-8")


@pytest.mark.parametrize("failure", ["none", "spell", "ruff", "version"])
def test_quality_tool_failures_block_and_use_staged_input(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failure: str
) -> None:
    prepare_quality_tools(tmp_path)
    calls: list[tuple[list[str], bytes | None]] = []
    content = b"staged_value = 1\n"
    copies: list[Path] = []

    def run(
        arguments: list[str], root: Path, data: bytes | None = None
    ) -> subprocess.CompletedProcess[bytes]:
        calls.append((arguments, data))
        if arguments[-1] == "--version":
            return subprocess.CompletedProcess(
                arguments, 0, b"v0.9.9" if failure == "version" else b"v1.2.3", b""
            )
        if "lint" in arguments:
            assert arguments[arguments.index("--file-list") + 1] == "stdin"
            assert data is not None
            paths = [Path(name) for name in data.decode("utf-8").splitlines()]
            assert len(paths) == 1
            assert paths[0].parts[-2:] == ("nested", "naïve file.py")
            assert paths[0].read_bytes() == content
            copies.extend(paths)
        failed = (failure == "ruff" and "ruff" in arguments) or (
            failure == "spell" and "lint" in arguments
        )
        return subprocess.CompletedProcess(
            arguments, int(failed), b"", b"synthetic-sensitive-error"
        )

    monkeypatch.setattr(HOOK, "run_process", run)
    if failure == "none":
        HOOK.quality_checks(
            tmp_path, [HOOK.StagedFile("nested/naïve file.py", content)]
        )
        assert len(calls) == 3
    else:
        with pytest.raises(HOOK.HookFailure) as error:
            HOOK.quality_checks(
                tmp_path, [HOOK.StagedFile("nested/naïve file.py", content)]
            )
        assert "synthetic-sensitive" not in str(error.value)
    assert all(data == content for arguments, data in calls if "ruff" in arguments)
    assert all(not path.exists() for path in copies)
    assert not any("npx" in arguments or "--yes" in arguments for arguments, _ in calls)


@pytest.mark.parametrize("misspelled", [False, True])
def test_spelling_batches_staged_blobs_and_cleans_up_on_success_or_failure(
    repository: Path, monkeypatch: pytest.MonkeyPatch, misspelled: bool
) -> None:
    prepare_quality_tools(repository)
    invalid = b"qx" + b"vz" + b"spelling" + b"probe"
    valid = b"Reliable enterprise automation.\n"
    expected = {
        "docs/naïve file.md": invalid if misspelled else valid,
        "notes/配置.txt": valid,
    }
    for name, content in expected.items():
        stage(repository, name, content).write_bytes(valid if misspelled else invalid)
    files = HOOK.staged_files(repository)
    mirrors: list[Path] = []
    batches: list[dict[str, bytes]] = []

    def run(
        arguments: list[str], root: Path, data: bytes | None = None
    ) -> subprocess.CompletedProcess[bytes]:
        if arguments[-1] == "--version":
            return subprocess.CompletedProcess(arguments, 0, b"v1.2.3", b"")
        assert "lint" in arguments and data is not None
        assert arguments[arguments.index("--config") + 1] == str(
            repository / "cspell.json"
        )
        paths = [Path(name) for name in data.decode("utf-8").splitlines()]
        mirror = paths[0].parents[1]
        mirrors.append(mirror)
        batch = {
            path.relative_to(mirror).as_posix(): path.read_bytes() for path in paths
        }
        assert batch == expected
        batches.append(batch)
        return subprocess.CompletedProcess(
            arguments, int(invalid in batch.values()), b"", b"synthetic-sensitive-error"
        )

    monkeypatch.setattr(HOOK, "run_process", run)
    if misspelled:
        with pytest.raises(HOOK.HookFailure, match="spelling check failed") as error:
            HOOK.quality_checks(repository, files)
        assert "synthetic-sensitive" not in str(error.value)
    else:
        HOOK.quality_checks(repository, files)
    assert len(batches) == 1
    assert all(not mirror.exists() for mirror in mirrors)
    for name in expected:
        assert (repository / name).read_bytes() == (valid if misspelled else invalid)


@pytest.mark.parametrize("name", ["pnpm-lock.yaml", "nested/pnpm-lock.yaml"])
def test_generated_lockfile_skips_only_spelling(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    marker = b"-----BEGIN " + b"PRIVATE KEY-----"
    files = [HOOK.StagedFile(name, marker)]
    problems = HOOK.validate_content(files)
    assert len(problems) == 1 and "private key" in problems[0]

    def unexpected(*args: object, **kwargs: object) -> None:
        pytest.fail("A generated lockfile must not start a spelling child.")

    monkeypatch.setattr(HOOK, "run_process", unexpected)
    HOOK.quality_checks(tmp_path, files)


@pytest.mark.parametrize(
    "name",
    [
        "../outside.md",
        "nested/../../outside.md",
        "/outside.md",
        "nested\\outside.md",
        "C:/outside.md",
        "nested/line\nbreak.md",
        "nested/line\rbreak.md",
    ],
)
def test_spelling_mirror_rejects_unsafe_paths_and_line_breaks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    prepare_quality_tools(tmp_path)
    owned: list[Path] = []
    temporary_directory = HOOK.TemporaryDirectory

    def fresh_directory(*, prefix: str) -> TemporaryDirectory[str]:
        directory = temporary_directory(prefix=prefix, dir=tmp_path)
        owned.append(Path(directory.name))
        return directory

    def version_only(
        arguments: list[str], root: Path, data: bytes | None = None
    ) -> subprocess.CompletedProcess[bytes]:
        assert arguments[-1] == "--version"
        return subprocess.CompletedProcess(arguments, 0, b"v1.2.3", b"")

    monkeypatch.setattr(HOOK, "TemporaryDirectory", fresh_directory)
    monkeypatch.setattr(HOOK, "run_process", version_only)
    with pytest.raises(HOOK.HookFailure, match="filename"):
        HOOK.quality_checks(
            tmp_path, [HOOK.StagedFile(name, b"Enterprise workflow.\n")]
        )
    assert all(not path.exists() for path in owned)
    assert not (tmp_path / "outside.md").exists()


@pytest.mark.parametrize(
    "script,function",
    [
        ("pre-commit.ps1", "Invoke-PreCommitHook"),
        ("pre-release-check.ps1", "Invoke-PreReleaseHook"),
    ],
)
@pytest.mark.parametrize("child_exit", [0, 19])
def test_powershell_hooks_anchor_root_and_propagate_mocked_children(
    tmp_path: Path, script: str, function: str, child_exit: int
) -> None:
    powershell = shutil.which("powershell.exe")
    if not powershell:
        pytest.skip("Windows PowerShell compatibility test requires Windows.")
    hook = str(ROOT / "scripts/hooks" / script).replace("'", "''")
    probe = f"""
. '{hook}'
$script:observedCalls=@()
function Invoke-HookChild {{
    param([string]$Executable,[string[]]$Arguments,[string]$WorkingDirectory)
    $script:observedCalls+=@([pscustomobject]@{{Executable=$Executable;Arguments=$Arguments;Directory=$WorkingDirectory}})
    if ($Arguments.Count -eq 1 -and $Arguments[0] -eq '--version') {{
        if ($Executable -like '*python.exe') {{ $value='Python '+([IO.File]::ReadAllText((Join-Path $script:HookRepositoryRoot '.python-version'))).Trim() }}
        elseif ($Executable -like '*node.exe') {{ $value='v'+([IO.File]::ReadAllText((Join-Path $script:HookRepositoryRoot '.node-version'))).Trim() }}
        else {{ $value=([IO.File]::ReadAllText((Join-Path $script:HookRepositoryRoot 'package.json')) | ConvertFrom-Json).packageManager.Split('@')[1] }}
        return [pscustomobject]@{{ExitCode=0;Output=$value}}
    }}
    return [pscustomobject]@{{ExitCode={child_exit};Output='Mocked child; no quality suite executed.'}}
}}
$before=[Environment]::GetEnvironmentVariable('PATH','Process')
$code={function}
$result=@{{ExitCode=$code;Calls=$script:observedCalls;Restored=($before -ceq [Environment]::GetEnvironmentVariable('PATH','Process'))}}
Write-Output ('HOOK_RESULT='+($result | ConvertTo-Json -Depth 8 -Compress))
"""
    result = subprocess.run(
        [
            powershell,
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-NonInteractive",
            "-Command",
            probe,
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
        timeout=30,
    )
    payload = json.loads(
        next(
            line.removeprefix("HOOK_RESULT=")
            for line in result.stdout.splitlines()
            if line.startswith("HOOK_RESULT=")
        )
    )
    assert payload["ExitCode"] == child_exit
    assert payload["Restored"] is True
    child = payload["Calls"][-1]
    assert Path(child["Directory"]) == ROOT
    assert Path(child["Executable"]) == ROOT / ".local/venv-latest/Scripts/python.exe"
    assert "--suite" not in child["Arguments"]
    if script == "pre-release-check.ps1":
        assert (
            str(ROOT / "scripts/testing/run_platform_checks.py") in child["Arguments"]
        )
        assert "--python-executable" in child["Arguments"]
        assert "--node-bin-dir" in child["Arguments"]
        assert ("LOCAL checks passed" in result.stdout) is (child_exit == 0)
        assert "Ready for merge" not in result.stdout
    else:
        assert str(ROOT / "scripts/hooks/verify_staged.py") in child["Arguments"]
        assert child["Arguments"][-2:] == ["--root", str(ROOT)]


def test_powershell_version_mismatch_blocks_before_any_quality_child(
    tmp_path: Path,
) -> None:
    powershell = shutil.which("powershell.exe")
    if not powershell:
        pytest.skip("Windows PowerShell compatibility test requires Windows.")
    hook = str(ROOT / "scripts/hooks/pre-release-check.ps1").replace("'", "''")
    probe = f"""
. '{hook}'
$script:probeCount=0
function Invoke-HookChild {{
    param([string]$Executable,[string[]]$Arguments,[string]$WorkingDirectory)
    $script:probeCount+=1
    return [pscustomobject]@{{ExitCode=0;Output='Python 0.0.0'}}
}}
$blocked=$false
try {{ Invoke-PreReleaseHook | Out-Null }} catch {{ $blocked=$true }}
Write-Output ('HOOK_RESULT='+(@{{Blocked=$blocked;Count=$script:probeCount}} | ConvertTo-Json -Compress))
"""
    result = subprocess.run(
        [
            powershell,
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-NonInteractive",
            "-Command",
            probe,
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
        timeout=30,
    )
    payload = json.loads(
        next(
            line.removeprefix("HOOK_RESULT=")
            for line in result.stdout.splitlines()
            if line.startswith("HOOK_RESULT=")
        )
    )
    assert payload == {"Blocked": True, "Count": 1}
