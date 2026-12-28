"""
Tests for Local DEV SMTP Capture & Web Inbox, EmailService, OTP Cryptography,
and OTP Verification / Password Reset Flows.
"""

from __future__ import annotations

import json
import re
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

import pytest

from app.common.email import EmailSendRequest, EmailService, render_otp_email
from app.core.config import get_settings
from app.core.exceptions import BasePlatformException, ValidationException
from app.core.security import verify_password
from app.modules.identity import otp_service
from app.modules.identity.email_models import (
    EmailDeliveryLog,
    EmailOtpChallenge,
    EmailOtpPurpose,
)
from app.modules.identity.models import User
from app.modules.notifications.dev_mail_server import DevMailServerHandle


class _StatefulOtpSession:
    """Minimal in-memory AsyncSession for testing otp_service challenge state and EmailDeliveryLog writes."""

    def __init__(self, user: User) -> None:
        self.user = user
        self.challenges: list[EmailOtpChallenge] = []
        self.email_logs: list[EmailDeliveryLog] = []
        self.commits = 0
        self.flushes = 0

    def add(self, obj: object) -> None:
        if isinstance(obj, EmailOtpChallenge):
            if obj.created_at is None:
                obj.created_at = datetime.now(timezone.utc)
            self.challenges.append(obj)
        elif isinstance(obj, EmailDeliveryLog):
            if obj.created_at is None:
                obj.created_at = datetime.now(timezone.utc)
            self.email_logs.append(obj)

    async def flush(self) -> None:
        self.flushes += 1

    async def commit(self) -> None:
        self.commits += 1

    async def execute(self, stmt: object):
        sql_str = str(stmt)
        if "FROM email_otp_challenges" in sql_str:
            rows = list(reversed(self.challenges))
            if "consumed_at IS NULL" in sql_str:
                rows = [r for r in rows if r.consumed_at is None and r.invalidated_at is None]
            return _FakeResult(rows)
        if "FROM users" in sql_str:
            return _FakeResult([self.user] if self.user.is_active else [])
        if "FROM email_delivery_logs" in sql_str:
            return _FakeResult(list(reversed(self.email_logs)))
        return _FakeResult([])


class _FakeResult:
    def __init__(self, rows: list[object]) -> None:
        self._rows = rows

    def scalars(self) -> _FakeResult:
        return self

    def all(self) -> list[object]:
        return list(self._rows)

    def scalar_one_or_none(self) -> object | None:
        return self._rows[0] if self._rows else None


def _http_get_json(url: str) -> dict:
    # Bypass host/sandbox proxy environment variables so loopback requests hit local mail capture directly.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(url, timeout=5) as resp:
        return json.loads(resp.read().decode("utf-8"))


