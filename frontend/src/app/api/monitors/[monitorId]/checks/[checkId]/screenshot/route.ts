import { NextResponse } from "next/server";
import { getSitewatchAccessToken } from "@/lib/api/token";

const uuidPattern = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

export async function GET(request: Request, { params }: { params: Promise<{ monitorId: string; checkId: string }> }) {
  const { monitorId, checkId } = await params;
  if (!uuidPattern.test(monitorId) || !uuidPattern.test(checkId)) return new NextResponse(null, { status: 404 });
  const version = new URL(request.url).searchParams.get("version");
  if (version !== "current" && version !== "previous") return new NextResponse(null, { status: 400 });
  const token = await getSitewatchAccessToken();
  if (!token) return new NextResponse(null, { status: 401 });
  const apiUrl = process.env.SITEWATCH_API_URL;
  if (!apiUrl) return new NextResponse(null, { status: 503 });

  let response: Response;
  try {
    const path = `/monitors/${encodeURIComponent(monitorId)}/checks/${encodeURIComponent(checkId)}/screenshot?version=${version}`;
    response = await fetch(new URL(path, apiUrl), {
      headers: { Authorization: `Bearer ${token}` },
      cache: "no-store",
    });
  } catch {
    return new NextResponse(null, { status: 503 });
  }
  if (!response.ok) return new NextResponse(null, { status: response.status });
  return new NextResponse(await response.arrayBuffer(), {
    headers: { "content-type": "image/png", "cache-control": "private, no-store" },
  });
}
