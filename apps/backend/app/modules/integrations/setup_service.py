"""
Unified Platform Service Vault & Customer Workspace Setup Readiness (Setup & Settings Hub).
Reuses existing TokenVaultService AES-256-GCM encryption, SSRF validation, IntegrationProvider,
Business/Subscription/CRM/WhatsApp/SEO/AI models without duplicating credential stores.
"""

from __future__ import annotations

import asyncio
import os
import uuid
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

from fastapi import status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import Permission, PermissionDeniedException
from app.core.config import get_settings
from app.core.exceptions import (
    BasePlatformException,
    ResourceNotFoundException,
    ValidationException,
)
from app.core.ssrf import validate_external_url
from app.core.tenancy import TenantContext
from app.modules.ai_engine.models import AiProvider
from app.modules.billing.models import CustomerSubscription, SubscriptionStatus
from app.modules.business.models import Business, BusinessLocation
from app.modules.crm.models import CrmSettings
from app.modules.identity.models import User
from app.modules.integrations.models import (
    IntegrationConnection,
    IntegrationProvider,
    PlatformServiceConnectionConfig,
    ProviderKey,
    ProviderOAuthConfig,
)
from app.modules.integrations.vault import TokenVaultService
from app.modules.integrations.whatsapp.models import WhatsAppTemplate
from app.modules.platform_ops.models import PlatformOpsAuditLog
from app.modules.seo.models import SeoBacklinkProviderConfig

