import type { Metadata } from "next";
import { ClerkAuthView } from "@/components/features/auth/ClerkAuthView";

export const metadata: Metadata = {
  title: "Sign Up",
};

export default function SignUpPage() {
  return <ClerkAuthView mode="sign-up" />;
}
