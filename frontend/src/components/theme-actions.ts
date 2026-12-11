"use server";

import { revalidatePath } from "next/cache";
import { getSitewatchAccessToken } from "@/lib/api/token";
import { SitewatchApiError, updateThemePreference } from "@/lib/api/client";

type ThemePreference = "light" | "dark" | "system";

export async function saveThemePreferenceAction(theme: ThemePreference): Promise<{ error?: string } | null> {
  if (theme !== "light" && theme !== "dark" && theme !== "system") return { error: "Choose a valid theme." };
  const token = await getSitewatchAccessToken();
  if (!token) return { error: "Sign in to save this theme to your account." };
  try {
    await updateThemePreference(token, theme);
  } catch (error) {
    if (error instanceof SitewatchApiError && error.status === 404) {
      return { error: "Theme saving is not available on the running backend yet. Restart the backend and make sure it uses this project." };
    }
    return { error: error instanceof SitewatchApiError ? error.message : "Could not save your theme preference." };
  }
  revalidatePath("/profile");
  return null;
}