PLATFORM_SERVICE_CATALOGUE: list[dict[str, Any]] = [
    {
        "service_key": "google_oauth",
        "display_name": "Google OAuth App (GBP, Ads, GA4, Search Console)",
        "category": "OAUTH_APP",
        "description": "Shared Google Cloud OAuth 2.0 application used across Google Business Profile, Google Ads, GA4, Search Console, and YouTube fallback.",
        "env_id_key": "GOOGLE_CLIENT_ID",
        "env_secret_key": "GOOGLE_CLIENT_SECRET",
        "primary_secret_label": "Google Client Secret",
        "secondary_secret_label": "Google Ads Developer Token",
        "callback_suffix": "/integrations/callback/google_business_profile",
        "fields": [
            {
                "key": "client_id",
                "label": "OAuth Client ID",
                "placeholder": "12345.apps.googleusercontent.com",
                "kind": "text",
            },
            {
                "key": "google_ads_access_level",
                "label": "Google Ads Access Tier",
                "placeholder": "TEST / BASIC / STANDARD",
                "kind": "text",
            },
            {
                "key": "gbp_pubsub_audience",
                "label": "GBP Pub/Sub Audience URL",
                "placeholder": "https://api.example.com/api/v1/integrations/webhooks/google_business_profile",
                "kind": "url",
            },
        ],
    },
    {
        "service_key": "google_calendar",
        "display_name": "Google Calendar Connector",
        "category": "CALENDAR",
        "description": "Enables two-way CRM activity sync when authorized Calendar OAuth scopes are connected.",
        "env_id_key": "GOOGLE_CALENDAR_CLIENT_ID",
        "env_secret_key": "GOOGLE_CALENDAR_CLIENT_SECRET",
        "primary_secret_label": "Calendar OAuth Client Secret",
        "secondary_secret_label": None,
        "callback_suffix": "/integrations/callback/google_calendar",
        "fields": [
            {
                "key": "client_id",
                "label": "Calendar OAuth Client ID",
                "placeholder": "Optional if shared with Google OAuth",
                "kind": "text",
            },
            {"key": "calendar_sync_enabled", "label": "Allow CRM Calendar Sync", "kind": "boolean"},
        ],
    },
    {
        "service_key": "meta_oauth",
        "display_name": "Meta App (Facebook, Instagram & Lead Ads)",
        "category": "OAUTH_APP",
        "description": "Meta Graph OAuth app powering Facebook Pages, Instagram Business publishing, Inbox, and Lead Ads forms when approved.",
        "env_id_key": "META_APP_ID",
        "env_secret_key": "META_APP_SECRET",
        "primary_secret_label": "Meta App Secret",
        "secondary_secret_label": "Webhook Verify Token",
        "callback_suffix": "/integrations/callback/facebook",
        "fields": [
            {
                "key": "client_id",
                "label": "Meta App ID",
                "placeholder": "Meta App ID",
                "kind": "text",
            },
            {
                "key": "graph_api_version",
                "label": "Graph API Version",
                "placeholder": "v27.0",
                "kind": "text",
            },
            {
                "key": "meta_lead_ads_approved",
                "label": "Meta Lead Ads Permission Approved",
                "kind": "boolean",
            },
        ],
    },
    {
        "service_key": "whatsapp_oauth",
        "display_name": "WhatsApp Business Platform (Cloud API)",
        "category": "OAUTH_APP",
        "description": "Meta Embedded Signup & Cloud API credentials for approved WhatsApp templates and CRM 1:1 messaging.",
        "env_id_key": "WHATSAPP_APP_ID",
        "env_secret_key": "WHATSAPP_APP_SECRET",
        "primary_secret_label": "WhatsApp App Secret",
        "secondary_secret_label": "Webhook Verify Token",
        "callback_suffix": "/integrations/webhooks/whatsapp_business",
        "fields": [
            {
                "key": "client_id",
                "label": "WhatsApp App ID",
                "placeholder": "Meta WhatsApp App ID",
                "kind": "text",
            },
            {
                "key": "embedded_signup_config_id",
                "label": "Embedded Signup Config ID",
                "placeholder": "Meta Login for Business Config ID",
                "kind": "text",
            },
            {
                "key": "graph_api_version",
                "label": "Cloud API Version",
                "placeholder": "v25.0",
                "kind": "text",
            },
        ],
    },
    {
        "service_key": "linkedin_oauth",
        "display_name": "LinkedIn Marketing & Organization App",
        "category": "OAUTH_APP",
        "description": "LinkedIn OAuth 2.0 application for organization posts, analytics, and Inbox comments.",
        "env_id_key": "LINKEDIN_CLIENT_ID",
        "env_secret_key": "LINKEDIN_CLIENT_SECRET",
        "primary_secret_label": "LinkedIn Client Secret",
        "secondary_secret_label": None,
        "callback_suffix": "/integrations/callback/linkedin",
        "fields": [
            {
                "key": "client_id",
                "label": "LinkedIn Client ID",
                "placeholder": "LinkedIn Client ID",
                "kind": "text",
            },
            {
                "key": "api_version",
                "label": "LinkedIn API Version",
                "placeholder": "202611",
                "kind": "text",
            },
        ],
    },
    {
        "service_key": "x_oauth",
        "display_name": "X (Twitter) API v2 App (Platform Default)",
        "category": "OAUTH_APP",
        "description": "Default X OAuth 2.0 PKCE client credentials (tenants on standard plans may also configure BYOK keys in Customer Setup).",
        "env_id_key": "X_CLIENT_ID",
        "env_secret_key": "X_CLIENT_SECRET",
        "primary_secret_label": "X Client Secret",
        "secondary_secret_label": "Webhook Consumer Secret",
        "callback_suffix": "/integrations/callback/x",
        "fields": [
            {
                "key": "client_id",
                "label": "X OAuth Client ID",
                "placeholder": "X Client ID",
                "kind": "text",
            },
            {
                "key": "webhooks_enabled",
                "label": "Enable X Account Activity Webhooks",
                "kind": "boolean",
            },
        ],
    },
    {
        "service_key": "youtube_oauth",
        "display_name": "YouTube Data v3 & Analytics v2",
        "category": "OAUTH_APP",
        "description": "Optional dedicated YouTube OAuth client (falls back to Google OAuth App if unset).",
        "env_id_key": "YOUTUBE_CLIENT_ID",
        "env_secret_key": "YOUTUBE_CLIENT_SECRET",
        "primary_secret_label": "YouTube Client Secret",
        "secondary_secret_label": None,
        "callback_suffix": "/integrations/callback/youtube",
        "fields": [
            {
                "key": "client_id",
                "label": "YouTube OAuth Client ID",
                "placeholder": "Optional override for Google Client ID",
                "kind": "text",
            },
            {
                "key": "app_verified",
                "label": "YouTube App Verified for Public Uploads",
                "kind": "boolean",
            },
        ],
    },
    {
        "service_key": "pinterest_oauth",
        "display_name": "Pinterest API v5 App",
        "category": "OAUTH_APP",
        "description": "Pinterest OAuth 2.0 app supporting Trial sandbox and Standard production Pin publishing.",
        "env_id_key": "PINTEREST_APP_ID",
        "env_secret_key": "PINTEREST_APP_SECRET",
        "primary_secret_label": "Pinterest App Secret",
        "secondary_secret_label": None,
        "callback_suffix": "/integrations/callback/pinterest",
        "fields": [
            {
                "key": "client_id",
                "label": "Pinterest App ID",
                "placeholder": "Pinterest App ID",
                "kind": "text",
            },
            {
                "key": "access_tier",
                "label": "Pinterest Access Tier",
                "placeholder": "TRIAL / STANDARD",
                "kind": "text",
            },
        ],
    },
    {
        "service_key": "tiktok_oauth",
        "display_name": "TikTok Open API v2 App",
        "category": "OAUTH_APP",
        "description": "TikTok Login Kit & Content Posting API v2 OAuth 2.0 app for short-form video publishing.",
        "env_id_key": "TIKTOK_CLIENT_KEY",
        "env_secret_key": "TIKTOK_CLIENT_SECRET",
        "primary_secret_label": "TikTok Client Secret",
        "secondary_secret_label": None,
        "callback_suffix": "/integrations/callback/tiktok",
        "fields": [
            {
                "key": "client_id",
                "label": "TikTok Client Key",
                "placeholder": "TikTok Client Key",
                "kind": "text",
            },
        ],
    },
    {
        "service_key": "smtp_email",
        "display_name": "Email & SMTP Delivery Gateway",
        "category": "EMAIL",
        "description": "Outbound transactional OTPs, scheduled BI reports, and CRM 1:1 emails (capture-only in DEV/Sandbox).",
        "env_id_key": "SMTP_HOST",
        "env_secret_key": "SMTP_PASSWORD",
        "primary_secret_label": "SMTP Password / API Key",
        "secondary_secret_label": None,
        "callback_suffix": None,
        "fields": [
            {
                "key": "email_provider",
                "label": "Provider Mode",
                "placeholder": "local_capture / smtp / sandbox_noop",
                "kind": "text",
            },
            {
                "key": "smtp_host",
                "label": "SMTP Host",
                "placeholder": "mailpit or smtp.example.com",
                "kind": "text",
            },
            {
                "key": "smtp_port",
                "label": "SMTP Port",
                "placeholder": "1025 or 587",
                "kind": "number",
            },
            {
                "key": "smtp_username",
                "label": "SMTP Username",
                "placeholder": "Optional",
                "kind": "text",
            },
            {
                "key": "smtp_from_email",
                "label": "From Email",
                "placeholder": "noreply@socionai.example.com",
                "kind": "text",
            },
            {"key": "use_tls", "label": "Use STARTTLS", "kind": "boolean"},
        ],
    },
    {
        "service_key": "stripe_billing",
        "display_name": "Stripe Billing & Subscriptions",
        "category": "BILLING",
        "description": "Stripe Checkout, subscriptions, portal billing, and webhook signature verification.",
        "env_id_key": "STRIPE_PUBLISHABLE_KEY",
        "env_secret_key": "STRIPE_SECRET_KEY",
        "primary_secret_label": "Stripe Secret Key (sk_*)",
        "secondary_secret_label": "Stripe Webhook Signing Secret (whsec_*)",
        "callback_suffix": "/billing/webhooks/stripe",
        "fields": [
            {
                "key": "publishable_key",
                "label": "Stripe Publishable Key",
                "placeholder": "pk_test_... / pk_live_...",
                "kind": "text",
            },
        ],
    },
    {
        "service_key": "razorpay_billing",
        "display_name": "Razorpay Billing Gateway",
        "category": "BILLING",
        "description": "Optional regional payment gateway for subscription invoices, UPI AutoPay, e-Mandates, and EMI.",
        "env_id_key": "RAZORPAY_KEY_ID",
        "env_secret_key": "RAZORPAY_KEY_SECRET",
        "primary_secret_label": "Razorpay Key Secret",
        "secondary_secret_label": "Razorpay Webhook Secret",
        "callback_suffix": "/billing/webhooks/razorpay",
        "fields": [
            {
                "key": "key_id",
                "label": "Razorpay Key ID",
                "placeholder": "rzp_test_... / rzp_live_...",
                "kind": "text",
            },
        ],
    },
    {
        "service_key": "twilio_sms",
        "display_name": "Twilio SMS & Mobile OTP",
        "category": "SMS",
        "description": "Global SMS OTP delivery for mobile verification and account security via Twilio REST API.",
        "env_id_key": "TWILIO_ACCOUNT_SID",
        "env_secret_key": "TWILIO_AUTH_TOKEN",
        "primary_secret_label": "Twilio Auth Token",
        "secondary_secret_label": None,
        "callback_suffix": None,
        "fields": [
            {
                "key": "account_sid",
                "label": "Twilio Account SID",
                "placeholder": "AC... (34-char Account SID)",
                "kind": "text",
            },
            {
                "key": "from_number",
                "label": "Twilio From Number (E.164)",
                "placeholder": "+14155550100",
                "kind": "text",
            },
        ],
    },
    {
        "service_key": "msg91_sms",
        "display_name": "MSG91 SMS & OTP (India DLT)",
        "category": "SMS",
        "description": "India DLT-compliant OTP and transactional SMS delivery via MSG91 Flow API.",
        "env_id_key": "MSG91_SENDER_ID",
        "env_secret_key": "MSG91_AUTH_KEY",
        "primary_secret_label": "MSG91 Auth Key",
        "secondary_secret_label": None,
        "callback_suffix": None,
        "fields": [
            {
                "key": "sender_id",
                "label": "DLT Sender ID (6 chars)",
                "placeholder": "SOCION",
                "kind": "text",
            },
            {
                "key": "otp_template_id",
                "label": "DLT OTP Template ID",
                "placeholder": "65f1a2b3c4d5e6f7a8b9c0d1",
                "kind": "text",
            },
        ],
    },
    {
        "service_key": "webhook_security",
        "display_name": "Inbound CRM & Social Webhook Signing",
        "category": "WEBHOOK",
        "description": "Shared HMAC verification key for custom CRM lead capture and webhook relay verification.",
        "env_id_key": None,
        "env_secret_key": "CRM_WEBHOOK_SHARED_SECRET",
        "primary_secret_label": "CRM Lead Webhook Signing Secret",
        "secondary_secret_label": None,
        "callback_suffix": "/crm/leads",
        "fields": [
            {
                "key": "replay_window_seconds",
                "label": "Replay Window (seconds)",
                "placeholder": "300",
                "kind": "number",
            },
        ],
    },
    {
        "service_key": "clamav_scanner",
        "display_name": "ClamAV Malware & Upload Scanner",
        "category": "SECURITY",
        "description": "TCP clamd daemon integration for scanning uploaded brand assets and media binaries.",
        "env_id_key": "CLAMAV_HOST",
        "env_secret_key": None,
        "primary_secret_label": None,
        "secondary_secret_label": None,
        "callback_suffix": None,
        "fields": [
            {
                "key": "clamav_host",
                "label": "ClamAV Host",
                "placeholder": "localhost",
                "kind": "text",
            },
            {
                "key": "clamav_port",
                "label": "ClamAV Port",
                "placeholder": "3310",
                "kind": "number",
            },
        ],
    },
    {
        "service_key": "cicd_remote_deploy",
        "display_name": "Remote CI/CD & DR Executor Target",
        "category": "INFRASTRUCTURE",
        "description": "Remote deployment & DR restore target configuration (GHCR + VPS SSH, Render/Vercel hooks, or Cloud container).",
        "env_id_key": "REMOTE_DEPLOY_TARGET",
        "env_secret_key": "REMOTE_DEPLOY_TOKEN",
        "primary_secret_label": "Deploy Webhook / SSH Token",
        "secondary_secret_label": None,
        "callback_suffix": None,
        "fields": [
            {
                "key": "deploy_target_type",
                "label": "Target Architecture (ghcr_vps / render_vercel / cloud_container)",
                "placeholder": "ghcr_vps",
                "kind": "text",
            },
            {
                "key": "deploy_endpoint",
                "label": "Deploy Host or Hook URL",
                "placeholder": "https://api.render.com/deploy/...",
                "kind": "text",
            },
        ],
    },
    {
        "service_key": "eas_mobile_build",
        "display_name": "Expo EAS Mobile Build & Submit",
        "category": "MOBILE",
        "description": "Expo Application Services (EAS) credentials for native Android APK/AAB and iOS IPA builds.",
        "env_id_key": "EXPO_PROJECT_ID",
        "env_secret_key": "EXPO_TOKEN",
        "primary_secret_label": "Expo Access Token (EXPO_TOKEN)",
        "secondary_secret_label": None,
        "callback_suffix": None,
        "fields": [
            {
                "key": "expo_project_id",
                "label": "Expo Project ID",
                "placeholder": "00000000-0000-0000-0000-000000000000",
                "kind": "text",
            },
            {
                "key": "default_profile",
                "label": "Default EAS Profile (development / qa / production)",
                "placeholder": "qa",
                "kind": "text",
            },
        ],
    },
    {
        "service_key": "gemini_ai",
        "display_name": "Google Gemini AI API",
        "category": "AI",
        "description": "Primary LLM provider for copywriting, analytics summaries, and AI Studio workflows.",
        "env_id_key": "GEMINI_DEFAULT_MODEL",
        "env_secret_key": "GEMINI_API_KEY",
        "primary_secret_label": "Gemini API Key",
        "secondary_secret_label": None,
        "callback_suffix": None,
        "fields": [
            {
                "key": "default_model",
                "label": "Default Model",
                "placeholder": "gemini-2.5-flash",
                "kind": "text",
            },
        ],
    },
    {
        "service_key": "openai_ai",
        "display_name": "OpenAI GPT API",
        "category": "AI",
        "description": "Fallback LLM and image generation provider managed with encrypted credentials.",
        "env_id_key": "OPENAI_DEFAULT_MODEL",
        "env_secret_key": "OPENAI_API_KEY",
        "primary_secret_label": "OpenAI API Key (sk-...)",
        "secondary_secret_label": None,
        "callback_suffix": None,
        "fields": [
            {
                "key": "default_model",
                "label": "Default Model",
                "placeholder": "gpt-4o",
                "kind": "text",
            },
        ],
    },
    {
        "service_key": "anthropic_ai",
        "display_name": "Anthropic Claude API",
        "category": "AI",
        "description": "Fallback LLM provider for long-form content and safety-reviewed drafts.",
        "env_id_key": "ANTHROPIC_DEFAULT_MODEL",
        "env_secret_key": "ANTHROPIC_API_KEY",
        "primary_secret_label": "Anthropic API Key (sk-ant-...)",
        "secondary_secret_label": None,
        "callback_suffix": None,
        "fields": [
            {
                "key": "default_model",
                "label": "Default Model",
                "placeholder": "claude-sonnet-4",
                "kind": "text",
            },
        ],
    },
    {
        "service_key": "stability_ai",
        "display_name": "Stability AI Image Generation",
        "category": "AI",
        "description": "External image generation provider for Creative Studio campaigns.",
        "env_id_key": None,
        "env_secret_key": "STABILITY_API_KEY",
        "primary_secret_label": "Stability API Key",
        "secondary_secret_label": None,
        "callback_suffix": None,
        "fields": [
            {
                "key": "api_base_url",
                "label": "API Base URL",
                "placeholder": "https://api.stability.ai",
                "kind": "text",
            },
        ],
    },
    {
        "service_key": "replicate_ai",
        "display_name": "Replicate Multi-Modal AI",
        "category": "AI",
        "description": "External video and specialty model inference provider.",
        "env_id_key": None,
        "env_secret_key": "REPLICATE_API_TOKEN",
        "primary_secret_label": "Replicate API Token",
        "secondary_secret_label": None,
        "callback_suffix": None,
        "fields": [
            {
                "key": "default_model",
                "label": "Default Model Slug",
                "placeholder": "owner/model-name",
                "kind": "text",
            },
        ],
    },
    {
        "service_key": "apple_signin",
        "display_name": "Sign in with Apple (SSO)",
        "category": "SSO",
        "description": "Apple Services ID, Team ID, Key ID, and private key for iOS/Web Sign in with Apple.",
        "env_id_key": "APPLE_CLIENT_ID",
        "env_secret_key": "APPLE_PRIVATE_KEY",
        "primary_secret_label": "Apple Private Key (.p8 PEM)",
        "secondary_secret_label": None,
        "callback_suffix": "/integrations/callback/apple",
        "fields": [
            {
                "key": "client_id",
                "label": "Apple Services / Client ID",
                "placeholder": "com.socionai.app.service",
                "kind": "text",
            },
            {
                "key": "team_id",
                "label": "Apple Team ID",
                "placeholder": "ABCDE12345",
                "kind": "text",
            },
            {
                "key": "key_id",
                "label": "Apple Key ID",
                "placeholder": "12345ABCDE",
                "kind": "text",
            },
        ],
    },
    {
        "service_key": "s3_storage",
        "display_name": "Object Storage (S3 / R2 / MinIO)",
        "category": "STORAGE",
        "description": "S3-compatible object storage for media assets, brand kits, and pre-signed uploads.",
        "env_id_key": "S3_BUCKET_NAME",
        "env_secret_key": "S3_SECRET_ACCESS_KEY",
        "primary_secret_label": "S3 Secret Access Key",
        "secondary_secret_label": None,
        "callback_suffix": None,
        "fields": [
            {
                "key": "endpoint_url",
                "label": "Endpoint URL",
                "placeholder": "http://minio:9000 or https://s3.amazonaws.com",
                "kind": "text",
            },
            {
                "key": "bucket_name",
                "label": "Bucket Name",
                "placeholder": "socionai-media",
                "kind": "text",
            },
            {
                "key": "region",
                "label": "Region",
                "placeholder": "us-east-1",
                "kind": "text",
            },
            {
                "key": "access_key_id",
                "label": "Access Key ID",
                "placeholder": "AKIA...",
                "kind": "text",
            },
        ],
    },
    {
        "service_key": "twilio_voice",
        "display_name": "Twilio Voice & WebRTC Telephony",
        "category": "TELEPHONY",
        "description": "Cloud voice calling, outbound softphone, and call recording webhooks via Twilio.",
        "env_id_key": "TWILIO_ACCOUNT_SID",
        "env_secret_key": "TWILIO_AUTH_TOKEN",
        "primary_secret_label": "Twilio Auth Token",
        "secondary_secret_label": "TwiML App / API Key Secret",
        "callback_suffix": "/telephony/webhooks/twilio",
        "fields": [
            {
                "key": "account_sid",
                "label": "Account SID",
                "placeholder": "AC...",
                "kind": "text",
            },
            {
                "key": "from_number",
                "label": "Caller ID / Voice Number (E.164)",
                "placeholder": "+15551234567",
                "kind": "text",
            },
        ],
    },
    {
        "service_key": "exotel_voice",
        "display_name": "Exotel Cloud Telephony (India)",
        "category": "TELEPHONY",
        "description": "Regional cloud telephony and IVR routing provider for India workspaces.",
        "env_id_key": "EXOTEL_ACCOUNT_SID",
        "env_secret_key": "EXOTEL_API_TOKEN",
        "primary_secret_label": "Exotel API Token",
        "secondary_secret_label": None,
        "callback_suffix": "/telephony/webhooks/exotel",
        "fields": [
            {
                "key": "account_sid",
                "label": "Exotel SID",
                "placeholder": "exotel_sid",
                "kind": "text",
            },
            {
                "key": "api_key",
                "label": "Exotel API Key",
                "placeholder": "api_key",
                "kind": "text",
            },
            {
                "key": "subdomain",
                "label": "Exotel Subdomain",
                "placeholder": "api.exotel.com",
                "kind": "text",
            },
        ],
    },
    {
        "service_key": "plivo_voice",
        "display_name": "Plivo Voice API",
        "category": "TELEPHONY",
        "description": "Programmable voice and SIP trunking provider for global calling.",
        "env_id_key": "PLIVO_AUTH_ID",
        "env_secret_key": "PLIVO_AUTH_TOKEN",
        "primary_secret_label": "Plivo Auth Token",
        "secondary_secret_label": None,
        "callback_suffix": "/telephony/webhooks/plivo",
        "fields": [
            {
                "key": "auth_id",
                "label": "Plivo Auth ID",
                "placeholder": "MA...",
                "kind": "text",
            },
            {
                "key": "from_number",
                "label": "Caller ID (E.164)",
                "placeholder": "+15551234567",
                "kind": "text",
            },
        ],
    },
]

