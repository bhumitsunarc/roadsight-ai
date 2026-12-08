import type { Metadata } from "next";
import { ClerkAuthView } from "@/components/features/auth/ClerkAuthView";

export const metadata: Metadata = {
  title: "Sign In",
};

export default function SignInPage() {
  return <ClerkAuthView mode="sign-in" />;
}
