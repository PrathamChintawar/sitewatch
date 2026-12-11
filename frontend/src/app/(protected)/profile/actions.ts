"use server";

import { revalidatePath } from "next/cache";
import { getSitewatchAccessToken } from "@/lib/api/token";
import { deleteUserAvatar, SitewatchApiError, updateUserPassword, updateUserProfile, uploadUserAvatar } from "@/lib/api/client";
import { passwordValidationError } from "@/lib/auth-validation";

export type ProfileActionState = { error?: string; success?: string } | null;

const avatarTypes = new Set(["image/jpeg", "image/png", "image/gif", "image/webp"]);

export async function saveAvatarAction(
  _previous: ProfileActionState,
  formData: FormData,
): Promise<ProfileActionState> {
  void _previous;
  const avatar = formData.get("avatar");
  if (!(avatar instanceof File) || avatar.size === 0) return { error: "Choose an image to upload." };
  if (!avatarTypes.has(avatar.type)) return { error: "Choose a PNG, JPEG, GIF, or WebP image." };
  if (avatar.size > 1_000_000) return { error: "The profile image must be 1 MB or smaller." };
  const token = await getSitewatchAccessToken();
  if (!token) return { error: "Your session expired. Sign in again and retry." };
  try {
    await uploadUserAvatar(token, avatar);
  } catch (error) {
    return { error: error instanceof SitewatchApiError ? error.message : "Could not upload your profile image." };
  }
  revalidatePath("/profile");
  return { success: "Profile image updated." };
}

export async function removeAvatarAction(): Promise<ProfileActionState> {
  const token = await getSitewatchAccessToken();
  if (!token) return { error: "Your session expired. Sign in again and retry." };
  try {
    await deleteUserAvatar(token);
  } catch (error) {
    return { error: error instanceof SitewatchApiError ? error.message : "Could not remove your profile image." };
  }
  revalidatePath("/profile");
  return { success: "Profile image removed." };
}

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
