import { NextResponse } from "next/server";
import type { NextFetchEvent, NextRequest } from "next/server";
import { clerkMiddleware, createRouteMatcher } from "@clerk/nextjs/server";

const PLACEHOLDER_MARKERS = [
  "placeholder",
  "your_",
  "example",
  "changeme",
  "replace_me",
  "xxx",
];

function decodeBase64Safe(encoded: string): string | null {
  try {
    const normalized = encoded.replace(/-/g, "+").replace(/_/g, "/");
    const padLength = (4 - (normalized.length % 4)) % 4;
    const padded = normalized + "=".repeat(padLength);
    if (typeof globalThis.atob === "function") {
      return globalThis.atob(padded);
    }
    if (typeof Buffer !== "undefined") {
      return Buffer.from(padded, "base64").toString("utf8");
    }
    return null;
  } catch {
    return null;
  }
}

function hasPlaceholderMarker(trimmed: string): boolean {
  const lower = trimmed.toLowerCase();
  return PLACEHOLDER_MARKERS.some((marker) => lower.includes(marker));
}

function isValidPublishableKey(value: string | undefined): boolean {
  if (!value) return false;
  const trimmed = value.trim();
  if (trimmed.length < 16 || hasPlaceholderMarker(trimmed)) {
    return false;
  }
  if (!(trimmed.startsWith("pk_test_") || trimmed.startsWith("pk_live_"))) {
    return false;
  }
  const parts = trimmed.split("_");
  if (parts.length !== 3 || !parts[2]) {
    return false;
  }
  const decoded = decodeBase64Safe(parts[2]);
  if (!decoded || !decoded.endsWith("$")) {
    return false;
  }
  const host = decoded.slice(0, -1);
  if (!host || host.includes("$") || /\s/.test(host)) {
    return false;
  }
  return host.includes(".");
}

function isValidSecretKey(value: string | undefined): boolean {
  if (!value) return false;
  const trimmed = value.trim();
  if (trimmed.length < 16 || hasPlaceholderMarker(trimmed)) {
    return false;
  }
  return trimmed.startsWith("sk_test_") || trimmed.startsWith("sk_live_");
}

function hasClerkCredentials(): boolean {
  return (
    isValidPublishableKey(process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY) &&
    isValidSecretKey(process.env.CLERK_SECRET_KEY)
  );
}

const isPublicRoute = createRouteMatcher([
  "/",
  "/sign-in(.*)",
  "/sign-up(.*)",
]);

export default async function middleware(
  req: NextRequest,
  event: NextFetchEvent
) {
  if (!hasClerkCredentials()) {
    return NextResponse.next();
  }

  try {
    const handler = clerkMiddleware(async (auth, request) => {
      if (!isPublicRoute(request)) {
        await auth.protect();
      }
    });

    return await handler(req, event);
  } catch {
    return NextResponse.next();
  }
}

export const config = {
  matcher: [
    "/((?!_next|[^?]*\\.(?:html?|css|js(?!on)|jpe?g|webp|png|gif|svg|ttf|woff2?|ico|csv|docx?|xlsx?|zip|webmanifest)).*)",
    "/(api|trpc)(.*)",
  ],
};
