"""Verify disposal guards without contacting a Docker daemon."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import uuid
from pathlib import Path

import pytest

MODULE_PATH = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MODULE_PATH))
SPEC = importlib.util.spec_from_file_location(
    "compose_services", MODULE_PATH / "verify_compose_services.py"
)
assert SPEC is not None and SPEC.loader is not None
runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)


@pytest.mark.parametrize(
    "scenario",
    (
        "existing-volume",
        "host-network",
        "startup-failure",
        "uncertain-cleanup",
        "changed-owner",
        "external-volume",
        "foreign-volume-name",
        "writable-host-mount",
        "foreign-network-name",
        "volume-host-device",
        "volumes-from",
        "preflight-error",
    ),
)
def test_disposable_run_refuses_unsafe_adoption_and_cleanup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, scenario: str
) -> None:
    run_id = uuid.UUID(int=1).hex
    prefix = "socionai-compose-" + run_id
    (tmp_path / ".local/run").mkdir(parents=True)
    historical_proof = tmp_path / ".local/run/container-build-context.json"
    historical_proof.write_text('{"payload_sha256":"verified-build"}', encoding="utf-8")
    (tmp_path / "infrastructure/docker").mkdir(parents=True)
    for name in ("docker-compose.yml", "infrastructure/docker/docker-compose.dev.yml"):
        (tmp_path / name).write_text("services: {}", encoding="utf-8")
    monkeypatch.setattr(runner, "ROOT", tmp_path)
    monkeypatch.setattr(runner.uuid, "uuid4", lambda: uuid.UUID(int=1))
    monkeypatch.setattr(runner, "source_inventory", lambda root: [])
    monkeypatch.setattr(
        runner,
        "verify_container_builds",
        lambda *args: {"payload_sha256": "verified-build"},
    )
    monkeypatch.setattr(
        runner, "provenance", lambda *args: {"workspace_fingerprint": "fixed-source"}
    )
    calls: list[list[str]] = []
    state = {"started": False, "config": 0}
    image_id = "sha256:" + "a" * 64

    def run(arguments: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        calls.append(arguments)
        args = arguments[1:]
        output, error, status = "", "", 0
        if args[:2] == ["image", "inspect"]:
            output = image_id if "--format" in args else json.dumps([{"Id": image_id}])
        elif args[0] == "exec" and "redis-cli" in args:
            output = "PONG"
        elif args[0] == "compose":
            if "config" in args:
                state["config"] += 1
                model = {
                    "services": {
                        name: {
                            "image": image_id,
                            "container_name": prefix + "-" + name,
                            "labels": {runner.OWNER: run_id},
                            "networks": {"test": {}},
                            "volumes": [
                                {
                                    "type": "volume",
                                    "source": runner.DATA_MOUNTS[name][0],
                                    "target": runner.DATA_MOUNTS[name][1],
                                }
                            ]
                            if name in runner.DATA_MOUNTS
                            else [],
                        }
                        for name in runner.IMAGES
                    },
                    "networks": {
                        "test": {
                            "driver": "bridge",
                            "name": prefix + "-test",
                            "internal": True,
                            "labels": {runner.OWNER: run_id},
                        }
                    },
                    "volumes": {
                        name: {
                            "name": prefix + "-" + name,
                            "labels": {runner.OWNER: run_id},
                        }
                        for name, _ in runner.DATA_MOUNTS.values()
                    },
                }
                if scenario == "host-network" and state["config"] == 2:
                    model["services"]["backend"]["network_mode"] = "host"
                if state["config"] == 2:
                    if scenario == "external-volume":
                        model["volumes"]["postgres_data"]["external"] = True
                    elif scenario == "foreign-volume-name":
                        model["volumes"]["postgres_data"]["name"] = "user-data"
                    elif scenario == "writable-host-mount":
                        model["services"]["backend"]["volumes"] = [
                            {
                                "type": "bind",
                                "source": str(tmp_path),
                                "target": "/host",
                                "read_only": False,
                            }
                        ]
                    elif scenario == "foreign-network-name":
                        model["networks"]["test"]["name"] = "user-network"
                    elif scenario == "volume-host-device":
                        model["volumes"]["postgres_data"]["driver_opts"] = {
                            "type": "none",
                            "device": str(tmp_path),
                            "o": "bind",
                        }
                    elif scenario == "volumes-from":
                        model["services"]["backend"]["volumes_from"] = [
                            "existing-user-container"
                        ]
                output = json.dumps(model)
            elif "up" in args:
                state["started"] = True
                if scenario == "startup-failure":
                    status, error = 1, "Synthetic startup failure"
        elif len(args) > 1 and args[1] == "inspect":
            kind, name = args[0], args[-1]
            if scenario == "existing-volume" and kind == "volume":
                output = json.dumps([{"Labels": {runner.OWNER: "someone-else"}}])
            elif scenario == "preflight-error":
                status, error = 1, "Permission denied"
            elif not state["started"]:
                status, error = 1, "Error: No such object"
            elif scenario == "uncertain-cleanup" and kind == "network":
                status, error = 1, "Permission denied"
            else:
                owner = (
                    "someone-else"
                    if scenario == "changed-owner" and name == prefix + "-backend"
                    else run_id
                )
                output = json.dumps(
                    [
                        {
                            "Config": {"Labels": {runner.OWNER: owner}},
                            "Labels": {runner.OWNER: owner},
                        }
                    ]
                )
        return subprocess.CompletedProcess(arguments, status, output, error)

    monkeypatch.setattr(runner.subprocess, "run", run)
    assert runner.main() == 1
    manifest = json.loads(
        (tmp_path / "reports/test-reports" / prefix / "results.json").read_text(
            encoding="utf-8"
        )
    )
    removals = [call for call in calls if len(call) > 2 and call[2] == "rm"]
    assert not any("down" in call or "--remove-orphans" in call for call in calls)
    assert not (tmp_path / ".local/run" / prefix).exists()
    assert historical_proof.exists()
    assert (
        tmp_path / "reports/test-reports" / prefix / "container-build-context.json"
    ).read_bytes() == historical_proof.read_bytes()
    assert (
        sum(
            call[1:3] == ["image", "inspect"]
            and "--format" in call
            and call[-1] == runner.IMAGES["backend"]
            for call in calls
        )
        == 1
    )
    if scenario in {
        "existing-volume",
        "host-network",
        "external-volume",
        "foreign-volume-name",
        "writable-host-mount",
        "foreign-network-name",
        "volume-host-device",
        "volumes-from",
        "preflight-error",
    }:
        assert not state["started"]
        assert not removals
    if scenario == "startup-failure":
        assert len(removals) == len(runner.IMAGES) + 4
        assert not manifest["cleanup_errors"]
        removed_names = [call[-1] for call in removals]
        for consumer in ("backend", "worker", "beat"):
            assert removed_names.index(prefix + "-" + consumer) < removed_names.index(
                prefix + "-redis"
            )
            assert removed_names.index(prefix + "-" + consumer) < removed_names.index(
                prefix + "-db"
            )
    if scenario == "changed-owner":
        assert not any(call[-1] == prefix + "-backend" for call in removals)
    if scenario in {
        "existing-volume",
        "uncertain-cleanup",
        "changed-owner",
        "preflight-error",
    }:
        assert manifest["cleanup_errors"]
        assert all(row["status"] == "BLOCKED" for row in manifest["results"])
