"use server";

import { AuthError } from "next-auth";
import { signIn } from "@/auth";

export async function signInWithGoogle(
  _previousState: { error: string } | null,
  _formData: FormData,
): Promise<{ error: string } | null> {
  void _previousState;
  void _formData;
  try {
    await signIn("google", { redirectTo: "/dashboard" });
  } catch (error) {
    if (error instanceof AuthError) return { error: "Google sign-in failed. Please try again." };
    throw error;
  }
  return null;
}
