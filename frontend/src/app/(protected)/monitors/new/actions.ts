"use server";

import { redirect } from "next/navigation";
import { checkMonitorNow, createMonitor, createTriggerRule, previewMonitor, SitewatchApiError, type MonitorCreate, type RuleCreate } from "@/lib/api/client";
import { getSitewatchAccessToken } from "@/lib/api/token";

export type AddMonitorState = { error?: string; partial?: string } | null;
export type MonitorPreviewState = { imageDataUrl?: string; finalUrl?: string; status?: number | null; error?: string };

export async function captureMonitorPreviewAction(input: { url: string }): Promise<MonitorPreviewState> {
  const token = await getSitewatchAccessToken();
  if (!token) return { error: "Your sign-in has expired. Sign in again before capturing a page." };
  try {
    const preview = await previewMonitor(token, { url: input.url, use_js: true });
    return { imageDataUrl: preview.image_data_url, finalUrl: preview.final_url, status: preview.status };
  } catch (error) {
    return { error: error instanceof SitewatchApiError ? error.message : "Could not capture this page. Check the URL and try again." };
  }
}

function parseTriggerRules(raw: FormDataEntryValue | null): RuleCreate[] {
  if (typeof raw !== "string" || raw.trim() === "") return [];
  const parsed: unknown = JSON.parse(raw);
  if (!Array.isArray(parsed)) throw new Error("Trigger rule data must be a list.");
  return parsed as RuleCreate[];
}

export async function createMonitorAction(
  _previousState: AddMonitorState,
  formData: FormData,
): Promise<AddMonitorState> {
  const url = formData.get("url");
  const frequency = Number(formData.get("frequency_seconds"));
  const selector = formData.get("css_selector");
  const useJs = true;

  if (typeof url !== "string" || !url.trim()) return { error: "Enter a page URL." };
  if (!Number.isInteger(frequency) || frequency < 60) return { error: "Choose a check frequency of at least one minute." };

  let parsedUrl: URL;
  try {
    parsedUrl = new URL(url.trim());
  } catch {
    return { error: "Enter a valid URL, such as https://example.com/page." };
  }
  if (!["http:", "https:"].includes(parsedUrl.protocol) || parsedUrl.username || parsedUrl.password) {
    return { error: "Use a public HTTP or HTTPS page URL without embedded credentials." };
  }

  let rules: RuleCreate[];
  try {
    rules = parseTriggerRules(formData.get("trigger_rules"));
  } catch (error) {
    return { error: error instanceof Error ? error.message : "Check the trigger rule settings." };
  }

  const token = await getSitewatchAccessToken();
  if (!token) return { error: "Your sign-in has expired. Sign in again before adding a monitor." };

  const payload: MonitorCreate = {
    url: parsedUrl.toString(),
    css_selector: typeof selector === "string" && selector.trim() ? selector.trim() : null,
    frequency_seconds: frequency,
    use_js: useJs,
  };

  let monitor;
  try {
    monitor = await createMonitor(token, payload);
  } catch (error) {
    return { error: error instanceof SitewatchApiError ? error.message : "Could not create this monitor. Please try again." };
  }

  for (const [index, rule] of rules.entries()) {
    try {
      await createTriggerRule(token, monitor.id, rule);
    } catch (error) {
      const reason = error instanceof SitewatchApiError ? error.message : "the API rejected this rule";
      return {
        partial: `The monitor was created, but trigger ${index + 1} could not be saved: ${reason} You can continue to your watchlist and add the trigger later.`,
      };
    }
  }

  try {
    await checkMonitorNow(token, monitor.id);
  } catch (error) {
    const reason = error instanceof SitewatchApiError ? error.message : "the API could not start the check";
    return { partial: `The monitor was created, but its initial check could not be started: ${reason} You can start a check from your watchlist.` };
  }

  redirect("/dashboard?created=1");
}
