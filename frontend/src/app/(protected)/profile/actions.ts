"use server";

import { revalidatePath } from "next/cache";
import { getSitewatchAccessToken } from "@/lib/api/token";
import { SitewatchApiError, updateUserProfile } from "@/lib/api/client";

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
