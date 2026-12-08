import "./setup";
import React from "react";
import { NextRequest } from "next/server";
import type { NextFetchEvent } from "next/server";
import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Providers } from "@/app/providers";
import { AuthBadge } from "@/components/layout/AuthBadge";
import {
  isClerkConfigured,
  isClerkServerConfigured,
  PREVIEW_AUTH_STATE,
  useAppAuth,
} from "@/lib/auth";
import middleware from "@/middleware";

vi.mock("next/link", () => ({
  default: ({
    href,
    children,
    ...rest
  }: React.AnchorHTMLAttributes<HTMLAnchorElement> & { href: string }) => (
    <a href={href} {...rest}>
      {children}
    </a>
  ),
}));

vi.mock("@clerk/nextjs", () => ({
  ClerkProvider: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  useUser: () => ({ isLoaded: true, isSignedIn: false, user: null }),
  UserButton: () => <div data-testid="clerk-user-button" />,
}));

vi.mock("@clerk/nextjs/server", () => ({
  createRouteMatcher: () => () => false,
  clerkMiddleware: () => () => {
    throw new Error("clerkMiddleware should not fail unprotected fallback");
  },
}));

function AuthProbe() {
  const auth = useAppAuth();
  return (
    <div>
      <span data-testid="auth-mode">{auth.mode}</span>
      <span data-testid="auth-email">{auth.user?.email ?? ""}</span>
      <span data-testid="auth-signed-in">{String(auth.isSignedIn)}</span>
    </div>
  );
}

describe("Clerk missing-credential preview fallback", () => {
  const origPubKey = process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY;
  const origSecretKey = process.env.CLERK_SECRET_KEY;

  afterEach(() => {
    if (origPubKey === undefined) {
      delete process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY;
    } else {
      process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY = origPubKey;
    }
    if (origSecretKey === undefined) {
      delete process.env.CLERK_SECRET_KEY;
    } else {
      process.env.CLERK_SECRET_KEY = origSecretKey;
    }
  });

  it("treats missing or placeholder Clerk keys as unconfigured", () => {
    delete process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY;
    delete process.env.CLERK_SECRET_KEY;
    expect(isClerkConfigured()).toBe(false);
    expect(isClerkServerConfigured()).toBe(false);

    process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY = "pk_test_your_placeholder_key_here";
    expect(isClerkConfigured()).toBe(false);

    process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY = "pk_test_00000000000000000000";
    expect(isClerkConfigured()).toBe(false);

    process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY =
      "pk_test_ZXhhbXBsZS5jbGVyay5hY2NvdW50cy5kZXYk";
    expect(isClerkConfigured()).toBe(true);
    expect(isClerkServerConfigured()).toBe(false);

    process.env.CLERK_SECRET_KEY = "sk_test_livevalidsecret1234567890";
    expect(isClerkServerConfigured()).toBe(true);
  });

  it("degrades middleware cleanly to NextResponse.next() when keys are malformed or Clerk throws", async () => {
    const req = new NextRequest("http://localhost:3000/dashboard");
    const fetchEvent = {} as NextFetchEvent;

    process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY = "pk_test_00000000000000000000";
    process.env.CLERK_SECRET_KEY = "sk_test_livevalidsecret1234567890";
    const malformedRes = await middleware(req, fetchEvent);
    expect(malformedRes?.headers.get("x-middleware-next")).toBe("1");

    process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY =
      "pk_test_ZXhhbXBsZS5jbGVyay5hY2NvdW50cy5kZXYk";
    process.env.CLERK_SECRET_KEY = "sk_test_livevalidsecret1234567890";
    const thrownFallbackRes = await middleware(req, fetchEvent);
    expect(thrownFallbackRes?.headers.get("x-middleware-next")).toBe("1");
  });

  it("provides PREVIEW_AUTH_STATE and renders Preview Mode AuthBadge without Clerk keys", () => {
    delete process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY;
    delete process.env.CLERK_SECRET_KEY;

    render(
      <Providers>
        <AuthProbe />
        <AuthBadge />
      </Providers>
    );

    expect(screen.getByTestId("auth-mode")).toHaveTextContent("preview");
    expect(screen.getByTestId("auth-email")).toHaveTextContent(
      PREVIEW_AUTH_STATE.user?.email ?? "preview@roadsight.local"
    );
    expect(screen.getByTestId("auth-signed-in")).toHaveTextContent("true");

    const previewLink = screen.getByRole("link", { name: /Preview/i });
    expect(previewLink).toHaveAttribute("href", "/settings");
  });
});
