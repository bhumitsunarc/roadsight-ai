"use client";

import * as React from "react";
import Link from "next/link";
import { SignIn, SignUp } from "@clerk/nextjs";
import { ArrowLeft, KeyRound, Settings, ShieldAlert } from "lucide-react";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { isClerkConfigured } from "@/lib/auth";

export function ClerkAuthView({ mode }: { mode: "sign-in" | "sign-up" }) {
  const clerkReady = isClerkConfigured();

  if (clerkReady) {
    return (
      <div className="flex w-full max-w-md flex-col items-center justify-center">
        {mode === "sign-in" ? (
          <SignIn
            path="/sign-in"
            routing="path"
            signUpUrl="/sign-up"
            fallbackRedirectUrl="/dashboard"
          />
        ) : (
          <SignUp
            path="/sign-up"
            routing="path"
            signInUrl="/sign-in"
            fallbackRedirectUrl="/dashboard"
          />
        )}
      </div>
    );
  }

  return (
    <Card className="w-full max-w-lg">
      <CardHeader>
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <KeyRound className="size-4 text-primary" aria-hidden="true" />
            <CardTitle>
              {mode === "sign-in" ? "Sign In" : "Create Account"} — Clerk Setup Required
            </CardTitle>
          </div>
          <StatusBadge status="unconfigured" label="Preview Mode" />
        </div>
        <CardDescription>
          Clerk authentication keys are not configured in this environment. RoadSight AI automatically runs in Preview Mode so local builds and workflows remain accessible.
        </CardDescription>
      </CardHeader>

      <CardContent className="space-y-4 text-xs">
        <Alert variant="info">
          <ShieldAlert className="size-4" aria-hidden="true" />
          <AlertTitle>How to Enable Clerk Authentication</AlertTitle>
          <AlertDescription className="space-y-2">
            <p>
              Copy <code className="font-mono font-semibold">frontend/.env.example</code> to{" "}
              <code className="font-mono font-semibold">frontend/.env.local</code> and configure valid Clerk credentials:
            </p>
            <pre className="overflow-x-auto rounded border border-border bg-card p-2.5 font-mono text-[11px] leading-relaxed text-foreground">
{`NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=pk_test_...
CLERK_SECRET_KEY=sk_test_...
NEXT_PUBLIC_CLERK_SIGN_IN_URL=/sign-in
NEXT_PUBLIC_CLERK_SIGN_UP_URL=/sign-up
NEXT_PUBLIC_CLERK_AFTER_SIGN_IN_URL=/dashboard
NEXT_PUBLIC_CLERK_AFTER_SIGN_UP_URL=/dashboard`}
            </pre>
          </AlertDescription>
        </Alert>

        <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
          <Button variant="primary" size="sm" asChild>
            <Link href="/dashboard">
              <ArrowLeft className="size-3.5" aria-hidden="true" />
              <span>Back to Dashboard</span>
            </Link>
          </Button>
          <Button variant="outline" size="sm" asChild>
            <Link href="/settings">
              <Settings className="size-3.5" aria-hidden="true" />
              <span>System Diagnostics</span>
            </Link>
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
