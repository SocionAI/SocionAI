"""Verify the resolved DEV Compose stack using only new, owned local resources.

Existing volumes, environment files, services and external provider APIs are not
used. All application images must already exist; this runner never builds/pulls.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Any

from build_container_images import verify_container_builds
from platform_audit import provenance, redact_details, source_inventory, utc_now

ROOT = Path(__file__).resolve().parents[2]
OWNER = "com.socionai.audit-owner"
IMAGES = {
    "db": "pgvector/pgvector:pg16",
    "redis": "redis:7.2-alpine",
    "minio": "docker.io/pgsty/silo:latest",
    **{
        name: "socionai/backend:audit-local"
        for name in ("migrate", "backend", "worker", "beat")
    },
    "mailpit": "axllent/mailpit:v1.34.0",
    "web-admin": "socionai/web-admin:audit-local",
    "web-customer": "socionai/web-customer:audit-local",
}
DATA_MOUNTS = {
    "db": ("postgres_data", "/var/lib/postgresql/data"),
    "redis": ("redis_data", "/data"),
    "minio": ("minio_data", "/data"),
}


def resource_is_missing(result: subprocess.CompletedProcess[str]) -> bool:
    """Only a typed Docker not-found response proves resource absence."""
    return (
        result.returncode != 0
        and re.search(
            r"no such (?:object|container|network|volume)\b|(?:container|network|volume) .+ not found\b",
            result.stderr,
            re.IGNORECASE,
        )
        is not None
    )


def main() -> int:
    run_id = uuid.uuid4().hex
    prefix = "socionai-compose-" + run_id
    report = ROOT / "reports/test-reports" / prefix
    temporary = ROOT / ".local/run" / prefix
    report.mkdir(parents=True)
    temporary.mkdir(parents=True)
    log = report / "execution.log"
    before = provenance(ROOT, source_inventory(ROOT), "DEV")
    started = utc_now()
    secret_values = [secrets.token_hex(24) for _ in range(5)]
    database_secret, app_secret, redis_secret, jwt_secret, storage_secret = (
        secret_values
    )
    aes_secret = base64.b64encode(secrets.token_bytes(32)).decode("ascii")
    secret_values.append(aes_secret)
    rows: list[dict[str, Any]] = []
    cleanup_errors: list[str] = []
    resources: list[tuple[str, str]] = []
    images: dict[str, str] = {}
    configuration_hash: str | None = None
    build_proof_hash: str | None = None
    environment = os.environ.copy()
    # An explicit file must be the only source of Compose interpolation values.
    configuration_files = (
        ROOT / "docker-compose.yml",
        ROOT / "infrastructure/docker/docker-compose.dev.yml",
    )
    interpolated = set()
    for path in configuration_files:
        interpolated.update(
            re.findall(
                r"\$\{([A-Za-z_][A-Za-z0-9_]*)", path.read_text(encoding="utf-8")
            )
        )
    for name in tuple(environment):
        if name in interpolated or name.startswith("COMPOSE_"):
            environment.pop(name)

    def sanitize(value: str) -> str:
        for secret in secret_values:
            value = value.replace(secret, "[REDACTED]")
        return "\n".join(redact_details(line) for line in value.splitlines())

    def call(
        arguments: list[str], label: str, timeout: int = 60
    ) -> subprocess.CompletedProcess[str]:
        result = subprocess.run(
            ["docker", *arguments],
            cwd=ROOT,
            env=environment,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=timeout,
            check=False,
        )
        with log.open("a", encoding="utf-8") as stream:
            stream.write(
                "[" + label + "]\n" + sanitize(result.stdout + result.stderr) + "\n"
            )
        return result

    def checked(arguments: list[str], label: str, timeout: int = 60) -> str:
        result = call(arguments, label, timeout)
        if result.returncode:
            raise RuntimeError(label + " failed; inspect the sanitized execution log.")
        return result.stdout.strip()

    def record(name: str, operation: Any) -> None:
        watch = time.monotonic()
        status, detail, exit_code = "PASSED", "", 0
        try:
            detail = str(operation())
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
            status, detail, exit_code = "FAILED", sanitize(str(error)), 1
        rows.append(
            {
                "record_type": "command",
                "application": "all-applications",
                "module": "platform-quality",
                "category": "operational",
                "suite": "disposable-compose",
                "name": name,
                "status": status,
                "exit_code": exit_code,
                "duration_seconds": round(time.monotonic() - watch, 3),
                "details": detail,
                "command": [sys.executable, str(Path(__file__).resolve())],
            }
        )
        if status != "PASSED":
            raise RuntimeError(name + " failed.")

    try:
        values = {
            "ENVIRONMENT": "development",
            "DEBUG": "true",
            "ENABLE_SANDBOX_MODE": "true",
            "POSTGRES_USER": "postgres",
            "POSTGRES_PASSWORD": database_secret,
            "POSTGRES_DB": "socionai_compose_test",
            "APP_POSTGRES_USER": "socionai_app",
            "APP_POSTGRES_PASSWORD": app_secret,
            "REDIS_PASSWORD": redis_secret,
            "JWT_SECRET_KEY": jwt_secret,
            "AES_SECRET_KEY": aes_secret,
            "S3_ACCESS_KEY": "socionai_test",
            "S3_SECRET_KEY": storage_secret,
            "S3_BUCKET_NAME": "socionai-compose-test",
            "EMAIL_PROVIDER": "local_capture",
            "SMTP_HOST": "mailpit",
            "SMTP_PORT": "1025",
            "EMAIL_USE_TLS": "false",
            "ALLOWED_HOSTS": '["localhost","127.0.0.1","backend"]',
            "NEXT_PUBLIC_API_URL": "http://localhost:8000",
            "NEXT_PUBLIC_APP_ENV": "DEV",
            "CELERY_WORKER_CONCURRENCY": "1",
        }
        env_path = temporary / "test.env"
        env_path.write_text(
            "\n".join(f"{name}={value}" for name, value in values.items()) + "\n",
            encoding="utf-8",
        )
        common = [
            "compose",
            "--project-directory",
            str(ROOT),
            "--project-name",
            prefix,
            "--env-file",
            str(env_path),
            "-f",
            str(configuration_files[0]),
            "-f",
            str(configuration_files[1]),
        ]
        # config stdout contains synthetic credentials: hash it, never log it.
        original = subprocess.run(
            ["docker", *common, "config", "--format", "json"],
            cwd=ROOT,
            env=environment,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        if original.returncode:
            raise RuntimeError("Base DEV configuration could not be resolved.")
        resolved = json.loads(original.stdout)
        if set(resolved["services"]) != set(IMAGES):
            raise ValueError(
                "Unexpected Compose services; review isolation before running."
            )
        overlay = ["services:"]
        image_metadata = {}
        resolved_images: dict[str, str] = {}
        for name, tag in IMAGES.items():
            if tag not in resolved_images:
                resolved_images[tag] = checked(
                    ["image", "inspect", "--format", "{{.Id}}", tag], "local-image"
                )
            image_id = resolved_images[tag]
            if not re.fullmatch(r"sha256:[0-9a-f]{64}", image_id):
                raise ValueError("A required local image is unavailable.")
            images[name] = image_id
            if name in {"backend", "web-admin", "web-customer"}:
                inspected = checked(
                    ["image", "inspect", image_id], "application-image-provenance"
                )
                image_metadata[name] = json.loads(inspected)[0]
            container = prefix + "-" + name
            resources.append(("container", container))
            overlay.extend(
                [
                    "  " + name + ":",
                    "    image: " + json.dumps(image_id),
                    "    container_name: " + container,
                    "    ports: !reset []",
                    '    restart: "no"',
                    "    pull_policy: never",
                    "    labels:",
                    "      " + OWNER + ": " + run_id,
                ]
            )
            if name == "worker":
                overlay.append(
                    '    command: ["celery","-A","app.core.celery_app","worker","-l","info","-Q","default,publishing,ai_gen,sync","--pool=solo","--concurrency=1"]'
                )
        build_proof = verify_container_builds(ROOT, image_metadata)
        build_proof_hash = build_proof["payload_sha256"]
        shutil.copyfile(
            ROOT / ".local/run/container-build-context.json",
            report / "container-build-context.json",
        )
        overlay.append("networks:")
        for name in resolved["networks"]:
            network = prefix + "-" + name
            resources.append(("network", network))
            overlay.extend(
                [
                    "  " + name + ":",
                    "    name: " + network,
                    "    internal: true",
                    "    labels:",
                    "      " + OWNER + ": " + run_id,
                ]
            )
        overlay.append("volumes:")
        for name in resolved["volumes"]:
            volume = prefix + "-" + name
            resources.append(("volume", volume))
            overlay.extend(
                [
                    "  " + name + ":",
                    "    name: " + volume,
                    "    labels:",
                    "      " + OWNER + ": " + run_id,
                ]
            )
        overlay_path = temporary / "isolation.yml"
        overlay_path.write_text("\n".join(overlay) + "\n", encoding="utf-8")
        common.extend(["-f", str(overlay_path)])
        effective = subprocess.run(
            ["docker", *common, "config", "--format", "json"],
            cwd=ROOT,
            env=environment,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        if effective.returncode:
            raise ValueError(
                "The installed Compose cannot validate the isolation overlay."
            )
        effective_config = json.loads(effective.stdout)
        configuration_hash = hashlib.sha256(
            effective.stdout.encode("utf-8")
        ).hexdigest()
        for name, service in effective_config["services"].items():
            if (
                service.get("ports")
                or service.get("network_mode")
                or service.get("volumes_from")
                or set(service["networks"]) != set(resolved["networks"])
            ):
                raise ValueError("A service could escape the internal test network.")
            if (
                service["labels"].get(OWNER) != run_id
                or service["container_name"] != prefix + "-" + name
            ):
                raise ValueError("A service ownership label is invalid.")
            if service["image"] != images[name]:
                raise ValueError(
                    "A service does not select the verified immutable image."
                )
            mounts = service.get("volumes", [])
            named_mounts = []
            for mount in mounts:
                if mount["type"] == "volume":
                    named_mounts.append((mount["source"], mount["target"]))
                elif not (
                    name == "db"
                    and mount["type"] == "bind"
                    and mount.get("read_only") is True
                    and mount["target"] == "/docker-entrypoint-initdb.d/20-app-role.sh"
                    and Path(mount["source"]).resolve()
                    == (
                        ROOT / "infrastructure/docker/postgres/init-app-role.sh"
                    ).resolve()
                ):
                    raise ValueError("An unexpected host mount is forbidden.")
            expected_mounts = [DATA_MOUNTS[name]] if name in DATA_MOUNTS else []
            if sorted(named_mounts) != expected_mounts:
                raise ValueError(
                    "A service must use only its fresh declared data volume."
                )
        if not all(
            network.get("internal") is True
            and not network.get("external")
            and network.get("driver") == "bridge"
            and not network.get("driver_opts")
            and network["name"] == prefix + "-" + name
            and network["labels"].get(OWNER) == run_id
            for name, network in effective_config["networks"].items()
        ):
            raise ValueError("Internal network ownership is missing.")
        if not all(
            not volume.get("external")
            and volume.get("driver") in {None, "local"}
            and not volume.get("driver_opts")
            and volume["name"] == prefix + "-" + name
            and volume["labels"].get(OWNER) == run_id
            for name, volume in effective_config["volumes"].items()
        ):
            raise ValueError("Fresh volume ownership is missing.")
        for kind, name in resources:
            existing = call([kind, "inspect", name], "preflight-absence")
            if existing.returncode == 0:
                raise ValueError(
                    "A requested resource already exists; it will not be adopted."
                )
            if not resource_is_missing(existing):
                raise RuntimeError(
                    "Resource absence could not be verified; startup was refused."
                )
        record(
            "Resolved DEV stack starts and reaches health",
            lambda: checked(
                [
                    *common,
                    "up",
                    "--detach",
                    "--no-build",
                    "--pull",
                    "never",
                    "--wait",
                    "--wait-timeout",
                    "240",
                ],
                "compose-start",
                300,
            ),
        )

        def probe(
            service: str, arguments: list[str], label: str, expected: str | None = None
        ) -> str:
            output = checked(["exec", prefix + "-" + service, *arguments], label, 45)
            if expected is not None and output != expected:
                raise RuntimeError(
                    label + " did not return the expected protocol response."
                )
            return output

        record(
            "Migrations and restricted runtime database role",
            lambda: probe(
                "db",
                [
                    "sh",
                    "-c",
                    'PGPASSWORD="$POSTGRES_PASSWORD" exec psql "$@"',
                    "database-probe",
                    "-h",
                    "127.0.0.1",
                    "-U",
                    "postgres",
                    "-d",
                    "socionai_compose_test",
                    "-v",
                    "ON_ERROR_STOP=1",
                    "-Atc",
                    "DO $$ BEGIN IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='socionai_app' AND NOT rolsuper AND NOT rolbypassrls) THEN RAISE EXCEPTION 'Unsafe runtime role'; END IF; END $$; SELECT version_num FROM alembic_version;",
                ],
                "database-role-and-migration",
            ),
        )
        record(
            "API database and Redis readiness",
            lambda: probe(
                "backend",
                [
                    "python",
                    "-c",
                    "import json,urllib.request; r=urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health/ready',timeout=10); assert r.status==200; print('API readiness HTTP 200')",
                ],
                "api-readiness",
            ),
        )
        record(
            "Redis authenticated protocol response",
            lambda: probe(
                "redis",
                [
                    "redis-cli",
                    "--no-auth-warning",
                    "-a",
                    redis_secret,
                    "ping",
                ],
                "redis-protocol",
                "PONG",
            ),
        )
        record(
            "Scheduler leader lease readiness",
            lambda: probe(
                "beat",
                [
                    "python",
                    "-c",
                    "from pathlib import Path; from app.core.scheduler import check_scheduler_health; healthy,detail=check_scheduler_health(int(Path('/tmp/celerybeat.pid').read_text().strip())); assert healthy,detail; print('Scheduler leader lease responsive')",
                ],
                "scheduler-lease",
                "Scheduler leader lease responsive",
            ),
        )
        record(
            "Local SMTP capture accepts a test message",
            lambda: probe(
                "backend",
                [
                    "python",
                    "-c",
                    "import smtplib; from email.message import EmailMessage; m=EmailMessage(); m['Subject']='SocionAI Compose verification'; m['From']='audit@socionai.local'; m['To']='capture@socionai.local'; m.set_content('Disposable DEV test'); s=smtplib.SMTP('mailpit',1025,timeout=10); s.send_message(m); s.quit(); print('Captured DEV message accepted')",
                ],
                "smtp-capture",
            ),
        )
        for name, port in (
            ("web-admin", 3002),
            ("web-customer", 3000),
            ("partner-portal", 3001),
        ):
            script = (
                "(async()=>{const o='http://127.0.0.1:" + str(port) + "';"
                "const r=await fetch(o);if(!r.ok)throw Error('Page failed');"
                "const h=await r.text();if(!h.includes('SocionAI'))throw Error('Brand missing');"
                'const a=[...h.matchAll(/(?:src|href)="([^"]+)"/g)].map(m=>m[1]).filter(p=>p.startsWith(\'/_next/static/\'));'
                "if(!a.length)throw Error('Assets missing');for(const p of [...new Set(a)]){const x=await fetch(o+p);if(!x.ok)throw Error('Asset failed');}"
                "console.log('Page and static assets HTTP 200');})().catch(e=>{console.error(e.message);process.exitCode=1;});"
            )
            record(
                name + " page and static assets",
                lambda name=name, script=script: probe(
                    name, ["node", "-e", script], name + "-assets"
                ),
            )
    except (
        OSError,
        ValueError,
        KeyError,
        RuntimeError,
        subprocess.SubprocessError,
    ) as error:
        if not rows or rows[-1]["status"] == "PASSED":
            rows.append(
                {
                    "record_type": "command",
                    "application": "all-applications",
                    "module": "platform-quality",
                    "category": "operational",
                    "suite": "disposable-compose",
                    "name": "Compose validation preflight",
                    "status": "FAILED",
                    "exit_code": 1,
                    "details": sanitize(str(error)),
                    "command": [sys.executable, str(Path(__file__).resolve())],
                }
            )
    finally:
        cleanup_order = list(
            reversed([entry for entry in resources if entry[0] == "container"])
        )
        cleanup_order.extend(entry for entry in resources if entry[0] != "container")
        for kind, name in cleanup_order:
            try:
                inspected = call([kind, "inspect", name], "cleanup-inspect")
                if inspected.returncode:
                    if not resource_is_missing(inspected):
                        cleanup_errors.append(
                            "Could not establish absence of " + kind + " " + name
                        )
                    continue
                item = json.loads(inspected.stdout)[0]
                labels = (
                    item.get("Config", {}).get("Labels", {})
                    if kind == "container"
                    else item.get("Labels", {})
                )
                if labels.get(OWNER) != run_id:
                    cleanup_errors.append(
                        "Ownership mismatch; preserved " + kind + " " + name
                    )
                    continue
                if kind == "container":
                    call(["logs", "--tail", "80", name], "owned-container-log")
                arguments = [
                    kind,
                    "rm",
                    *(["--force", "--volumes"] if kind == "container" else []),
                    name,
                ]
                if call(arguments, "remove-owned-" + kind).returncode:
                    cleanup_errors.append("Could not remove owned " + kind + " " + name)
            except (OSError, ValueError, subprocess.SubprocessError):
                cleanup_errors.append(
                    "Could not verify cleanup of " + kind + " " + name
                )
        if (
            temporary.resolve().parent != (ROOT / ".local/run").resolve()
            or temporary.name != prefix
        ):
            raise RuntimeError("Invalid temporary cleanup path.")
        shutil.rmtree(temporary)
    after = provenance(ROOT, source_inventory(ROOT), "DEV")
    stable = before["workspace_fingerprint"] == after["workspace_fingerprint"]
    log_hash = hashlib.sha256(log.read_bytes()).hexdigest() if log.exists() else None
    for row in rows:
        if log_hash:
            row.update(log_path="execution.log", log_sha256=log_hash)
        if cleanup_errors or not stable:
            row["status"] = "BLOCKED"
    context = {
        **before,
        "run_id": run_id,
        "started_at": started,
        "completed_at": utc_now(),
        "workspace_fingerprint_before": before["workspace_fingerprint"],
        "workspace_fingerprint_after": after["workspace_fingerprint"],
        "configuration_fingerprint": configuration_hash,
        "image_ids": images,
        "container_build_proof_sha256": build_proof_hash,
        "container_build_proof_file": "container-build-context.json",
        "isolation": {
            "internal_network": True,
            "host_ports": False,
            "fresh_named_volumes": True,
        },
    }
    (report / "results.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "provenance": context,
                "results": rows,
                "artifacts": [],
                "cleanup_errors": cleanup_errors,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    passed = bool(rows) and all(row["status"] == "PASSED" for row in rows)
    print(
        json.dumps({"status": "PASSED" if passed else "FAILED", "report": str(report)})
    )
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
