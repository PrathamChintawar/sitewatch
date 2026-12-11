import { getSitewatchAccessToken } from "@/lib/api/token";

export async function GET() {
  const token = await getSitewatchAccessToken();
  if (!token) return new Response(null, { status: 401 });

  const apiUrl = process.env.SITEWATCH_API_URL;
  if (!apiUrl) return new Response(null, { status: 503 });

  let upstream: Response;
  try {
    upstream = await fetch(new URL("/users/me/avatar", apiUrl), {
      headers: { Authorization: `Bearer ${token}` },
      cache: "no-store",
    });
  } catch {
    return new Response(null, { status: 503 });
  }

  if (!upstream.ok) return new Response(null, { status: upstream.status });
  const contentType = upstream.headers.get("content-type") ?? "";
  if (!["image/png", "image/jpeg", "image/gif", "image/webp"].includes(contentType)) {
    return new Response(null, { status: 415 });
  }
  return new Response(upstream.body, {
    headers: {
      "Content-Type": contentType,
      "Cache-Control": "private, no-store",
      "X-Content-Type-Options": "nosniff",
    },
  });
}
