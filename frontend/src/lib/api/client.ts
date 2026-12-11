import "server-only";

import type { components } from "@/lib/api/schema";

type MonitorCreate = components["schemas"]["MonitorCreate"];
type MonitorPreviewRequest = components["schemas"]["MonitorPreviewRequest"];
type MonitorPreviewResponse = components["schemas"]["MonitorPreviewResponse"];
type MonitorUpdate = components["schemas"]["MonitorUpdate"];
type MonitorStatusUpdate = components["schemas"]["MonitorStatusUpdate"];
type MonitorResponse = components["schemas"]["MonitorResponse"];
type MonitorPage = components["schemas"]["PageResponse_MonitorResponse_"];
type ChangeEventResponse = components["schemas"]["ChangeEventResponse"];
type ChangeEventPage = components["schemas"]["PageResponse_ChangeEventResponse_"];
type CheckPage = components["schemas"]["PageResponse_CheckResponse_"];
type NotRelevantResponse = components["schemas"]["NotRelevantResponse"];
type RuleCreate = components["schemas"]["RuleCreate"];
type RuleResponse = components["schemas"]["RuleResponse"];
type MaskResponse = components["schemas"]["MaskResponse"];
type MaskCreate = components["schemas"]["MaskCreate"];
type MaskUpdate = components["schemas"]["MaskUpdate"];
type MaskPage = components["schemas"]["PageResponse_MaskResponse_"];
type ScreenshotMetadata = components["schemas"]["ScreenshotMetadataResponse"];
type JobResponse = components["schemas"]["JobResponse"];
type NotificationPreferences = components["schemas"]["NotificationPreferencesResponse"];
type UserProfile = components["schemas"]["UserProfileResponse"];
type AvatarUpload = components["schemas"]["AvatarUpload"];
type PasswordResetRequest = components["schemas"]["PasswordResetRequest"];
type PasswordResetRequestResponse = components["schemas"]["PasswordResetRequestResponse"];
type PasswordResetConfirm = components["schemas"]["PasswordResetConfirm"];
type PasswordResetConfirmResponse = components["schemas"]["PasswordResetConfirmResponse"];
type PasswordChangeRequest = components["schemas"]["PasswordChangeRequest"];
type PasswordChangeResponse = components["schemas"]["PasswordChangeResponse"];

export class SitewatchApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly detail: unknown,
  ) {
    super(message);
    this.name = "SitewatchApiError";
  }
}

function getErrorMessage(detail: unknown, status: number): string {
  if (status === 405) return "This backend does not have the page preview route yet. Restart the Sitewatch backend, then try again.";
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    const messages = detail.flatMap((issue) => {
      if (!issue || typeof issue !== "object" || !("msg" in issue) || typeof issue.msg !== "string") return [];
      return [issue.msg];
    });
    if (messages.length) return messages.join(" ");
  }
  if (detail && typeof detail === "object" && "message" in detail && typeof detail.message === "string") {
    return detail.message;
  }
  if (detail && typeof detail === "object" && "code" in detail && typeof detail.code === "string") {
    if (detail.code === "frequency_limit_exceeded") return "Your plan does not allow checks this frequently.";
    if (detail.code === "monitor_limit_reached") return "You have reached your monitor limit.";
    if (detail.code === "invalid_url") return "Enter a valid, publicly accessible HTTP or HTTPS URL.";
  }
  if (status === 401) return "Your session expired. Sign in again and retry.";
  if (status === 403) return "This request is not allowed for your account settings.";
  return "Sitewatch could not complete the request. Please try again.";
}

async function request<T>(
  path: string,
  token: string,
  body?: unknown,
  method?: "GET" | "POST" | "PATCH" | "DELETE",
): Promise<T> {
  const baseUrl = process.env.SITEWATCH_API_URL;
  if (!baseUrl) throw new Error("SITEWATCH_API_URL is not configured.");

  let response: Response;
  try {
    response = await fetch(new URL(path, baseUrl), {
      method: method ?? (body === undefined ? "GET" : "POST"),
      headers: {
        Authorization: `Bearer ${token}`,
        ...(body === undefined ? {} : { "content-type": "application/json" }),
      },
      ...(body === undefined ? {} : { body: JSON.stringify(body) }),
      cache: "no-store",
    });
  } catch {
    throw new SitewatchApiError("Sitewatch API is unavailable. Check that the backend is running.", 0, null);
  }

  const result: unknown = response.status === 204 ? null : await response.json().catch(() => null);
  if (!response.ok) {
    const detail = result && typeof result === "object" && "detail" in result ? result.detail : result;
    throw new SitewatchApiError(getErrorMessage(detail, response.status), response.status, detail);
  }
  return result as T;
}

