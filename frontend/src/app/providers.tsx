"use client";

import * as React from "react";
import { ClerkProvider, useAuth, useUser } from "@clerk/nextjs";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MotionConfig } from "framer-motion";
import { Provider as ReduxProvider } from "react-redux";
import { Toaster } from "sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import { setAuthTokenGetter } from "@/lib/api/client";
import {
  AppAuthContext,
  isClerkConfigured,
  PREVIEW_AUTH_STATE,
  type AppAuthState,
} from "@/lib/auth";
import { makeStore, useAppDispatch, useAppSelector, type AppStore } from "@/store";
import { setTheme, type ThemeMode } from "@/store/slices/uiSlice";

function ThemeSync() {
  const dispatch = useAppDispatch();
  const theme = useAppSelector((state) => state.ui.theme);
  const hydratedRef = React.useRef(false);

  React.useEffect(() => {
    if (typeof window === "undefined") return;
    if (!hydratedRef.current) {
      hydratedRef.current = true;
      const saved = window.localStorage.getItem("roadsight-theme");
      if (saved === "light" || saved === "dark" || saved === "system") {
        if (saved !== theme) {
          dispatch(setTheme(saved as ThemeMode));
          return;
        }
      }
    }
    window.localStorage.setItem("roadsight-theme", theme);
  }, [theme, dispatch]);

  React.useEffect(() => {
    if (typeof window === "undefined") return;
    const root = document.documentElement;
    const media = window.matchMedia("(prefers-color-scheme: dark)");

    const applyTheme = () => {
      const useDark =
        theme === "dark" || (theme === "system" && media.matches);
      if (useDark) {
        root.classList.add("dark");
      } else {
        root.classList.remove("dark");
      }
    };

    applyTheme();
    media.addEventListener("change", applyTheme);
    return () => media.removeEventListener("change", applyTheme);
  }, [theme]);

  return null;
}

function ClerkAuthBridge({ children }: { children: React.ReactNode }) {
  const { isLoaded, isSignedIn, user } = useUser();
  const { getToken } = useAuth();

  React.useEffect(() => {
    setAuthTokenGetter(isSignedIn ? () => getToken() : null);
    return () => setAuthTokenGetter(null);
  }, [isSignedIn, getToken]);

  const authValue = React.useMemo<AppAuthState>(() => {
    const primaryEmail =
      user?.primaryEmailAddress?.emailAddress ??
      user?.emailAddresses?.[0]?.emailAddress ??
      "";
    const displayName =
      user?.fullName ??
      ([user?.firstName, user?.lastName].filter(Boolean).join(" ") ||
        primaryEmail ||
        "Authenticated User");

    return {
      mode: "clerk",
      isLoaded,
      isSignedIn: Boolean(isSignedIn),
      user:
        isSignedIn && user
          ? {
              id: user.id,
              fullName: displayName,
              email: primaryEmail,
              roleLabel: "RoadSight Engineer",
              imageUrl: user.imageUrl,
            }
          : null,
    };
  }, [isLoaded, isSignedIn, user]);

  return (
    <AppAuthContext.Provider value={authValue}>
      {children}
    </AppAuthContext.Provider>
  );
}

function AuthWrapper({ children }: { children: React.ReactNode }) {
  const clerkEnabled = isClerkConfigured();

  if (!clerkEnabled) {
    return (
      <AppAuthContext.Provider value={PREVIEW_AUTH_STATE}>
        {children}
      </AppAuthContext.Provider>
    );
  }

  return (
    <ClerkProvider afterSignOutUrl="/sign-in">
      <ClerkAuthBridge>{children}</ClerkAuthBridge>
    </ClerkProvider>
  );
}

export function Providers({ children }: { children: React.ReactNode }) {
  const storeRef = React.useRef<AppStore | null>(null);
  if (!storeRef.current) {
    storeRef.current = makeStore();
  }

  const [queryClient] = React.useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 15_000,
            refetchOnWindowFocus: false,
            retry: 1,
          },
        },
      })
  );

  return (
    <ReduxProvider store={storeRef.current}>
      <ThemeSync />
      <QueryClientProvider client={queryClient}>
        <AuthWrapper>
          <MotionConfig reducedMotion="user">
            <TooltipProvider delayDuration={200}>
              {children}
              <Toaster richColors position="bottom-right" closeButton />
            </TooltipProvider>
          </MotionConfig>
        </AuthWrapper>
      </QueryClientProvider>
    </ReduxProvider>
  );
}