CATALOGUE_BY_KEY = {item["service_key"]: item for item in PLATFORM_SERVICE_CATALOGUE}
ENV_TO_SERVICE_KEY = {
    "GOOGLE_CLIENT_ID": "google_oauth",
    "META_APP_ID": "meta_oauth",
    "LINKEDIN_CLIENT_ID": "linkedin_oauth",
    "X_CLIENT_ID": "x_oauth",
    "YOUTUBE_CLIENT_ID": "youtube_oauth",
    "PINTEREST_APP_ID": "pinterest_oauth",
    "TIKTOK_CLIENT_KEY": "tiktok_oauth",
    "WHATSAPP_APP_ID": "whatsapp_oauth",
}


class PlatformServiceConnectionUpdateRequest(BaseModel):
    mode: str | None = Field(default=None, pattern="^(SANDBOX|LIVE)$")
    is_enabled: bool | None = None
    config_json: dict[str, Any] | None = None
    primary_secret: str | None = Field(default=None, max_length=2048)
    secondary_secret: str | None = Field(default=None, max_length=2048)
    clear_primary_secret: bool = False
    clear_secondary_secret: bool = False


def _mask_secret_hint(secret: str) -> str:
    clean = secret.strip()
    if len(clean) <= 4:
        return "****"
    return f"****{clean[-4:]}"


