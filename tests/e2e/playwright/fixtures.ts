/**
 * Playwright shared fixtures and helpers for DAMCO E2E tests.
 */
import { test as base, expect, type Page } from "@playwright/test";

export { expect };

export interface AdminCredentials {
  email: string;
  password: string;
}

export const ADMIN_URL = process.env.ADMIN_URL ?? "http://localhost:3000";
export const CUSTOMER_URL = process.env.CUSTOMER_URL ?? "http://localhost:3001";
export const API_URL = process.env.API_URL ?? "http://localhost:8000";

export const BOOTSTRAP_ADMIN: AdminCredentials = {
  email: process.env.E2E_ADMIN_EMAIL ?? "admin@damco.local",
  password: process.env.E2E_ADMIN_PASSWORD ?? "AdminPass123!",
};

export const TEST_CUSTOMER: AdminCredentials = {
  email: `e2e_customer_${Date.now()}@test.local`,
  password: "CustomerPass123!",
};

/** Navigate to admin portal and log in as platform admin. */
export async function adminLogin(page: Page, creds = BOOTSTRAP_ADMIN): Promise<void> {
  await page.goto(ADMIN_URL);
  await page.waitForSelector('[data-testid="admin-tab-login"]', { timeout: 15_000 });
  await page.click('[data-testid="admin-tab-login"]');
  await page.fill('[data-testid="admin-login-email"]', creds.email);
  await page.fill('[data-testid="admin-login-password"]', creds.password);
  await page.click('[data-testid="admin-login-submit"]');
  await page.waitForSelector('[data-testid="admin-logout-btn"]', { timeout: 15_000 });
}

/** Navigate to admin portal and bootstrap the first platform admin. */
export async function adminBootstrap(
  page: Page,
  creds = BOOTSTRAP_ADMIN,
  fullName = "E2E Platform Admin",
  orgName = "DAMCO Platform Administration"
): Promise<void> {
  await page.goto(ADMIN_URL);
  await page.waitForSelector('[data-testid="admin-tab-bootstrap"]', { timeout: 15_000 });
  await page.click('[data-testid="admin-tab-bootstrap"]');
  await page.fill('[data-testid="admin-bootstrap-fullname"]', fullName);
  await page.fill('[data-testid="admin-bootstrap-org"]', orgName);
  await page.fill('[data-testid="admin-bootstrap-email"]', creds.email);
  await page.fill('[data-testid="admin-bootstrap-password"]', creds.password);
  await page.click('[data-testid="admin-bootstrap-submit"]');
  // Could succeed (first time) or fail with "already bootstrapped" — both are ok
  await page.waitForTimeout(2000);
}

export const test = base;