async function publicRequest<T>(path: string, body: unknown): Promise<T> {
  const baseUrl = process.env.SITEWATCH_API_URL;
  if (!baseUrl) throw new Error("SITEWATCH_API_URL is not configured.");
  let response: Response;
  try {
    response = await fetch(new URL(path, baseUrl), {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(body),
      cache: "no-store",
    });
  } catch {
    throw new SitewatchApiError("Sitewatch API is unavailable. Check that the backend is running.", 0, null);
  }
  const result: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = result && typeof result === "object" && "detail" in result ? result.detail : result;
    throw new SitewatchApiError(getErrorMessage(detail, response.status), response.status, detail);
  }
  return result as T;
}

export function createMonitor(token: string, payload: MonitorCreate): Promise<MonitorResponse> {
  return request<MonitorResponse>("/monitors", token, payload);
}

export function previewMonitor(token: string, payload: MonitorPreviewRequest): Promise<MonitorPreviewResponse> {
  return request<MonitorPreviewResponse>("/monitors/preview", token, payload);
}

export function updateMonitor(token: string, monitorId: string, payload: MonitorUpdate): Promise<MonitorResponse> {
  return request<MonitorResponse>(`/monitors/${encodeURIComponent(monitorId)}`, token, payload, "PATCH");
}

export function updateMonitorStatus(token: string, monitorId: string, status: "active" | "paused"): Promise<MonitorResponse> {
  const payload: MonitorStatusUpdate = { status };
  return request<MonitorResponse>(`/monitors/${encodeURIComponent(monitorId)}/status`, token, payload, "PATCH");
}

export async function deleteMonitor(token: string, monitorId: string): Promise<void> {
  await request<null>(`/monitors/${encodeURIComponent(monitorId)}`, token, undefined, "DELETE");
}

export function checkMonitorNow(token: string, monitorId: string): Promise<JobResponse> {
  return request<JobResponse>(`/monitors/${encodeURIComponent(monitorId)}/check-now`, token, {}, "POST");
}

export function getNotificationPreferences(token: string): Promise<NotificationPreferences> {
  return request<NotificationPreferences>("/users/me/notification-preferences", token);
}

export function updateNotificationPreferences(token: string, digestCadence: "hourly" | "daily", emailNotificationsEnabled: boolean, changeAlertsEnabled: boolean, statusAlertsEnabled: boolean): Promise<NotificationPreferences> {
  return request<NotificationPreferences>("/users/me/notification-preferences", token, { digest_cadence: digestCadence, email_notifications_enabled: emailNotificationsEnabled, change_alerts_enabled: changeAlertsEnabled, status_alerts_enabled: statusAlertsEnabled }, "PATCH");
}

export function getUserProfile(token: string): Promise<UserProfile> {
  return request<UserProfile>("/users/me/profile", token);
}

export function updateUserProfile(token: string, name: string): Promise<UserProfile> {
  return request<UserProfile>("/users/me/profile", token, { name }, "PATCH");
}

export function updateThemePreference(token: string, theme: UserProfile["theme_preference"]): Promise<UserProfile> {
  return request<UserProfile>("/users/me/profile/theme", token, { theme_preference: theme }, "PATCH");
}

export async function uploadUserAvatar(token: string, file: File): Promise<void> {
  const baseUrl = process.env.SITEWATCH_API_URL;
  if (!baseUrl) throw new Error("SITEWATCH_API_URL is not configured.");
  const payload: AvatarUpload = {
    content_type: file.type as AvatarUpload["content_type"],
    data: Buffer.from(await file.arrayBuffer()).toString("base64"),
  };
  let response: Response;
  try {
    response = await fetch(new URL("/users/me/avatar", baseUrl), {
      method: "PUT",
      headers: { Authorization: `Bearer ${token}`, "content-type": "application/json" },
      body: JSON.stringify(payload),
      cache: "no-store",
    });
  } catch {
    throw new SitewatchApiError("Sitewatch API is unavailable. Check that the backend is running.", 0, null);
  }
  if (!response.ok) {
    const result: unknown = await response.json().catch(() => null);
    const detail = result && typeof result === "object" && "detail" in result ? result.detail : result;
    throw new SitewatchApiError(getErrorMessage(detail, response.status), response.status, detail);
  }
}

export async function deleteUserAvatar(token: string): Promise<void> {
  await request<null>("/users/me/avatar", token, undefined, "DELETE");
}