def _build_aad(service_key: str, slot: str) -> bytes:
    return f"platform_service:{service_key}|slot:{slot}".encode("utf-8")


def _read_env_or_setting(key: str | None) -> str:
    if not key:
        return ""
    settings = get_settings()
    val = os.environ.get(key)
    if val:
        return val.strip()
    attr = getattr(settings, key, "")
    return str(attr or "").strip()


def _default_config_for_spec(spec: dict[str, Any]) -> dict[str, Any]:
    settings = get_settings()
    service_key = spec["service_key"]
    if service_key == "google_oauth":
        return {
            "client_id": _read_env_or_setting("GOOGLE_CLIENT_ID"),
            "google_ads_access_level": settings.GOOGLE_ADS_PROJECT_ACCESS_LEVEL,
            "gbp_pubsub_audience": settings.GOOGLE_GBP_PUBSUB_AUDIENCE,
        }
    if service_key == "meta_oauth":
        return {
            "client_id": _read_env_or_setting("META_APP_ID"),
            "graph_api_version": settings.META_GRAPH_API_VERSION,
            "meta_lead_ads_approved": False,
        }
    if service_key == "whatsapp_oauth":
        return {
            "client_id": _read_env_or_setting("WHATSAPP_APP_ID"),
            "embedded_signup_config_id": settings.WHATSAPP_EMBEDDED_SIGNUP_CONFIG_ID,
            "graph_api_version": settings.WHATSAPP_GRAPH_API_VERSION,
        }
    if service_key == "linkedin_oauth":
        return {
            "client_id": _read_env_or_setting("LINKEDIN_CLIENT_ID"),
            "api_version": settings.LINKEDIN_API_VERSION,
        }
    if service_key == "x_oauth":
        return {
            "client_id": _read_env_or_setting("X_CLIENT_ID"),
            "webhooks_enabled": settings.X_WEBHOOKS_ENABLED,
        }
    if service_key == "youtube_oauth":
        return {
            "client_id": _read_env_or_setting("YOUTUBE_CLIENT_ID"),
            "app_verified": settings.YOUTUBE_APP_VERIFIED,
        }
    if service_key == "pinterest_oauth":
        return {
            "client_id": _read_env_or_setting("PINTEREST_APP_ID"),
            "access_tier": settings.PINTEREST_ACCESS_TIER,
        }
    if service_key == "smtp_email":
        return {
            "email_provider": settings.EMAIL_PROVIDER,
            "smtp_host": settings.SMTP_HOST,
            "smtp_port": settings.SMTP_PORT,
            "smtp_username": settings.SMTP_USERNAME,
            "smtp_from_email": settings.SMTP_FROM_EMAIL,
            "use_tls": settings.EMAIL_USE_TLS,
        }
    if service_key == "google_calendar":
        return {"client_id": "", "calendar_sync_enabled": False}
    if service_key == "stripe_billing":
        return {"publishable_key": _read_env_or_setting("STRIPE_PUBLISHABLE_KEY")}
    if service_key == "razorpay_billing":
        return {"key_id": _read_env_or_setting("RAZORPAY_KEY_ID")}
    if service_key == "twilio_sms":
        return {
            "account_sid": _read_env_or_setting("TWILIO_ACCOUNT_SID"),
            "from_number": _read_env_or_setting("TWILIO_FROM_NUMBER"),
        }
    if service_key == "msg91_sms":
        return {
            "sender_id": _read_env_or_setting("MSG91_SENDER_ID"),
            "otp_template_id": _read_env_or_setting("MSG91_OTP_TEMPLATE_ID"),
        }
    if service_key == "webhook_security":
        return {"replay_window_seconds": settings.WEBHOOK_REPLAY_WINDOW_SECONDS}
    if service_key == "clamav_scanner":
        return {
            "clamav_host": _read_env_or_setting("CLAMAV_HOST") or "localhost",
            "clamav_port": int(_read_env_or_setting("CLAMAV_PORT") or 3310),
        }
    if service_key == "cicd_remote_deploy":
        return {
            "deploy_target_type": _read_env_or_setting("REMOTE_DEPLOY_TARGET") or "ghcr_vps",
            "deploy_endpoint": _read_env_or_setting("REMOTE_DEPLOY_ENDPOINT") or "",
        }
    if service_key == "eas_mobile_build":
        return {
            "expo_project_id": _read_env_or_setting("EXPO_PROJECT_ID") or "",
            "default_profile": "qa",
        }
    return {}


