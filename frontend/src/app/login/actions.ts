"use server";

import { AuthError } from "next-auth";
import { signIn } from "@/auth";
import { confirmPasswordReset, requestPasswordReset, SitewatchApiError } from "@/lib/api/client";
import { emailPattern, passwordValidationError } from "@/lib/auth-validation";

type PasswordActionState = { error?: string; success?: string } | null;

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
  if (!emailPattern.test(email)) return { error: "Enter a valid email address." };
  if (!password) return { error: "Enter your password." };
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
  if (!emailPattern.test(email)) return { error: "Enter a valid email address." };
  if (!password) return { error: "Enter your password." };
  const passwordError = passwordValidationError(password);
  if (passwordError) return { error: passwordError };
  if (password !== confirmation) return { error: "Those passwords do not match." };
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

export async function requestPasswordResetAction(
  _previousState: PasswordActionState,
  formData: FormData,
): Promise<PasswordActionState> {
  void _previousState;
  const email = String(formData.get("email") ?? "").trim();
  if (!emailPattern.test(email)) return { error: "Enter a valid email address." };
  try {
    const response = await requestPasswordReset(email);
    return { success: response.message };
  } catch (error) {
    return { error: error instanceof SitewatchApiError ? error.message : "Could not request a password reset. Please try again." };
  }
}

export async function confirmPasswordResetAction(
  _previousState: PasswordActionState,
  formData: FormData,
): Promise<PasswordActionState> {
  void _previousState;
  const token = String(formData.get("token") ?? "");
  const password = String(formData.get("password") ?? "");
  const confirmation = String(formData.get("confirmation") ?? "");
  if (!token) return { error: "This password reset link is missing. Request a new one." };
  const passwordError = passwordValidationError(password);
  if (passwordError) return { error: passwordError };
  if (password !== confirmation) return { error: "Those passwords do not match." };
  try {
    const response = await confirmPasswordReset({ token, new_password: password });
    return { success: response.message };
  } catch (error) {
    return { error: error instanceof SitewatchApiError ? error.message : "Could not reset your password. Request a new link and try again." };
  }
}