@pytest.mark.asyncio
async def test_dev_mail_server_captures_smtp_and_exposes_mailpit_api(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    server = DevMailServerHandle(host="127.0.0.1", smtp_port=0, web_port=0)
    await server.start()
    try:
        monkeypatch.setenv("EMAIL_PROVIDER", "local_capture")
        monkeypatch.setenv("SMTP_HOST", "127.0.0.1")
        monkeypatch.setenv("SMTP_PORT", str(server.smtp_port))
        get_settings.cache_clear()

        subject, text_body, html_body = render_otp_email(
            otp_code="847291",
            purpose="EMAIL_VERIFICATION",
            full_name="Priya Tester",
            expires_minutes=10,
        )
        result = await EmailService.send_email(
            None,
            EmailSendRequest(
                to_emails=["priya.tester@example.com"],
                subject=subject,
                text_body=text_body,
                html_body=html_body,
                category="OTP_EMAIL_VERIFICATION",
                template_key="otp_email_verification",
            ),
        )
        assert result.status == "SENT"

        inbox = _http_get_json(f"http://127.0.0.1:{server.web_port}/api/v1/messages")
        assert inbox["total"] == 1
        msg_summary = inbox["messages"][0]
        assert msg_summary["To"][0]["Address"] == "priya.tester@example.com"
        assert "847291" in msg_summary["Text"]

        detail = _http_get_json(
            f"http://127.0.0.1:{server.web_port}/api/v1/message/{msg_summary['ID']}"
        )
        assert detail["Subject"] == subject
        assert "SocionAI" in detail["HTML"]

        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(
            urllib.request.Request(
                f"http://127.0.0.1:{server.web_port}/api/v1/messages", method="DELETE"
            ),
            timeout=5,
        ) as del_resp:
            assert del_resp.status == 200
        inbox_after = _http_get_json(f"http://127.0.0.1:{server.web_port}/api/v1/messages")
        assert inbox_after["total"] == 0
    finally:
        await server.stop()
        get_settings.cache_clear()


@pytest.mark.asyncio
async def test_otp_verification_lifecycle_and_no_plaintext_persistence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    server = DevMailServerHandle(host="127.0.0.1", smtp_port=0, web_port=0)
    await server.start()
    try:
        monkeypatch.setenv("EMAIL_PROVIDER", "local_capture")
        monkeypatch.setenv("SMTP_HOST", "127.0.0.1")
        monkeypatch.setenv("SMTP_PORT", str(server.smtp_port))
        monkeypatch.setenv("OTP_RESEND_COOLDOWN_SECONDS", "60")
        monkeypatch.setenv("OTP_MAX_ATTEMPTS", "3")
        get_settings.cache_clear()
        monkeypatch.setattr(otp_service, "_enforce_rate_limit", AsyncMock(return_value=None))

        user = User(
            id=uuid.uuid4(),
            email="verified.owner@example.com",
            password_hash="old_password_hash",
            full_name="Owner User",
            is_active=True,
            is_verified=False,
        )
        db = _StatefulOtpSession(user)

        send_res = await otp_service.send_email_verification_otp(db, user=user)
        assert send_res["already_verified"] is False
        assert send_res["delivery_status"] == "SENT"
        assert len(db.challenges) == 1
        assert len(db.email_logs) == 1

        # Extract real CSPRNG OTP from captured email via HTTP inbox
        inbox = _http_get_json(f"http://127.0.0.1:{server.web_port}/api/v1/messages")
        assert inbox["total"] == 1
        text_content = inbox["messages"][0]["Text"]
        match = re.search(r"\b(\d{6})\b", text_content)
        assert match is not None
        captured_otp = match.group(1)

        # Plaintext OTP must never appear in challenge record or delivery audit log
        challenge = db.challenges[0]
        assert captured_otp not in challenge.otp_hash
        assert challenge.otp_hash.count("$") == 1
        assert captured_otp not in str(db.email_logs[0].metadata_json)

        # Cooldown rejects rapid resend
        with pytest.raises(BasePlatformException) as cooldown_exc:
            await otp_service.send_email_verification_otp(db, user=user)
        assert cooldown_exc.value.code == "OTP_COOLDOWN_ACTIVE"
        assert cooldown_exc.value.status_code == 429

        # Wrong OTP increments attempts_count and commits immediately
        wrong_otp = "000000" if captured_otp != "000000" else "999999"
        with pytest.raises(ValidationException) as wrong_exc:
            await otp_service.confirm_email_verification_otp(db, user=user, otp_code=wrong_otp)
        assert wrong_exc.value.details["remaining_attempts"] == 2
        assert challenge.attempts_count == 1
        assert db.commits >= 1

        # Valid OTP succeeds, marks user verified, consumes challenge, sends welcome email
        verified_user = await otp_service.confirm_email_verification_otp(
            db, user=user, otp_code=captured_otp
        )
        assert verified_user.is_verified is True
        assert challenge.consumed_at is not None

        # Replay of same challenge fails cleanly (user already verified short-circuits, so test password reset replay)
        reset_req = await otp_service.request_password_reset_otp(
            db, email="verified.owner@example.com", client_ip="127.0.0.1"
        )
        assert reset_req["accepted"] is True

        # Fetch newest email (skipping welcome email)
        inbox2 = _http_get_json(f"http://127.0.0.1:{server.web_port}/api/v1/messages")
        reset_msg = next(m for m in inbox2["messages"] if "Password Reset" in m["Subject"])
        reset_otp = re.search(r"\b(\d{6})\b", reset_msg["Text"]).group(1)

        # Confirm password reset updates hashed_password and consumes challenge
        reset_res = await otp_service.confirm_password_reset_otp(
            db,
            email="verified.owner@example.com",
            otp_code=reset_otp,
            new_password="BrandNew!Password99",
        )
        assert reset_res["reset"] is True
        assert verify_password("BrandNew!Password99", user.password_hash)

        # Second attempt with already consumed password reset OTP must be rejected
        with pytest.raises(ValidationException):
            await otp_service.confirm_password_reset_otp(
                db,
                email="verified.owner@example.com",
                otp_code=reset_otp,
                new_password="AnotherPassword!11",
            )
    finally:
        await server.stop()
        get_settings.cache_clear()


@pytest.mark.asyncio
async def test_otp_expiry_and_max_attempts_lock(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("EMAIL_PROVIDER", "sandbox_noop")
    monkeypatch.setenv("OTP_MAX_ATTEMPTS", "2")
    get_settings.cache_clear()
    monkeypatch.setattr(otp_service, "_enforce_rate_limit", AsyncMock(return_value=None))

    try:
        user = User(
            id=uuid.uuid4(),
            email="locked@example.com",
            password_hash="old",
            full_name="Locked User",
            is_active=True,
            is_verified=False,
        )
        db = _StatefulOtpSession(user)
        await otp_service.send_email_verification_otp(db, user=user)
        challenge = db.challenges[0]

        # Exceed max attempts (max_attempts = 2)
        for _ in range(2):
            with pytest.raises(ValidationException):
                await otp_service._validate_and_consume_otp(
                    db, user=user, purpose=EmailOtpPurpose.EMAIL_VERIFICATION, otp_code="111111"
                )
        assert challenge.invalidated_at is not None

        # Next attempt finds no active challenge
        with pytest.raises(ValidationException) as no_active:
            await otp_service._validate_and_consume_otp(
                db, user=user, purpose=EmailOtpPurpose.EMAIL_VERIFICATION, otp_code="222222"
            )
        assert no_active.value.details["code"] == "OTP_NOT_FOUND"

        # Expired challenge test
        expired = EmailOtpChallenge(
            id=uuid.uuid4(),
            user_id=user.id,
            email=user.email,
            purpose=EmailOtpPurpose.EMAIL_VERIFICATION.value,
            otp_hash=otp_service._hash_otp_code(
                otp_code="741852",
                user_id=user.id,
                purpose=EmailOtpPurpose.EMAIL_VERIFICATION.value,
            ),
            expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),
            attempts_count=0,
            max_attempts=5,
            resend_count=0,
            last_sent_at=datetime.now(timezone.utc) - timedelta(minutes=11),
            created_at=datetime.now(timezone.utc) - timedelta(minutes=11),
        )
        db.challenges.append(expired)
        with pytest.raises(ValidationException) as expired_exc:
            await otp_service._validate_and_consume_otp(
                db, user=user, purpose=EmailOtpPurpose.EMAIL_VERIFICATION, otp_code="741852"
            )
        assert expired_exc.value.details["code"] == "OTP_EXPIRED"
        assert expired.invalidated_at is not None
    finally:
        get_settings.cache_clear()


@pytest.mark.asyncio
async def test_otp_router_http_endpoints_and_anonymous_reset_non_disclosure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from httpx import ASGITransport, AsyncClient

    from app.core.database import get_db_session
    from app.main import app
    from tests.tenancy_helpers import (
        create_mock_organization,
        create_mock_user,
        fastapi_dependency_overrides,
    )

    server = DevMailServerHandle(host="127.0.0.1", smtp_port=0, web_port=0)
    await server.start()
    try:
        monkeypatch.setenv("EMAIL_PROVIDER", "local_capture")
        monkeypatch.setenv("SMTP_HOST", "127.0.0.1")
        monkeypatch.setenv("SMTP_PORT", str(server.smtp_port))
        monkeypatch.setenv("OTP_RESEND_COOLDOWN_SECONDS", "0")
        get_settings.cache_clear()
        monkeypatch.setattr(otp_service, "_enforce_rate_limit", AsyncMock(return_value=None))

        user = create_mock_user(email="router.otp@example.com")
        user.is_verified = False
        user.is_platform_admin = False
        db = _StatefulOtpSession(user)
        org = create_mock_organization()

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
            with fastapi_dependency_overrides(app, user=user, org=org, mock_db=db):
                # 1. Send Email Verification OTP via router
                send_res = await ac.post("/api/v1/auth/verify-email/send")
                assert send_res.status_code == 200
                assert send_res.json()["data"]["delivery_status"] == "SENT"

                inbox = _http_get_json(f"http://127.0.0.1:{server.web_port}/api/v1/messages")
                otp_code = re.search(r"\b(\d{6})\b", inbox["messages"][0]["Text"]).group(1)

                # 2. Confirm Email Verification OTP via router
                conf_res = await ac.post(
                    "/api/v1/auth/verify-email/confirm", json={"otp_code": otp_code}
                )
                assert conf_res.status_code == 200
                assert conf_res.json()["data"]["is_verified"] is True

                # 3. Anonymous password reset request for unknown email returns neutral 200 without disclosure
                unknown_db = _StatefulOtpSession(create_mock_user(email="other@example.com"))
                unknown_db.user.is_active = False
                app.dependency_overrides[get_db_session] = lambda: unknown_db
                anon_req = await ac.post(
                    "/api/v1/auth/password-reset/request",
                    json={"email": "nobody@example.com"},
                )
                assert anon_req.status_code == 200
                assert anon_req.json()["data"]["accepted"] is True
                assert len(unknown_db.challenges) == 0

                # 4. Authenticated /email-logs endpoint returns sanitized delivery records without OTP leakage
                app.dependency_overrides[get_db_session] = lambda: db
                logs_res = await ac.get("/api/v1/auth/email-logs")
                assert logs_res.status_code == 200
                logs = logs_res.json()["data"]
                assert len(logs) >= 1
                assert otp_code not in json.dumps(logs)
    finally:
        await server.stop()
        get_settings.cache_clear()