def _serialize_service(
    spec: dict[str, Any], row: PlatformServiceConnectionConfig | None
) -> dict[str, Any]:
    settings = get_settings()
    defaults = _default_config_for_spec(spec)
    merged_cfg = {**defaults, **((row.config_json or {}) if row else {})}

    env_id = _read_env_or_setting(spec.get("env_id_key"))
    env_sec = _read_env_or_setting(spec.get("env_secret_key"))
    env_configured = bool(env_id and env_sec) if spec.get("env_id_key") else bool(env_sec)
    if spec["service_key"] == "smtp_email":
        env_configured = bool(merged_cfg.get("smtp_host"))

    has_primary_secret = bool(row and row.primary_secret_encrypted) or bool(env_sec)
    has_secondary_secret = bool(row and row.secondary_secret_encrypted)

    vault_id = str(
        merged_cfg.get("client_id")
        or merged_cfg.get("publishable_key")
        or merged_cfg.get("key_id")
        or merged_cfg.get("smtp_host")
        or ""
    ).strip()
    vault_configured = bool(row and (row.primary_secret_encrypted or vault_id) and row.is_enabled)

    if env_configured:
        effective_source = "ENV"
    elif vault_configured:
        effective_source = "VAULT"
    elif settings.ENABLE_SANDBOX_MODE:
        effective_source = "SANDBOX_FALLBACK"
    else:
        effective_source = "UNCONFIGURED"

    callback_suffix = spec.get("callback_suffix")
    callback_hint = (
        f"{settings.CORS_ORIGINS[0].rstrip('/')}{callback_suffix}"
        if callback_suffix and settings.CORS_ORIGINS and "/integrations/callback" in callback_suffix
        else (f"{settings.API_V1_PREFIX}{callback_suffix}" if callback_suffix else None)
    )

    return {
        "service_key": spec["service_key"],
        "display_name": spec["display_name"],
        "category": spec["category"],
        "description": spec["description"],
        "mode": row.mode if row else ("SANDBOX" if settings.ENABLE_SANDBOX_MODE else "LIVE"),
        "is_enabled": row.is_enabled if row else True,
        "config_json": merged_cfg,
        "fields": spec["fields"],
        "primary_secret_label": spec.get("primary_secret_label"),
        "secondary_secret_label": spec.get("secondary_secret_label"),
        "has_primary_secret": has_primary_secret,
        "primary_secret_hint": (
            row.primary_secret_hint
            if row and row.primary_secret_hint
            else (_mask_secret_hint(env_sec) if env_sec else None)
        ),
        "has_secondary_secret": has_secondary_secret,
        "secondary_secret_hint": row.secondary_secret_hint if row else None,
        "env_configured": env_configured,
        "vault_configured": vault_configured,
        "effective_source": effective_source,
        "callback_url_hint": callback_hint,
        "last_tested_at": row.last_tested_at.isoformat() if row and row.last_tested_at else None,
        "last_test_status": row.last_test_status if row else None,
        "last_test_message": row.last_test_message if row else None,
    }


async def list_platform_service_connections(db: AsyncSession) -> list[dict[str, Any]]:
    rows = list((await db.execute(select(PlatformServiceConnectionConfig))).scalars().all())
    by_key = {r.service_key: r for r in rows}
    return [
        _serialize_service(spec, by_key.get(spec["service_key"]))
        for spec in PLATFORM_SERVICE_CATALOGUE
    ]


async def upsert_platform_service_connection(
    db: AsyncSession,
    *,
    service_key: str,
    dto: PlatformServiceConnectionUpdateRequest,
    actor: User,
) -> dict[str, Any]:
    spec = CATALOGUE_BY_KEY.get(service_key)
    if spec is None:
        raise ResourceNotFoundException("PlatformServiceConnection", service_key)

    row = (
        await db.execute(
            select(PlatformServiceConnectionConfig).where(
                PlatformServiceConnectionConfig.service_key == service_key
            )
        )
    ).scalar_one_or_none()
    if row is None:
        row = PlatformServiceConnectionConfig(
            id=uuid.uuid4(),
            service_key=service_key,
            display_name=spec["display_name"],
            category=spec["category"],
            mode="SANDBOX" if get_settings().ENABLE_SANDBOX_MODE else "LIVE",
            is_enabled=True,
            config_json=_default_config_for_spec(spec),
        )
        db.add(row)

    if dto.mode is not None:
        row.mode = dto.mode
    if dto.is_enabled is not None:
        row.is_enabled = dto.is_enabled
    if dto.config_json is not None:
        allowed_keys = {f["key"] for f in spec["fields"]}
        clean_cfg = dict(row.config_json or {})
        for key, val in dto.config_json.items():
            if key not in allowed_keys:
                continue
            if isinstance(val, str) and (key.endswith("_url") or "audience" in key):
                clean_url = val.strip()
                if clean_url:
                    parsed_host = (urlparse(clean_url).hostname or "").lower()
                    if get_settings().ENVIRONMENT == "production" or parsed_host not in {
                        "localhost",
                        "127.0.0.1",
                    }:
                        await validate_external_url(clean_url)
            clean_cfg[key] = val
        row.config_json = clean_cfg

    vault = TokenVaultService()
    if dto.clear_primary_secret:
        row.primary_secret_encrypted = None
        row.primary_secret_hint = None
    elif dto.primary_secret and dto.primary_secret.strip():
        secret_val = dto.primary_secret.strip()
        enc, _ = vault.encrypt_secret(secret_val, aad=_build_aad(service_key, "primary"))
        row.primary_secret_encrypted = enc
        row.primary_secret_hint = _mask_secret_hint(secret_val)

    if dto.clear_secondary_secret:
        row.secondary_secret_encrypted = None
        row.secondary_secret_hint = None
    elif dto.secondary_secret and dto.secondary_secret.strip():
        sec2 = dto.secondary_secret.strip()
        enc2, _ = vault.encrypt_secret(sec2, aad=_build_aad(service_key, "secondary"))
        row.secondary_secret_encrypted = enc2
        row.secondary_secret_hint = _mask_secret_hint(sec2)

    row.updated_by_user_id = actor.id
    db.add(
        PlatformOpsAuditLog(
            id=uuid.uuid4(),
            environment_key=get_settings().ENVIRONMENT.upper(),
            actor_user_id=actor.id,
            actor_role=getattr(actor, "platform_role", None) or "ADMIN",
            action="platform_service:config_updated",
            resource_type="platform_service_config",
            resource_id=service_key,
            details_json={
                "service_key": service_key,
                "mode": row.mode,
                "is_enabled": row.is_enabled,
                "secret_updated": bool(dto.primary_secret or dto.secondary_secret),
            },
        )
    )
    await db.commit()
    await db.refresh(row)
    return _serialize_service(spec, row)


