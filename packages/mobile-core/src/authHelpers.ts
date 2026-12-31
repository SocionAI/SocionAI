import { mobileApiRequest } from "./apiClient";

export interface MobileLoginPayload {
  email: string;
  password: string;
  mfa_code?: string;
  captcha_token?: string;
}

export interface MobileAuthSession {
  access_token: string;
  refresh_token: string;
  expires_in: number;
  user: {
    id: string;
    email: string;
    full_name: string;
    is_verified: boolean;
    is_platform_admin: boolean;
    mfa_enabled: boolean;
  };
  default_organization_id: string | null;
  organizations?: Array<{
    organization_id: string;
    organization_name: string;
    org_type?: string;
    role: string;
    effective_permissions?: string[];
    status?: string;
  }>;
}

export interface MobileRegisterPayload {
  email: string;
  password: string;
  full_name: string;
  organization_name?: string;
  org_type?: string;
  captcha_token?: string;
}

export interface MobileCaptchaChallenge {
  challenge_id: string;
  svg: string;
  prompt: string;
  token: string;
  expires_in_seconds: number;
}

export interface MobileAuthChallenge {
  otp_required: true;
  challenge_token: string;
  challenge_purpose: "LOGIN" | "REGISTER";
  required_channels: Array<"email" | "mobile">;
  email_verified: boolean;
  mobile_verified: boolean;
  masked_email: string;
  masked_phone?: string | null;
  expires_in_seconds: number;
  cooldown_seconds: number;
  delivery_status: string;
  account_status?: string;
}

export function isMobileAuthChallenge(value: unknown): value is MobileAuthChallenge {
  return (
    typeof value === "object" &&
    value !== null &&
    (value as { otp_required?: unknown }).otp_required === true &&
    typeof (value as { challenge_token?: unknown }).challenge_token === "string"
  );
}

export async function loginMobileUser(
  baseUrl: string,
  payload: MobileLoginPayload,
): Promise<MobileAuthSession | MobileAuthChallenge> {
  return mobileApiRequest<MobileAuthSession | MobileAuthChallenge>(baseUrl, "/api/v1/auth/login", {
    method: "POST",
    body: payload,
  });
}

export async function registerMobileUser(
  baseUrl: string,
  payload: MobileRegisterPayload,
): Promise<MobileAuthSession | MobileAuthChallenge> {
  return mobileApiRequest<MobileAuthSession | MobileAuthChallenge>(baseUrl, "/api/v1/auth/register", {
    method: "POST",
    body: payload,
  });
}

export async function sendMobileChallengeOtp(
  baseUrl: string,
  challengeToken: string,
  channel: "email" | "mobile",
  phoneE164?: string,
): Promise<MobileAuthChallenge> {
  return mobileApiRequest<MobileAuthChallenge>(baseUrl, "/api/v1/auth/challenge/send-otp", {
    method: "POST",
    body: {
      challenge_token: challengeToken,
      channel,
      ...(phoneE164 ? { phone_e164: phoneE164 } : {}),
    },
  });
}

export async function verifyMobileChallengeOtp(
  baseUrl: string,
  challengeToken: string,
  channel: "email" | "mobile",
  otpCode: string,
): Promise<MobileAuthSession | MobileAuthChallenge> {
  return mobileApiRequest<MobileAuthSession | MobileAuthChallenge>(
    baseUrl,
    "/api/v1/auth/challenge/verify-otp",
    {
      method: "POST",
      body: {
        challenge_token: challengeToken,
        channel,
        otp_code: otpCode,
      },
    },
  );
}

export async function requestMobilePasswordReset(
  baseUrl: string,
  email: string,
  captchaToken?: string,
): Promise<{ message: string }> {
  return mobileApiRequest<{ message: string }>(baseUrl, "/api/v1/auth/password-reset/request", {
    method: "POST",
    body: {
      email,
      ...(captchaToken ? { captcha_token: captchaToken } : {}),
    },
  });
}

export async function confirmMobilePasswordReset(
  baseUrl: string,
  email: string,
  otpCode: string,
  newPassword: string,
): Promise<{ message: string }> {
  return mobileApiRequest<{ message: string }>(baseUrl, "/api/v1/auth/password-reset/confirm", {
    method: "POST",
    body: { email, otp_code: otpCode, new_password: newPassword },
  });
}

export async function fetchMobileCaptchaChallenge(
  baseUrl: string,
  previousToken?: string,
): Promise<MobileCaptchaChallenge> {
  return mobileApiRequest<MobileCaptchaChallenge>(baseUrl, "/api/v1/auth/captcha/challenge", {
    method: "POST",
    ...(previousToken ? { body: { previous_token: previousToken } } : {}),
  });
}

export async function verifyMobileCaptchaChallenge(
  baseUrl: string,
  token: string,
  answer: string,
): Promise<{ valid: boolean; verified_token: string }> {
  return mobileApiRequest<{ valid: boolean; verified_token: string }>(
    baseUrl,
    "/api/v1/auth/captcha/verify",
    {
      method: "POST",
      body: { token, answer },
    },
  );
}

export async function refreshMobileSession(
  baseUrl: string,
  refreshToken: string,
): Promise<MobileAuthSession> {
  return mobileApiRequest<MobileAuthSession>(baseUrl, "/api/v1/auth/refresh", {
    method: "POST",
    body: { refresh_token: refreshToken },
  });
}
