"""Validate real Compose merges with synthetic settings and no Docker daemon actions."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[3]
APPLICATION_SERVICES = ("backend", "worker", "beat")
PORTALS = ("web-admin", "web-customer", "partner-portal")
# The portal services keep their established names while the workspace packages use the
# current directory names.
PORTAL_PACKAGES = {
    "web-admin": "admin-portal",
    "web-customer": "customer-portal",
    "partner-portal": "partner-portal",
}
# The production overlay adds the transaction pooler in front of PostgreSQL.
PRODUCTION_ONLY_SERVICES = {"pgbouncer"}


class ComposeConfigurationTests(unittest.TestCase):
    def test_local_bindings_and_new_database_authentication_are_explicit(self) -> None:
        for mode, model in self.models.items():
            with self.subTest(mode=mode):
                for service in model["services"].values():
                    for port in service.get("ports", []):
                        self.assertEqual(port["host_ip"], "127.0.0.1")
                database = model["services"]["db"]
                self.assertEqual(
                    set(database["environment"]["POSTGRES_INITDB_ARGS"].split()),
                    {"--auth-host=scram-sha-256", "--auth-local=scram-sha-256"},
                )
                health = database["healthcheck"]["test"][-1]
                self.assertIn("pg_isready -h 127.0.0.1", health)
                self.assertNotIn(self.fixtures[mode]["POSTGRES_PASSWORD"], health)
                if mode in {"base", "dev", "reload"}:
                    mail = model["services"]["mailpit"]["environment"]
                    self.assertEqual(
                        mail["MP_ALLOWED_HOSTS"], "localhost,127.0.0.1,mailpit"
                    )
                    self.assertEqual(mail["MP_DISABLE_VERSION_CHECK"], "true")
                else:
                    self.assertNotIn("mailpit", model["services"])

    @classmethod
    def setUpClass(cls) -> None:
        cls.docker = shutil.which("docker")
        if cls.docker is None:
            raise RuntimeError(
                "Docker Compose CLI is required for configuration verification."
            )
        cls.temporary = tempfile.TemporaryDirectory(prefix="socionai-compose-config-")
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.directory = Path(cls.temporary.name)
        cls.client_config = cls.directory / "docker-client"
        cls.client_config.mkdir()
        cls.models: dict[str, dict] = {}
        cls.fixtures: dict[str, dict[str, str]] = {}
        for mode in ("base", "dev", "qa", "prod", "reload"):
            environment = "dev" if mode in {"base", "reload"} else mode
            fixture = cls.fixture(environment)
            if mode == "base":
                fixture.pop("CELERY_WORKER_CONCURRENCY")
                fixture.pop("AES_ROTATION_KEYS")
            cls.fixtures[mode] = fixture
            env_file = cls.directory / (mode + ".env")
            env_file.write_text(
                "\n".join(f"{key}={value}" for key, value in fixture.items()) + "\n",
                encoding="utf-8",
            )
            files = [ROOT / "docker-compose.yml"]
            if mode != "base":
                files.append(
                    ROOT
                    / "infrastructure/docker"
                    / ("docker-compose." + environment + ".yml")
                )
            if mode == "reload":
                files.append(ROOT / "docker-compose.override.example.yml")
            variables = set()
            for file in files:
                variables.update(
                    re.findall(
                        r"\$\{([A-Za-z_][A-Za-z0-9_]*)",
                        file.read_text(encoding="utf-8"),
                    )
                )
            process_environment = {
                key: value
                for key, value in os.environ.items()
                if key not in variables and not key.startswith(("COMPOSE_", "DOCKER_"))
            }
            command = [
                cls.docker,
                "--config",
                str(cls.client_config),
                "compose",
                "--project-directory",
                str(ROOT),
                "--project-name",
                "socionai-config-" + uuid4().hex,
                "--env-file",
                str(env_file),
            ]
            for file in files:
                command.extend(("--file", str(file)))
            command.extend(("config", "--format", "json"))
            result = subprocess.run(
                command,
                cwd=cls.directory,
                env=process_environment,
                capture_output=True,
                text=True,
                timeout=45,
                check=False,
            )
            if result.returncode:
                # Never echo resolved configuration or client error output containing credentials.
                raise RuntimeError(
                    f"Compose configuration verification failed for {mode} (exit {result.returncode})."
                )
            cls.models[mode] = json.loads(result.stdout)

    @staticmethod
    def fixture(environment: str) -> dict[str, str]:
        remote = environment != "dev"
        key = base64.b64encode(
            hashlib.sha256((environment + " synthetic fixture key").encode()).digest()
        ).decode()
        return {
            "ENVIRONMENT": {"dev": "development", "qa": "qa", "prod": "production"}[
                environment
            ],
            "DEBUG": "false" if remote else "true",
            "ENABLE_SANDBOX_MODE": "false" if environment == "prod" else "true",
            "POSTGRES_USER": "fixture_" + environment + "_migrator",
            "POSTGRES_PASSWORD": "synthetic_" + environment + "_migration_password",
            "POSTGRES_DB": "fixture_" + environment,
            "APP_POSTGRES_USER": "fixture_" + environment + "_app",
            "APP_POSTGRES_PASSWORD": "synthetic_"
            + environment
            + "_application_password",
            "REDIS_PASSWORD": "synthetic_" + environment + "_redis_password",
            "JWT_SECRET_KEY": "synthetic_"
            + environment
            + "_jwt_key_for_configuration_tests_only",
            "AES_SECRET_KEY": key,
            "AES_KEY_VERSION": "fixture-" + environment,
            "AES_ROTATION_KEYS": json.dumps(
                {"fixture-old": key}, separators=(",", ":")
            ),
            "INTEGRATION_KMS_PROVIDER": "local_env",
            "CELERY_WORKER_CONCURRENCY": "2" if remote else "1",
            "ALLOWED_HOSTS": '["api-fixture.example.test"]',
            "OAUTH_ALLOWED_REDIRECT_URIS": '["https://portal-fixture.example.test/integrations/callback"]',
            "EMAIL_PROVIDER": "smtp" if remote else "local_capture",
            "SMTP_HOST": "smtp-fixture.example.test" if remote else "mailpit",
            "SMTP_PORT": "587" if remote else "1025",
            "SMTP_USERNAME": "synthetic-mail-user",
            "SMTP_PASSWORD": "synthetic-mail-password",
            "EMAIL_USE_TLS": "true" if remote else "false",
            "S3_ENDPOINT_URL": f"https://storage-{environment}.example.test",
            "S3_ACCESS_KEY": f"synthetic-{environment}-storage-user",
            "S3_SECRET_KEY": f"synthetic-{environment}-storage-password",
            "NEXT_PUBLIC_API_URL": "https://api-fixture.example.test",
            # Overlay builds must set their own environment even if this disagrees.
            "NEXT_PUBLIC_APP_ENV": "DEV",
        }

    def test_all_real_configurations_merge_without_service_actions(self) -> None:
        expected = {
            "db",
            "redis",
            "minio",
            "migrate",
            "backend",
            "worker",
            "beat",
            "mailpit",
            *PORTALS,
        }
        for name, model in self.models.items():
            with self.subTest(mode=name):
                enabled = expected - {"mailpit"} if name in {"qa", "prod"} else expected
                if name == "prod":
                    enabled = enabled | PRODUCTION_ONLY_SERVICES
                self.assertEqual(set(model["services"]), enabled)

    def test_runtime_roles_and_diagnostics_never_receive_migration_credentials(
        self,
    ) -> None:
        for name, model in self.models.items():
            fixture = self.fixtures[name]
            migration = model["services"]["migrate"]["environment"]
            self.assertIn(fixture["POSTGRES_USER"], migration["MIGRATION_DATABASE_URL"])
            for service in APPLICATION_SERVICES:
                with self.subTest(mode=name, service=service):
                    values = model["services"][service]["environment"]
                    self.assertEqual(
                        values["POSTGRES_USER"], fixture["APP_POSTGRES_USER"]
                    )
                    self.assertEqual(
                        values["POSTGRES_PASSWORD"], fixture["APP_POSTGRES_PASSWORD"]
                    )
                    self.assertEqual(values["POSTGRES_DB"], fixture["POSTGRES_DB"])
                    self.assertIn(fixture["APP_POSTGRES_USER"], values["DATABASE_URL"])
                    self.assertNotIn("MIGRATION_DATABASE_URL", values)
                    self.assertNotIn(fixture["POSTGRES_PASSWORD"], json.dumps(values))

    def test_security_policy_rotation_and_authenticated_smtp_reach_all_runtimes(
        self,
    ) -> None:
        keys = (
            "REDIS_PASSWORD",
            "ALLOWED_HOSTS",
            "OAUTH_ALLOWED_REDIRECT_URIS",
            "AES_KEY_VERSION",
            "AES_ROTATION_KEYS",
            "INTEGRATION_KMS_PROVIDER",
            "SMTP_USERNAME",
            "SMTP_PASSWORD",
            "EMAIL_USE_TLS",
        )
        for name, model in self.models.items():
            for service in APPLICATION_SERVICES:
                with self.subTest(mode=name, service=service):
                    values = model["services"][service]["environment"]
                    for key in keys:
                        self.assertEqual(
                            values[key], self.fixtures[name].get(key, "{}")
                        )

    def test_portal_environment_is_supplied_during_compilation(self) -> None:
        for name, model in self.models.items():
            label = {"qa": "QA", "prod": "PROD"}.get(name, "DEV")
            for portal in PORTALS:
                with self.subTest(mode=name, portal=portal):
                    arguments = model["services"][portal]["build"]["args"]
                    self.assertEqual(arguments["NEXT_PUBLIC_APP_ENV"], label)
                    self.assertEqual(
                        arguments["NEXT_PUBLIC_API_URL"],
                        self.fixtures[name]["NEXT_PUBLIC_API_URL"],
                    )
                    dockerfile = (
                        ROOT / "infrastructure/docker" / ("Dockerfile." + portal)
                    ).read_text(encoding="utf-8")
                    self.assertIn("ARG NEXT_PUBLIC_APP_ENV=DEV", dockerfile)
                    self.assertIn(
                        "ENV NEXT_PUBLIC_APP_ENV=$" + "{NEXT_PUBLIC_APP_ENV}",
                        dockerfile,
                    )

    def test_remote_migrations_remain_refused_and_mail_capture_is_opt_in(self) -> None:
        for mode in ("qa", "prod"):
            services = self.models[mode]["services"]
            command = " ".join(services["migrate"]["command"])
            self.assertIn("development|testing|sandbox)", command)
            self.assertIn(
                "Remote environment migrations require the governed release workflow.",
                command,
            )
            self.assertEqual(
                services["migrate"]["environment"]["ENVIRONMENT"],
                self.fixtures[mode]["ENVIRONMENT"],
            )
            self.assertNotIn("mailpit", services)

    def test_worker_concurrency_is_bounded_without_losing_queues(self) -> None:
        for mode, model in self.models.items():
            command = model["services"]["worker"]["command"]
            self.assertEqual(
                command[command.index("--concurrency") + 1],
                self.fixtures[mode].get("CELERY_WORKER_CONCURRENCY", "2"),
            )
            self.assertEqual(
                command[command.index("-Q") + 1],
                "default,publishing,ai_gen,sync,webhooks",
            )

    def test_reload_example_uses_dependency_bearing_builder_and_single_migration_job(
        self,
    ) -> None:
        services = self.models["reload"]["services"]
        self.assertNotIn("alembic", " ".join(services["backend"]["command"]))
        self.assertEqual(
            services["backend"]["depends_on"]["migrate"]["condition"],
            "service_completed_successfully",
        )
        for portal in PORTALS:
            self.assertEqual(services[portal]["build"]["target"], "builder")
            self.assertEqual(services[portal]["working_dir"], "/app")
            self.assertEqual(services[portal]["environment"]["NODE_ENV"], "development")
            self.assertEqual(
                services[portal]["command"][:3],
                ["pnpm", "--filter", PORTAL_PACKAGES[portal]],
            )

    def test_established_resources_are_preserved_and_not_claimed_project_isolated(
        self,
    ) -> None:
        for mode, prefix in (
            ("base", "marketing_platform"),
            ("dev", "socionai_dev"),
            ("qa", "socionai_qa"),
            ("prod", "socionai_prod"),
        ):
            model = self.models[mode]
            self.assertEqual(model["services"]["db"]["container_name"], prefix + "_db")
            self.assertEqual(
                model["volumes"]["postgres_data"]["name"], prefix + "_postgres_data"
            )
            self.assertEqual(
                model["networks"]["marketing-network"]["name"], prefix + "_network"
            )

    def test_dev_containers_use_mailpit_service_even_when_env_uses_localhost(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory(
            prefix="socionai-compose-mailpit-"
        ) as directory:
            env_file = Path(directory) / "dev.env"
            fixture = self.fixture("dev")
            fixture["SMTP_HOST"] = "localhost"
            fixture["MAILPIT_WEB_URL"] = "http://localhost:8025"
            env_file.write_text(
                "\n".join(f"{key}={value}" for key, value in fixture.items()) + "\n",
                encoding="utf-8",
            )
            command = [
                self.docker,
                "--config",
                str(self.client_config),
                "compose",
                "--project-directory",
                str(ROOT),
                "--project-name",
                "socionai-mailpit-" + uuid4().hex,
                "--env-file",
                str(env_file),
                "--file",
                str(ROOT / "docker-compose.yml"),
                "--file",
                str(ROOT / "infrastructure/docker/docker-compose.dev.yml"),
                "config",
                "--format",
                "json",
            ]
            result = subprocess.run(
                command,
                cwd=directory,
                env={
                    key: value
                    for key, value in os.environ.items()
                    if key not in fixture
                    and not key.startswith(("COMPOSE_", "DOCKER_"))
                },
                capture_output=True,
                text=True,
                timeout=45,
                check=False,
            )
            self.assertEqual(result.returncode, 0)
            model = json.loads(result.stdout)
            for service in APPLICATION_SERVICES:
                values = model["services"][service]["environment"]
                self.assertEqual(values["SMTP_HOST"], "mailpit")
                self.assertEqual(values["MAILPIT_WEB_URL"], "http://mailpit:8025")


if __name__ == "__main__":
    unittest.main()