async def test_platform_service_connection(
    db: AsyncSession,
    *,
    service_key: str,
    actor: User,
) -> dict[str, Any]:
    spec = CATALOGUE_BY_KEY.get(service_key)
    if spec is None:
        raise ResourceNotFoundException("PlatformServiceConnection", service_key)

    row = (
        await db.execute(
            select(PlatformServiceConnectionConfig).where(
                PlatformServiceConnectionConfig.service_key == service_key
            )
        )
    ).scalar_one_or_none()
    if row is None:
        row = PlatformServiceConnectionConfig(
            id=uuid.uuid4(),
            service_key=service_key,
            display_name=spec["display_name"],
            category=spec["category"],
            mode="SANDBOX" if get_settings().ENABLE_SANDBOX_MODE else "LIVE",
            is_enabled=True,
            config_json=_default_config_for_spec(spec),
        )
        db.add(row)

    settings = get_settings()
    serialized = _serialize_service(spec, row)
    now = datetime.now(timezone.utc)
    test_status = "SANDBOX_READY" if settings.ENABLE_SANDBOX_MODE else "WARNING"
    message = f"{spec['display_name']} checked."

    if not row.is_enabled:
        test_status = "WARNING"
        message = "Service is currently disabled by administrator."
    elif service_key == "smtp_email":
        host = str(serialized["config_json"].get("smtp_host") or settings.SMTP_HOST).strip()
        port = int(serialized["config_json"].get("smtp_port") or settings.SMTP_PORT or 1025)
        if not host:
            test_status = "FAILED"
            message = "SMTP host is missing."
        elif (
            settings.ENABLE_SANDBOX_MODE
            and str(serialized["config_json"].get("email_provider") or settings.EMAIL_PROVIDER)
            == "sandbox_noop"
        ):
            test_status = "SANDBOX_READY"
            message = "Email provider running in safe sandbox_noop mode."
        else:
            try:
                _, writer = await asyncio.wait_for(asyncio.open_connection(host, port), timeout=2.5)
                writer.close()
                await writer.wait_closed()
                test_status = "PASSED"
                message = f"SMTP socket reachable on {host}:{port}."
            except Exception as exc:
                test_status = "SANDBOX_READY" if settings.ENABLE_SANDBOX_MODE else "FAILED"
                message = (
                    f"SMTP socket not reachable on {host}:{port} ({type(exc).__name__}); capture sandbox fallback applies."
                    if settings.ENABLE_SANDBOX_MODE
                    else f"SMTP socket unreachable on {host}:{port} ({type(exc).__name__})."
                )
    elif service_key == "clamav_scanner":
        import ipaddress
        import socket

        host = str(serialized["config_json"].get("clamav_host") or "localhost").strip()
        port = int(serialized["config_json"].get("clamav_port") or 3310)
        if not (1 <= port <= 65535):
            test_status = "FAILED"
            message = f"Invalid ClamAV port: {port}."
        else:
            is_metadata = host == "169.254.169.254" or host.lower().startswith("metadata.")
            if not is_metadata:
                try:
                    ip_obj = ipaddress.ip_address(host)
                    is_metadata = ip_obj.is_link_local or ip_obj.is_multicast
                except ValueError:
                    pass
            if is_metadata:
                test_status = "FAILED"
                message = "ClamAV host cannot target link-local or metadata endpoints."
            else:

                def _ping_clamav() -> bytes:
                    with socket.create_connection((host, port), timeout=3) as sock:
                        sock.sendall(b"zPING\x00")
                        return sock.recv(64)

                try:
                    reply = await asyncio.to_thread(_ping_clamav)
                    if b"PONG" in reply:
                        test_status = "PASSED"
                        message = f"ClamAV daemon responded PONG on {host}:{port}."
                    else:
                        test_status = "FAILED"
                        message = f"Unexpected ClamAV response on {host}:{port}."
                except Exception as exc:
                    test_status = "SANDBOX_READY" if settings.ENABLE_SANDBOX_MODE else "FAILED"
                    message = (
                        f"ClamAV daemon not reachable on {host}:{port} ({type(exc).__name__}); built-in EICAR/extension checks remain active."
                        if settings.ENABLE_SANDBOX_MODE
                        else f"ClamAV daemon unreachable on {host}:{port} ({type(exc).__name__})."
                    )
    elif service_key == "cicd_remote_deploy":
        endpoint = str(serialized["config_json"].get("deploy_endpoint") or "").strip()
        has_sec = bool(serialized["has_primary_secret"])
        if endpoint and has_sec:
            test_status = "PASSED"
            message = f"Remote CI/CD target '{serialized['config_json'].get('deploy_target_type', 'ghcr_vps')}' configured."
        elif settings.ENABLE_SANDBOX_MODE:
            test_status = "SANDBOX_READY"
            message = "Local DEV orchestrator active; configure remote endpoint & GitHub Secrets for QA/PROD."
        else:
            test_status = "FAILED"
            message = "Remote deploy endpoint or token is missing."
    elif service_key == "eas_mobile_build":
        proj_id = str(serialized["config_json"].get("expo_project_id") or "").strip()
        has_sec = bool(serialized["has_primary_secret"])
        if proj_id and has_sec:
            test_status = "PASSED"
            message = "Expo EAS project ID and EXPO_TOKEN verified in store."
        elif settings.ENABLE_SANDBOX_MODE:
            test_status = "SANDBOX_READY"
            message = "Local Android JS bundle export active; configure EXPO_TOKEN for cloud EAS APK/IPA builds."
        else:
            test_status = "FAILED"
            message = "Expo Project ID or EXPO_TOKEN is missing."
    elif service_key in {"stripe_billing", "razorpay_billing"}:
        if serialized["env_configured"] or serialized["vault_configured"]:
            test_status = "PASSED"
            message = f"Billing credentials present ({serialized['effective_source']}); live charges require non-sandbox environment."
        elif settings.ENABLE_SANDBOX_MODE:
            test_status = "SANDBOX_READY"
            message = (
                "Mock/Sandbox billing active; configure real keys before switching to LIVE mode."
            )
        else:
            test_status = "FAILED"
            message = "Billing API secret is missing."
    elif service_key in {"twilio_sms", "msg91_sms"}:
        cfg = serialized["config_json"]
        has_ids = (
            bool(str(cfg.get("account_sid") or _read_env_or_setting("TWILIO_ACCOUNT_SID") or "").strip())
            and bool(str(cfg.get("from_number") or _read_env_or_setting("TWILIO_FROM_NUMBER") or "").strip())
            if service_key == "twilio_sms"
            else bool(str(cfg.get("sender_id") or _read_env_or_setting("MSG91_SENDER_ID") or "").strip())
            and bool(str(cfg.get("otp_template_id") or _read_env_or_setting("MSG91_OTP_TEMPLATE_ID") or "").strip())
        )
        if has_ids and serialized["has_primary_secret"]:
            test_status = "PASSED"
            message = f"SMS OTP credentials verified in {serialized['effective_source']} store; live SMS activates when mode=LIVE in non-sandbox env."
        elif settings.ENABLE_SANDBOX_MODE:
            test_status = "SANDBOX_READY"
            message = "Sandbox SMS capture active; save provider credentials in AES-256-GCM vault to activate live OTP delivery."
        else:
            test_status = "FAILED"
            message = "SMS provider identifier, template/sender, or secret key is missing."
    elif service_key in {"gemini_ai", "openai_ai", "anthropic_ai", "stability_ai", "replicate_ai"}:
        if serialized["has_primary_secret"]:
            test_status = "PASSED"
            message = f"AI provider key stored securely ({serialized['effective_source']}); ready for live routing when enabled."
        elif settings.ENABLE_SANDBOX_MODE:
            test_status = "SANDBOX_READY"
            message = "Sandbox AI mode active; add API key in AES-256-GCM vault to activate live generation."
        else:
            test_status = "FAILED"
            message = "AI provider API key is missing."
    elif service_key == "apple_signin":
        cfg = serialized["config_json"]
        has_ids = bool(str(cfg.get("client_id") or "").strip()) and bool(
            str(cfg.get("team_id") or "").strip()
        )
        if has_ids and serialized["has_primary_secret"]:
            test_status = "PASSED"
            message = f"Apple Sign-In credentials verified in {serialized['effective_source']} store."
        elif settings.ENABLE_SANDBOX_MODE:
            test_status = "SANDBOX_READY"
            message = "Sandbox Apple Sign-In active; add Services ID, Team ID, Key ID, and .p8 key for live SSO."
        else:
            test_status = "FAILED"
            message = "Apple Client ID, Team ID, or private key is missing."
    elif service_key == "s3_storage":
        cfg = serialized["config_json"]
        has_cfg = bool(str(cfg.get("bucket_name") or "").strip()) and bool(
            str(cfg.get("endpoint_url") or "").strip()
        )
        if has_cfg and serialized["has_primary_secret"]:
            test_status = "PASSED"
            message = f"Object storage configuration verified ({serialized['effective_source']})."
        elif settings.ENABLE_SANDBOX_MODE:
            test_status = "SANDBOX_READY"
            message = "Local MinIO storage active; configure S3/R2 bucket and keys here for cloud deployments."
        else:
            test_status = "FAILED"
            message = "Storage endpoint, bucket name, or secret key is missing."
    elif service_key in {"twilio_voice", "exotel_voice", "plivo_voice"}:
        cfg = serialized["config_json"]
        has_id = bool(str(cfg.get("account_sid") or cfg.get("auth_id") or "").strip())
        if has_id and serialized["has_primary_secret"]:
            test_status = "PASSED"
            message = f"Telephony credentials verified in {serialized['effective_source']} store."
        elif settings.ENABLE_SANDBOX_MODE:
            test_status = "SANDBOX_READY"
            message = "Sandbox WebRTC dialer active; configure provider credentials to activate live calling."
        else:
            test_status = "FAILED"
            message = "Telephony account ID or auth token is missing."
    else:
        cid = str(
            serialized["config_json"].get("client_id")
            or _read_env_or_setting(spec.get("env_id_key"))
            or ""
        ).strip()
        has_sec = bool(serialized["has_primary_secret"])
        if cid and has_sec:
            test_status = "PASSED"
            message = (
                f"OAuth / service credentials verified in {serialized['effective_source']} store."
            )
        elif settings.ENABLE_SANDBOX_MODE:
            test_status = "SANDBOX_READY"
            message = "Running with deterministic Sandbox OAuth simulation until production credentials are supplied."
        else:
            test_status = "FAILED"
            message = "Client ID or Client Secret is missing for live mode."

    row.last_tested_at = now
    row.last_test_status = test_status
    row.last_test_message = message[:400]
    row.updated_by_user_id = actor.id
    await db.commit()
    return {
        "service_key": service_key,
        "status": test_status,
        "message": row.last_test_message,
        "checked_at": now.isoformat(),
    }