export function updateUserPassword(token: string, payload: PasswordChangeRequest): Promise<PasswordChangeResponse> {
  return request<PasswordChangeResponse>("/users/me/password", token, payload, "PUT");
}

export function requestPasswordReset(email: string): Promise<PasswordResetRequestResponse> {
  const payload: PasswordResetRequest = { email };
  return publicRequest<PasswordResetRequestResponse>("/auth/password-reset/request", payload);
}

export function confirmPasswordReset(payload: PasswordResetConfirm): Promise<PasswordResetConfirmResponse> {
  return publicRequest<PasswordResetConfirmResponse>("/auth/password-reset/confirm", payload);
}

export async function deleteAccount(token: string): Promise<void> {
  await request<null>("/users/me/account", token, undefined, "DELETE");
}

export function createTriggerRule(
  token: string,
  monitorId: string,
  payload: RuleCreate,
): Promise<RuleResponse> {
  return request<RuleResponse>(`/monitors/${encodeURIComponent(monitorId)}/rules`, token, payload);
}

export function listMonitors(
  token: string,
  pagination: { limit?: number; offset?: number } = {},
): Promise<MonitorPage> {
  const limit = Math.max(1, Math.min(100, Math.trunc(pagination.limit ?? 50)));
  const offset = Math.max(0, Math.trunc(pagination.offset ?? 0));
  const query = new URLSearchParams({ limit: String(limit), offset: String(offset) });
  return request<MonitorPage>(`/monitors?${query}`, token);
}

export function getMonitor(token: string, monitorId: string): Promise<MonitorResponse> {
  return request<MonitorResponse>(`/monitors/${encodeURIComponent(monitorId)}`, token);
}

export function listChangeEvents(
  token: string,
  monitorId: string,
  pagination: { limit?: number; offset?: number } = {},
): Promise<ChangeEventPage> {
  const limit = Math.max(1, Math.min(100, Math.trunc(pagination.limit ?? 20)));
  const offset = Math.max(0, Math.trunc(pagination.offset ?? 0));
  const query = new URLSearchParams({ limit: String(limit), offset: String(offset) });
  return request<ChangeEventPage>(`/monitors/${encodeURIComponent(monitorId)}/change-events?${query}`, token);
}

export function listChecks(
  token: string,
  monitorId: string,
  pagination: { limit?: number; offset?: number } = {},
): Promise<CheckPage> {
  const limit = Math.max(1, Math.min(100, Math.trunc(pagination.limit ?? 100)));
  const offset = Math.max(0, Math.trunc(pagination.offset ?? 0));
  const query = new URLSearchParams({ limit: String(limit), offset: String(offset) });
  return request<CheckPage>(`/monitors/${encodeURIComponent(monitorId)}/checks?${query}`, token);
}

export function markEventNotRelevant(token: string, eventId: string): Promise<NotRelevantResponse> {
  return request<NotRelevantResponse>(`/change-events/${encodeURIComponent(eventId)}/not-relevant`, token, undefined, "POST");
}

export function listMasks(token: string, monitorId: string): Promise<MaskPage> {
  return request<MaskPage>(`/monitors/${encodeURIComponent(monitorId)}/masks?limit=100&offset=0`, token);
}

export function createMask(token: string, monitorId: string, payload: MaskCreate): Promise<MaskResponse> {
  return request<MaskResponse>(`/monitors/${encodeURIComponent(monitorId)}/masks`, token, payload);
}

export function updateMask(token: string, monitorId: string, maskId: string, payload: MaskUpdate): Promise<MaskResponse> {
  return request<MaskResponse>(`/monitors/${encodeURIComponent(monitorId)}/masks/${encodeURIComponent(maskId)}`, token, payload, "PATCH");
}

export async function deleteMask(token: string, monitorId: string, maskId: string): Promise<void> {
  await request<null>(`/monitors/${encodeURIComponent(monitorId)}/masks/${encodeURIComponent(maskId)}`, token, undefined, "DELETE");
}

export function getScreenshotMetadata(token: string, monitorId: string): Promise<ScreenshotMetadata> {
  return request<ScreenshotMetadata>(`/monitors/${encodeURIComponent(monitorId)}/screenshot/metadata`, token);
}

export type {
  ChangeEventPage,
  ChangeEventResponse,
  CheckPage,
  MonitorCreate,
  JobResponse,
  NotificationPreferences,
  UserProfile,
  MonitorUpdate,
  MonitorStatusUpdate,
  MonitorPage,
  MonitorResponse,
  MaskCreate,
  MaskPage,
  MaskResponse,
  MaskUpdate,
  ScreenshotMetadata,
  NotRelevantResponse,
  RuleCreate,
  RuleResponse,
};
