"use client";

import { createContext, useContext } from "react";

export type AuthMode = "clerk" | "preview";

export interface AppAuthUser {
  id: string;
  fullName: string;
  email: string;
  roleLabel: string;
  imageUrl?: string | null;
}

export interface AppAuthState {
  mode: AuthMode;
  isLoaded: boolean;
  isSignedIn: boolean;
  user: AppAuthUser | null;
}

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

export function isValidPublishableKey(value: string | undefined): boolean {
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

export function isValidSecretKey(value: string | undefined): boolean {
  if (!value) return false;
  const trimmed = value.trim();
  if (trimmed.length < 16 || hasPlaceholderMarker(trimmed)) {
    return false;
  }
  return trimmed.startsWith("sk_test_") || trimmed.startsWith("sk_live_");
}

export function isClerkConfigured(): boolean {
  return isValidPublishableKey(process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY);
}

export function isClerkServerConfigured(): boolean {
  return (
    isClerkConfigured() &&
    isValidSecretKey(process.env.CLERK_SECRET_KEY)
  );
}

export const PREVIEW_AUTH_STATE: AppAuthState = {
  mode: "preview",
  isLoaded: true,
  isSignedIn: true,
  user: {
    id: "preview-engineer",
    fullName: "Field Engineer (Preview)",
    email: "preview@roadsight.local",
    roleLabel: "Preview Workspace",
    imageUrl: null,
  },
};

export const AppAuthContext = createContext<AppAuthState>(PREVIEW_AUTH_STATE);

export function useAppAuth(): AppAuthState {
  return useContext(AppAuthContext);
}
