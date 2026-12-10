import Link from "next/link";
import { notFound, redirect } from "next/navigation";
import { ArrowLeft, Layers3 } from "lucide-react";
import { MasksEditor } from "./masks-editor";
import { getMonitor, getScreenshotMetadata, listMasks, SitewatchApiError, type MaskPage, type MonitorResponse, type ScreenshotMetadata } from "@/lib/api/client";
import { getSitewatchAccessToken } from "@/lib/api/token";

const uuidPattern = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

export default async function MonitorMasksPage({ params }: { params: Promise<{ monitorId: string }> }) {
  const { monitorId } = await params;
  if (!uuidPattern.test(monitorId)) notFound();
  const token = await getSitewatchAccessToken();
  if (!token) redirect("/login");

  let monitor: MonitorResponse | undefined;
  let maskPage: MaskPage | undefined;
  let metadata: ScreenshotMetadata | undefined;
  let loadError: unknown;
  try {
    [monitor, maskPage, metadata] = await Promise.all([
      getMonitor(token, monitorId),
      listMasks(token, monitorId),
      getScreenshotMetadata(token, monitorId),
    ]);
  } catch (error) {
    loadError = error;
  }
  if (loadError instanceof SitewatchApiError && loadError.status === 404) notFound();
  if (loadError || !monitor || !maskPage || !metadata) return <main className="mx-auto max-w-3xl px-5 py-16 text-center"><h1 className="text-xl font-semibold text-[#24372e]">Couldn’t load masks</h1><p className="mt-2 text-sm text-[#78837c]">{loadError instanceof SitewatchApiError ? loadError.message : "Sitewatch is temporarily unavailable. Please try again."}</p><Link href="/dashboard" className="mt-5 inline-flex text-sm font-medium text-[#41624c] hover:underline">Back to watchlist</Link></main>;
  let hostname = monitor.url;
  try { hostname = new URL(monitor.url).hostname; } catch { /* keep stored URL visible */ }
  return <main className="mx-auto max-w-7xl px-5 py-9 sm:px-8 sm:py-12">
    <Link href="/dashboard" className="inline-flex items-center gap-2 text-sm font-medium text-[#728078] transition hover:text-[#304e3a]"><ArrowLeft className="size-4" />Back to watchlist</Link>
    <div className="mb-7 mt-6 flex items-start gap-3"><span className="grid size-11 shrink-0 place-items-center rounded-xl bg-[#eef4ed] text-[#41624c]"><Layers3 className="size-5" /></span><div><p className="text-sm text-[#7c8980]">{hostname}</p><h1 className="mt-0.5 text-3xl font-semibold tracking-[-0.04em] text-[#172522]">Mask editor</h1><p className="mt-2 max-w-2xl text-sm leading-6 text-[#748079]">Review the areas Sitewatch ignores when comparing this page, and add your own selectors when needed.</p></div></div>
    <MasksEditor monitorId={monitorId} masks={maskPage.items} metadata={metadata} />
  </main>;
}
