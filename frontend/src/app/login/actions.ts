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

export async function signInWithPassword(
  _previousState: { error: string } | null,
  formData: FormData,
): Promise<{ error: string } | null> {
  void _previousState;
  const email = String(formData.get("email") ?? "").trim();
  const password = String(formData.get("password") ?? "");
  if (!email || !password) return { error: "Enter your email and password." };
  try {
    await signIn("credentials", { email, password, mode: "login", redirectTo: "/dashboard" });
  } catch (error) {
    if (error instanceof AuthError) return { error: "Email or password is incorrect." };
    throw error;
  }
  return null;
}

export async function signUpWithPassword(
  _previousState: { error: string } | null,
  formData: FormData,
): Promise<{ error: string } | null> {
  void _previousState;
  const name = String(formData.get("name") ?? "").trim();
  const email = String(formData.get("email") ?? "").trim();
  const password = String(formData.get("password") ?? "");
  const confirmation = String(formData.get("confirmation") ?? "");
  if (!name) return { error: "Enter your name." };
  if (name.length > 100) return { error: "Name must be 100 characters or fewer." };
  if (!email || !password) return { error: "Enter your email and password." };
  if (password.length < 8) return { error: "Use a password with at least 8 characters." };
  if (password.length > 128) return { error: "Password must be 128 characters or fewer." };
  if (password !== confirmation) return { error: "Those passwords don’t match." };
  const apiUrl = process.env.SITEWATCH_API_URL;
  if (!apiUrl) return { error: "Sitewatch is not configured for sign-up." };

  let response: Response;
  try {
    response = await fetch(new URL("/auth/signup", apiUrl), {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ name, email, password }),
      cache: "no-store",
    });
  } catch {
    return { error: "Sitewatch is unavailable. Check that the backend is running." };
  }
  if (!response.ok) {
    const payload: unknown = await response.json().catch(() => null);
    const detail = payload && typeof payload === "object" && "detail" in payload && typeof payload.detail === "string" ? payload.detail : null;
    return { error: detail ?? "Could not create the account. Please try again." };
  }

  try {
    await signIn("credentials", { email, password, mode: "login", redirectTo: "/dashboard" });
  } catch (error) {
    if (error instanceof AuthError) return { error: "Your account was created, but sign-in failed. Please log in." };
    throw error;
  }
  return null;
}
