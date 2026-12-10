"use server";

import { revalidatePath } from "next/cache";
import { getSitewatchAccessToken } from "@/lib/api/token";
import { checkMonitorNow, deleteMonitor, SitewatchApiError, updateMonitorStatus } from "@/lib/api/client";

export type MonitorActionResult = { error?: string; success?: string };
const uuidPattern = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

async function tokenFor(monitorId: string) {
  if (!uuidPattern.test(monitorId)) return { error: "This monitor could not be identified." } as const;
  const token = await getSitewatchAccessToken();
  if (!token) return { error: "Your sign-in expired. Sign in again and retry." } as const;
  return { token } as const;
}

export async function checkMonitorAction(monitorId: string): Promise<MonitorActionResult> {
  const auth = await tokenFor(monitorId);
  if ("error" in auth) return auth;
  try {
    await checkMonitorNow(auth.token, monitorId);
  } catch (error) {
    return { error: error instanceof SitewatchApiError ? error.message : "Could not start a check. Please try again." };
  }
  revalidatePath("/dashboard");
  return { success: "Check queued. The latest snapshot will update when it finishes." };
}

export async function deleteMonitorAction(monitorId: string): Promise<MonitorActionResult> {
  const auth = await tokenFor(monitorId);
  if ("error" in auth) return auth;
  try {
    await deleteMonitor(auth.token, monitorId);
  } catch (error) {
    return { error: error instanceof SitewatchApiError ? error.message : "Could not delete this monitor. Please try again." };
  }
  revalidatePath("/dashboard");
  return { success: "Monitor deleted." };
}

export async function setMonitorStatusAction(monitorId: string, status: "active" | "paused"): Promise<MonitorActionResult> {
  const auth = await tokenFor(monitorId);
  if ("error" in auth) return auth;
  try {
    await updateMonitorStatus(auth.token, monitorId, status);
  } catch (error) {
    return { error: error instanceof SitewatchApiError ? error.message : "Could not update monitor status." };
  }
  revalidatePath("/dashboard");
  return { success: status === "active" ? "Monitoring resumed." : "Monitoring paused." };
}
