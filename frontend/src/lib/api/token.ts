import "server-only";

import { headers } from "next/headers";
import { getToken } from "next-auth/jwt";

export async function getSitewatchAccessToken(): Promise<string | null> {
  const authSecret = process.env.AUTH_SECRET;
  if (!authSecret) return null;

  const sessionToken = await getToken({
    req: { headers: await headers() },
    secret: authSecret,
    secureCookie: process.env.NODE_ENV === "production",
  });
  const accessToken = sessionToken?.sitewatchAccessToken;
  const expiresAt = sessionToken?.sitewatchAccessTokenExpiresAt;

  if (!accessToken || !expiresAt || expiresAt <= Date.now()) return null;
  return accessToken;
}