async def resolve_platform_vault_oauth_pair(
    db: AsyncSession, oauth_cfg: ProviderOAuthConfig
) -> tuple[str, str] | None:
    """Reads decrypted (client_id, client_secret) from PlatformServiceConnectionConfig when env vars are unset."""
    service_key = ENV_TO_SERVICE_KEY.get(oauth_cfg.client_id_env_var)
    if not service_key:
        return None
    row = (
        await db.execute(
            select(PlatformServiceConnectionConfig).where(
                PlatformServiceConnectionConfig.service_key == service_key,
                PlatformServiceConnectionConfig.is_enabled.is_(True),
            )
        )
    ).scalar_one_or_none()
    if row is None and service_key == "youtube_oauth":
        row = (
            await db.execute(
                select(PlatformServiceConnectionConfig).where(
                    PlatformServiceConnectionConfig.service_key == "google_oauth",
                    PlatformServiceConnectionConfig.is_enabled.is_(True),
                )
            )
        ).scalar_one_or_none()
    if row is None or not row.primary_secret_encrypted:
        return None
    cid = str((row.config_json or {}).get("client_id") or "").strip()
    if not cid:
        return None
    secret, _ = TokenVaultService().decrypt_secret(
        row.primary_secret_encrypted, aad=_build_aad(row.service_key, "primary")
    )
    return cid, secret


