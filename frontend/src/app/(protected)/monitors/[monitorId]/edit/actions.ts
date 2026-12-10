"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { getSitewatchAccessToken } from "@/lib/api/token";
import { SitewatchApiError, updateMonitor, type MonitorUpdate } from "@/lib/api/client";

export type EditMonitorState = { error?: string } | null;
const uuidPattern = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

export async function editMonitorAction(monitorId: string, _previous: EditMonitorState, formData: FormData): Promise<EditMonitorState> {
  void _previous;
  if (!uuidPattern.test(monitorId)) return { error: "This monitor could not be identified." };
  const rawUrl = formData.get("url");
  const rawFrequency = Number(formData.get("frequency_seconds"));
  const rawSelector = formData.get("css_selector");
  if (typeof rawUrl !== "string" || !rawUrl.trim()) return { error: "Enter a page URL." };
  let url: URL;
  try { url = new URL(rawUrl.trim()); } catch { return { error: "Enter a valid URL, including https:// or http://." }; }
  if (!["http:", "https:"].includes(url.protocol) || url.username || url.password) return { error: "Use a public HTTP or HTTPS URL without embedded credentials." };
  if (!Number.isInteger(rawFrequency) || rawFrequency < 60) return { error: "Choose a check frequency of at least one minute." };
  if (typeof rawSelector !== "string") return { error: "Check the CSS selector." };

  const token = await getSitewatchAccessToken();
  if (!token) return { error: "Your session expired. Sign in again and retry." };
  const payload: MonitorUpdate = {
    url: url.toString(),
    frequency_seconds: rawFrequency,
    css_selector: rawSelector.trim() || null,
    use_js: formData.get("use_js") === "on",
  };
  try {
    await updateMonitor(token, monitorId, payload);
  } catch (error) {
    return { error: error instanceof SitewatchApiError ? error.message : "Could not save this monitor. Please try again." };
  }
  revalidatePath("/dashboard");
  revalidatePath(`/monitors/${monitorId}/history`);
  redirect("/dashboard?updated=1");
}
