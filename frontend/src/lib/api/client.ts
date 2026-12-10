import "server-only";

import type { components } from "@/lib/api/schema";

type MonitorCreate = components["schemas"]["MonitorCreate"];
type MonitorResponse = components["schemas"]["MonitorResponse"];
type MonitorPage = components["schemas"]["PageResponse_MonitorResponse_"];
type RuleCreate = components["schemas"]["RuleCreate"];
type RuleResponse = components["schemas"]["RuleResponse"];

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
): Promise<T> {
  const baseUrl = process.env.SITEWATCH_API_URL;
  if (!baseUrl) throw new Error("SITEWATCH_API_URL is not configured.");

  let response: Response;
  try {
    response = await fetch(new URL(path, baseUrl), {
      method: body === undefined ? "GET" : "POST",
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

export function createMonitor(token: string, payload: MonitorCreate): Promise<MonitorResponse> {
  return request<MonitorResponse>("/monitors", token, payload);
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

export type { MonitorCreate, MonitorPage, MonitorResponse, RuleCreate, RuleResponse };
