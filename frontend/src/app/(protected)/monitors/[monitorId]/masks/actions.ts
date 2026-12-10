"use server";

import { revalidatePath } from "next/cache";
import { getSitewatchAccessToken } from "@/lib/api/token";
import { createMask, deleteMask, SitewatchApiError, updateMask } from "@/lib/api/client";

export type MaskActionState = { error?: string; success?: string } | null;
const uuidPattern = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

async function credentials(monitorId: string) {
  if (!uuidPattern.test(monitorId)) return { error: "This monitor could not be identified. Refresh and try again." } as const;
  const token = await getSitewatchAccessToken();
  if (!token) return { error: "Your session expired. Sign in again and retry." } as const;
  return { token } as const;
}

function apiError(error: unknown) {
  return error instanceof SitewatchApiError ? error.message : "Could not update masks. Please try again.";
}

export async function addMaskAction(monitorId: string, _previous: MaskActionState, formData: FormData): Promise<MaskActionState> {
  void _previous;
  const selector = String(formData.get("selector") ?? "").trim();
  const reason = String(formData.get("reason") ?? "").trim();
  if (!selector) return { error: "Enter a CSS selector." };
  if (selector.length > 2000) return { error: "The selector is too long." };
  if (!reason) return { error: "Add a short reason so this mask is clear later." };
  const auth = await credentials(monitorId);
  if ("error" in auth) return auth;
  try {
    await createMask(auth.token, monitorId, { selector, reason, active: true });
  } catch (error) {
    return { error: apiError(error) };
  }
  revalidatePath(`/monitors/${monitorId}/masks`);
  return { success: "Mask added." };
}

export async function toggleMaskAction(monitorId: string, maskId: string, active: boolean): Promise<MaskActionState> {
  if (!uuidPattern.test(maskId)) return { error: "This mask could not be identified. Refresh and try again." };
  const auth = await credentials(monitorId);
  if ("error" in auth) return auth;
  try {
    await updateMask(auth.token, monitorId, maskId, { active });
  } catch (error) {
    return { error: apiError(error) };
  }
  revalidatePath(`/monitors/${monitorId}/masks`);
  return { success: active ? "Mask enabled." : "Mask disabled." };
}

export async function deleteMaskAction(monitorId: string, maskId: string): Promise<MaskActionState> {
  if (!uuidPattern.test(maskId)) return { error: "This mask could not be identified. Refresh and try again." };
  const auth = await credentials(monitorId);
  if ("error" in auth) return auth;
  try {
    await deleteMask(auth.token, monitorId, maskId);
  } catch (error) {
    return { error: apiError(error) };
  }
  revalidatePath(`/monitors/${monitorId}/masks`);
  return { success: "Mask deleted." };
}
