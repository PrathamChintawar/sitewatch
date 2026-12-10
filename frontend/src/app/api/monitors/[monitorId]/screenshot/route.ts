import { NextResponse } from "next/server";
import { getSitewatchAccessToken } from "@/lib/api/token";

const uuidPattern = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

export async function GET(_request: Request, { params }: { params: Promise<{ monitorId: string }> }) {
  const { monitorId } = await params;
  if (!uuidPattern.test(monitorId)) return new NextResponse(null, { status: 404 });
  const token = await getSitewatchAccessToken();
  if (!token) return new NextResponse(null, { status: 401 });
  const apiUrl = process.env.SITEWATCH_API_URL;
  if (!apiUrl) return new NextResponse(null, { status: 503 });

  let response: Response;
  try {
    response = await fetch(new URL(`/monitors/${encodeURIComponent(monitorId)}/screenshot`, apiUrl), {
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
