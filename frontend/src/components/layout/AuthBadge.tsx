"use client";

import * as React from "react";
import Link from "next/link";
import { UserButton } from "@clerk/nextjs";
import { LogIn, ShieldAlert } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useAppAuth } from "@/lib/auth";

export function AuthBadge() {
  const auth = useAppAuth();

  if (auth.mode === "clerk") {
    if (!auth.isLoaded) {
      return (
        <div
          aria-hidden="true"
          className="h-8 w-24 animate-pulse rounded-md bg-muted"
        />
      );
    }

    if (auth.isSignedIn) {
      return (
        <div className="flex items-center gap-2 rounded-md border border-border bg-card px-2 py-1">
          <UserButton
            afterSignOutUrl="/sign-in"
            appearance={{
              elements: {
                avatarBox: "size-7",
              },
            }}
          />
          <div className="hidden flex-col sm:flex">
            <span className="max-w-[120px] truncate text-xs font-medium text-foreground leading-tight">
              {auth.user?.fullName || "Signed In"}
            </span>
            <span className="text-[10px] text-muted-foreground leading-tight">
              {auth.user?.roleLabel || "Clerk Session"}
            </span>
          </div>
        </div>
      );
    }

    return (
      <Button asChild variant="primary" size="sm">
        <Link href="/sign-in">
          <LogIn className="size-3.5" aria-hidden="true" />
          <span>Sign In</span>
        </Link>
      </Button>
    );
  }

  return (
    <Link
      href="/settings"
      title="Clerk keys are not configured — running in Preview Mode. Configure keys in frontend/.env.local."
      className="inline-flex min-h-[36px] items-center gap-1.5 rounded-md border border-amber-300 bg-amber-50 px-2.5 py-1 text-xs font-medium text-amber-900 transition-colors duration-150 hover:bg-amber-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring dark:border-amber-800 dark:bg-amber-950/60 dark:text-amber-200 dark:hover:bg-amber-900/60"
    >
      <ShieldAlert className="size-3.5 shrink-0" aria-hidden="true" />
      <span className="hidden sm:inline">Preview Mode</span>
      <span className="sm:hidden">Preview</span>
    </Link>
  );
}
