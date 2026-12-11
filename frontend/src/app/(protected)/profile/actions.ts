"use server";

import { revalidatePath } from "next/cache";
import { getSitewatchAccessToken } from "@/lib/api/token";
import { SitewatchApiError, updateUserPassword, updateUserProfile } from "@/lib/api/client";
import { passwordValidationError } from "@/lib/auth-validation";

export type ProfileActionState = { error?: string; success?: string } | null;

export async function saveProfileAction(
  _previous: ProfileActionState,
  formData: FormData,
): Promise<ProfileActionState> {
  void _previous;
  const name = String(formData.get("name") ?? "").trim();
  if (!name) return { error: "Enter your name." };
  if (name.length > 100) return { error: "Name must be 100 characters or fewer." };
  const token = await getSitewatchAccessToken();
  if (!token) return { error: "Your session expired. Sign in again and retry." };
  try {
    await updateUserProfile(token, name);
  } catch (error) {
    return { error: error instanceof SitewatchApiError ? error.message : "Could not save your profile." };
  }
  revalidatePath("/profile");
  return { success: "Profile updated." };
}

export async function updatePasswordAction(
  _previous: ProfileActionState,
  formData: FormData,
): Promise<ProfileActionState> {
  void _previous;
  const currentPassword = String(formData.get("current_password") ?? "");
  const newPassword = String(formData.get("new_password") ?? "");
  const confirmation = String(formData.get("confirmation") ?? "");
  const passwordError = passwordValidationError(newPassword);
  if (passwordError) return { error: passwordError };
  if (newPassword !== confirmation) return { error: "Those passwords do not match." };
  if (currentPassword && currentPassword === newPassword) return { error: "Choose a password different from your current one." };
  const token = await getSitewatchAccessToken();
  if (!token) return { error: "Your session expired. Sign in again and retry." };
  try {
    await updateUserPassword(token, { current_password: currentPassword || null, new_password: newPassword });
  } catch (error) {
    return { error: error instanceof SitewatchApiError ? error.message : "Could not update your password." };
  }
  revalidatePath("/profile");
  return { success: "Password updated successfully." };
}
