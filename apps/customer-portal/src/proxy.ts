import type { NextRequest } from "next/server";
import { NextResponse } from "next/server";
import { readCustomerDestination } from "./utils/session-destination";

const PUBLIC_PATHS = new Set([
  "/",
  "/about",
  "/acceptable-use",
  "/ai-architecture",
  "/blog",
  "/contact",
  "/cookies",
  "/data-deletion",
  "/features",
  "/integrations-overview",
  "/mobile-apps",
  "/pricing",
  "/privacy",
  "/refund-policy",
  "/security",
  "/solutions",
  "/status",
  "/terms",
  "/integrations/callback",
  "/newsletter/unsubscribe",
]);

function isPublicRoute(pathname: string): boolean {
  if (PUBLIC_PATHS.has(pathname) || /^\/blog\/[^/]+\/?$/.test(pathname)) return true;
  if (pathname.startsWith("/features/") || pathname.startsWith("/solutions/")) {
    return true;
  }
  return (
    pathname.startsWith("/_next") ||
    pathname.startsWith("/api/") ||
    pathname.startsWith("/branding/") ||
    pathname === "/favicon.ico" ||
    pathname === "/icon.svg" ||
    pathname === "/manifest.webmanifest" ||
    // The service worker and its manifest are fetched without credentials during install.
    pathname === "/sw.js" ||
    pathname === "/robots.txt" ||
    pathname === "/sitemap.xml"
  );
}

export function proxy(request: NextRequest): NextResponse {
  const { pathname } = request.nextUrl;
  if (isPublicRoute(pathname)) {
    return NextResponse.next();
  }

  const hasSessionCookie =
    Boolean(request.cookies.get("access_token")?.value) ||
    Boolean(request.cookies.get("refresh_token")?.value);

  if (!hasSessionCookie) {
    const loginUrl = request.nextUrl.clone();
    loginUrl.pathname = "/";
    loginUrl.search = "";
    loginUrl.searchParams.set("auth", "required");
    const destination = readCustomerDestination(`${pathname}${request.nextUrl.search}`);
    if (destination?.needsSignIn) loginUrl.searchParams.set("next", destination.href);
    return NextResponse.redirect(loginUrl);
  }

  return NextResponse.next();
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"],
};
