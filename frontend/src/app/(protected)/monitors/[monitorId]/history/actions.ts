"use server";

import { revalidatePath } from "next/cache";
import { getSitewatchAccessToken } from "@/lib/api/token";
import { markEventNotRelevant, SitewatchApiError } from "@/lib/api/client";

export type NotRelevantState = { error?: string; success?: boolean } | null;

export async function markNotRelevantAction(
  eventId: string,
  monitorId: string,
  _previousState: NotRelevantState,
  _formData: FormData,
): Promise<NotRelevantState> {
  void _previousState;
  void _formData;
  const uuidPattern = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
  if (!uuidPattern.test(eventId) || !uuidPattern.test(monitorId)) {
    return { error: "This change could not be identified. Refresh the history and try again." };
  }

  const token = await getSitewatchAccessToken();
  if (!token) return { error: "Your session expired. Sign in again to update this change." };

  try {
    await markEventNotRelevant(token, eventId);
  } catch (error) {
    return { error: error instanceof SitewatchApiError ? error.message : "Could not update this change. Please try again." };
  }

  revalidatePath(`/monitors/${monitorId}/history`);
  return { success: true };
}