async def get_workspace_setup_readiness(
    db: AsyncSession, *, tenant_context: TenantContext
) -> dict[str, Any]:
    """Consolidated customer workspace onboarding & service connection readiness checklist."""
    if not tenant_context.has_permission(Permission.INTEGRATIONS_VIEW.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_VIEW.value)
    settings = get_settings()
    org_id = tenant_context.organization.id

    businesses_count = int(
        (
            await db.execute(
                select(func.count(Business.id)).where(
                    Business.organization_id == org_id,
                    Business.is_deleted.is_(False),
                )
            )
        ).scalar()
        or 0
    )
    locations_count = int(
        (
            await db.execute(
                select(func.count(BusinessLocation.id)).where(
                    BusinessLocation.organization_id == org_id,
                    BusinessLocation.is_deleted.is_(False),
                )
            )
        ).scalar()
        or 0
    )

    sub = (
        await db.execute(
            select(CustomerSubscription)
            .where(CustomerSubscription.organization_id == org_id)
            .order_by(CustomerSubscription.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    sub_status = str(sub.status) if sub else SubscriptionStatus.TRIALING.value

    providers_total = int(
        (
            await db.execute(
                select(func.count(IntegrationProvider.id)).where(
                    IntegrationProvider.is_active.is_(True)
                )
            )
        ).scalar()
        or 0
    )
    connections = list(
        (
            await db.execute(
                select(IntegrationConnection, IntegrationProvider.provider_key)
                .join(
                    IntegrationProvider, IntegrationProvider.id == IntegrationConnection.provider_id
                )
                .where(
                    IntegrationConnection.organization_id == org_id,
                    IntegrationConnection.is_deleted.is_(False),
                    IntegrationConnection.status == "CONNECTED",
                )
            )
        ).all()
    )
    connected_keys = {pkey for _, pkey in connections}
    x_byok_configured = any(
        bool(conn.byok_client_id) for conn, pkey in connections if pkey == ProviderKey.X.value
    )
    whatsapp_connected = ProviderKey.WHATSAPP_BUSINESS.value in connected_keys
    whatsapp_templates = int(
        (
            await db.execute(
                select(func.count(WhatsAppTemplate.id)).where(
                    WhatsAppTemplate.organization_id == org_id,
                    WhatsAppTemplate.status == "APPROVED",
                )
            )
        ).scalar()
        or 0
    )

    meta_svc = (
        await db.execute(
            select(PlatformServiceConnectionConfig).where(
                PlatformServiceConnectionConfig.service_key == "meta_oauth"
            )
        )
    ).scalar_one_or_none()
    meta_lead_ads_ready = bool(
        meta_svc and (meta_svc.config_json or {}).get("meta_lead_ads_approved")
    ) and any(
        k in connected_keys for k in ("facebook", "instagram", "meta_facebook", "meta_instagram")
    )

    cal_svc = (
        await db.execute(
            select(PlatformServiceConnectionConfig).where(
                PlatformServiceConnectionConfig.service_key == "google_calendar"
            )
        )
    ).scalar_one_or_none()
    calendar_enabled = bool(
        cal_svc and cal_svc.is_enabled and (cal_svc.config_json or {}).get("calendar_sync_enabled")
    )
    crm_calendar_status = "AVAILABLE" if calendar_enabled else "NOT_CONNECTED"

    seo_backlinks_configured = (
        int(
            (
                await db.execute(
                    select(func.count(SeoBacklinkProviderConfig.id)).where(
                        SeoBacklinkProviderConfig.organization_id == org_id,
                        SeoBacklinkProviderConfig.is_enabled.is_(True),
                    )
                )
            ).scalar()
            or 0
        )
        > 0
    )

    ai_active = int(
        (
            await db.execute(
                select(func.count(AiProvider.id)).where(AiProvider.is_active.is_(True))
            )
        ).scalar()
        or 0
    )
    crm_settings = (
        await db.execute(select(CrmSettings).where(CrmSettings.organization_id == org_id))
    ).scalar_one_or_none()

    steps = [
        {
            "step_key": "workspace_business",
            "title": "Workspace Identity, Business & Branch Locations",
            "category": "WORKSPACE",
            "status": "READY"
            if (tenant_context.user.is_verified and businesses_count > 0)
            else "ACTION_REQUIRED",
            "summary": f"Email verified={tenant_context.user.is_verified}; {businesses_count} business(es), {locations_count} branch(es).",
            "target_tab": "businesses",
            "target_subtab": None,
        },
        {
            "step_key": "subscription_plan",
            "title": "Subscription Plan & AI/CRM Quota Entitlements",
            "category": "WORKSPACE",
            "status": "READY" if sub_status in {"ACTIVE", "TRIALING"} else "ACTION_REQUIRED",
            "summary": f"Current subscription status: {sub_status}.",
            "target_tab": "billing",
            "target_subtab": None,
        },
        {
            "step_key": "social_oauth_channels",
            "title": "Social, Ads, Analytics & Messaging Channels",
            "category": "CHANNELS",
            "status": "READY"
            if len(connected_keys) > 0
            else ("SANDBOX" if settings.ENABLE_SANDBOX_MODE else "ACTION_REQUIRED"),
            "summary": f"{len(connected_keys)} of {providers_total} platform provider(s) connected.",
            "target_tab": "integrations",
            "target_subtab": None,
        },
        {
            "step_key": "x_byok_credentials",
            "title": "X (Twitter) BYOK App Credentials",
            "category": "CHANNELS",
            "status": "READY" if x_byok_configured else "OPTIONAL",
            "summary": "Custom tenant X OAuth app configured."
            if x_byok_configured
            else "Optional BYOK OAuth app setup available for standard X tiers.",
            "target_tab": "setup",
            "target_subtab": "byok",
        },
        {
            "step_key": "whatsapp_templates",
            "title": "WhatsApp Business Cloud API & Templates",
            "category": "CRM",
            "status": "READY"
            if (whatsapp_connected and whatsapp_templates > 0)
            else ("SANDBOX" if settings.ENABLE_SANDBOX_MODE else "OPTIONAL"),
            "summary": f"Connected={whatsapp_connected}; {whatsapp_templates} approved WhatsApp template(s).",
            "target_tab": "whatsapp",
            "target_subtab": None,
        },
        {
            "step_key": "crm_connectors",
            "title": "CRM Governance, Calendar & Lead Capture Setup",
            "category": "CRM",
            "status": "READY" if crm_settings is not None else "OPTIONAL",
            "summary": f"Calendar={crm_calendar_status}; Meta Lead Ads ready={meta_lead_ads_ready}.",
            "target_tab": "crm",
            "target_subtab": "settings",
        },
        {
            "step_key": "seo_backlinks",
            "title": "SEO Backlink Data Provider",
            "category": "GROWTH",
            "status": "READY" if seo_backlinks_configured else "OPTIONAL",
            "summary": "Backlink provider API configured."
            if seo_backlinks_configured
            else "Optional encrypted third-party backlink API key not configured.",
            "target_tab": "setup",
            "target_subtab": "seo_backlinks",
        },
        {
            "step_key": "ai_gateway",
            "title": "AI Creative & CRM Copilot Gateway",
            "category": "AI",
            "status": "READY"
            if ai_active > 0
            else ("SANDBOX" if settings.ENABLE_SANDBOX_MODE else "ACTION_REQUIRED"),
            "summary": f"{ai_active} active AI provider(s) configured at platform gateway.",
            "target_tab": "ai_studio",
            "target_subtab": None,
        },
    ]

    callback_origin = (
        settings.CORS_ORIGINS[0].rstrip("/") if settings.CORS_ORIGINS else "http://localhost:3001"
    )
    return {
        "organization_id": str(org_id),
        "environment_tier": settings.ENVIRONMENT.upper(),
        "sandbox_mode": settings.ENABLE_SANDBOX_MODE,
        "email_verified": tenant_context.user.is_verified,
        "businesses_count": businesses_count,
        "locations_count": locations_count,
        "subscription_status": sub_status,
        "connected_providers_count": len(connected_keys),
        "total_providers_count": providers_total,
        "x_byok_configured": x_byok_configured,
        "whatsapp_connected": whatsapp_connected,
        "whatsapp_approved_templates": whatsapp_templates,
        "crm_meta_lead_ads_ready": meta_lead_ads_ready,
        "crm_google_calendar_status": crm_calendar_status,
        "seo_backlinks_configured": seo_backlinks_configured,
        "ai_active_providers_count": ai_active,
        "callback_url": f"{callback_origin}/integrations/callback",
        "steps": steps,
    }


def raise_missing_credentials_error() -> None:
    raise BasePlatformException(
        message="Provider OAuth client credentials are not configured for this environment.",
        code="PROVIDER_CREDENTIALS_NOT_CONFIGURED",
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
    )


def validate_service_key_or_400(service_key: str) -> str:
    if service_key not in CATALOGUE_BY_KEY:
        raise ValidationException(f"Unknown service_key: {service_key}")
    return service_key


async def get_billing_service_credentials(db: AsyncSession, provider: str) -> dict[str, str]:
    """
    Returns decrypted billing credentials from the Admin AES-256-GCM service vault when the
    matching service connection is enabled in LIVE mode. Returns {} otherwise.
    """
    service_key_map = {
        "stripe": "stripe_billing",
        "razorpay": "razorpay_billing",
    }
    service_key = service_key_map.get(provider.lower())
    if not service_key:
        return {}

    row = (
        await db.execute(
            select(PlatformServiceConnectionConfig).where(
                PlatformServiceConnectionConfig.service_key == service_key
            )
        )
    ).scalar_one_or_none()
    if row is None or not row.is_enabled or str(row.mode).upper() != "LIVE":
        return {}

    vault = TokenVaultService()
    cfg = row.config_json or {}
    primary_secret = ""
    secondary_secret = ""
    if row.primary_secret_encrypted:
        primary_secret, _ = vault.decrypt_secret(
            row.primary_secret_encrypted, aad=_build_aad(service_key, "primary")
        )
    if row.secondary_secret_encrypted:
        secondary_secret, _ = vault.decrypt_secret(
            row.secondary_secret_encrypted, aad=_build_aad(service_key, "secondary")
        )

    if provider.lower() == "stripe":
        return {
            "secret_key": primary_secret.strip(),
            "webhook_secret": secondary_secret.strip(),
            "publishable_key": str(cfg.get("publishable_key") or "").strip(),
        }
    return {
        "key_id": str(cfg.get("key_id") or "").strip(),
        "key_secret": primary_secret.strip(),
        "webhook_secret": secondary_secret.strip(),
    }


async def get_sms_service_credentials(db: AsyncSession, provider: str | None = None) -> tuple[str, dict[str, str]]:
    """
    Returns (provider_key, decrypted_credentials) from the Admin AES-256-GCM vault for any
    enabled LIVE SMS provider (`twilio_sms` or `msg91_sms`). Returns ("", {}) otherwise.
    """
    candidates = (
        [("twilio", "twilio_sms")]
        if provider == "twilio"
        else ([("msg91", "msg91_sms")] if provider == "msg91" else [("msg91", "msg91_sms"), ("twilio", "twilio_sms")])
    )
    vault = TokenVaultService()
    for prov_name, service_key in candidates:
        row = (
            await db.execute(
                select(PlatformServiceConnectionConfig).where(
                    PlatformServiceConnectionConfig.service_key == service_key
                )
            )
        ).scalar_one_or_none()
        if row is None or not row.is_enabled or str(row.mode).upper() != "LIVE":
            continue
        if not row.primary_secret_encrypted:
            continue
        primary_secret, _ = vault.decrypt_secret(
            row.primary_secret_encrypted, aad=_build_aad(service_key, "primary")
        )
        cfg = row.config_json or {}
        if prov_name == "twilio":
            creds = {
                "account_sid": str(cfg.get("account_sid") or "").strip(),
                "auth_token": primary_secret.strip(),
                "from_number": str(cfg.get("from_number") or "").strip(),
            }
            if all(creds.values()):
                return prov_name, creds
        else:
            creds = {
                "auth_key": primary_secret.strip(),
                "sender_id": str(cfg.get("sender_id") or "").strip(),
                "template_id": str(cfg.get("otp_template_id") or "").strip(),
            }
            if all(creds.values()):
                return prov_name, creds
    return "", {}
