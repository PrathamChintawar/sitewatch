"use server";

import { revalidatePath } from "next/cache";
import { signOut } from "@/auth";
import { getSitewatchAccessToken } from "@/lib/api/token";
import { deleteAccount, SitewatchApiError, updateNotificationPreferences } from "@/lib/api/client";

export type SettingsActionState = { error?: string; success?: string } | null;

export async function savePreferencesAction(_previous: SettingsActionState, formData: FormData): Promise<SettingsActionState> {
  void _previous;
  const cadence = formData.get("digest_cadence");
  if (cadence !== "hourly" && cadence !== "daily") return { error: "Choose a valid email schedule." };
  const emailNotificationsEnabled = true;
  const changeAlertsEnabled = formData.get("change_alerts_enabled") === "on";
  const statusAlertsEnabled = formData.get("status_alerts_enabled") === "on";
  const token = await getSitewatchAccessToken();
  if (!token) return { error: "Your session expired. Sign in again and retry." };
  try {
    await updateNotificationPreferences(token, cadence, emailNotificationsEnabled, changeAlertsEnabled, statusAlertsEnabled);
  } catch (error) {
    return { error: error instanceof SitewatchApiError ? error.message : "Could not save your settings." };
  }
  revalidatePath("/profile");
  return { success: "Settings saved." };
}

export async function deleteAccountAction(): Promise<SettingsActionState> {
  const token = await getSitewatchAccessToken();
  if (!token) return { error: "Your session expired. Sign in again before deleting the account." };
  try {
    await deleteAccount(token);
  } catch (error) {
    return { error: error instanceof SitewatchApiError ? error.message : "Could not delete the account. Please try again." };
  }
  return await signOut({ redirectTo: "/login?account=deleted" });
}
