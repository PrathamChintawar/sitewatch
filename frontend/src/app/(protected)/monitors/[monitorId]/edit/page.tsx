import Link from "next/link";
import { notFound, redirect } from "next/navigation";
import { ArrowLeft, ShieldCheck } from "lucide-react";
import { EditMonitorForm } from "./edit-monitor-form";
import { getMonitor, SitewatchApiError, type MonitorResponse } from "@/lib/api/client";
import { getSitewatchAccessToken } from "@/lib/api/token";

const uuidPattern = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

export default async function EditMonitorPage({ params }: { params: Promise<{ monitorId: string }> }) {
  const { monitorId } = await params;
  if (!uuidPattern.test(monitorId)) notFound();
  const token = await getSitewatchAccessToken();
  if (!token) redirect("/login");

  let monitor: MonitorResponse | undefined;
  let loadError: unknown;
  try { monitor = await getMonitor(token, monitorId); } catch (error) { loadError = error; }
  if (loadError instanceof SitewatchApiError && loadError.status === 404) notFound();
  if (loadError || !monitor) return <main className="mx-auto max-w-3xl px-5 py-16 text-center"><h1 className="text-xl font-semibold text-[#24372e]">Couldnâ€™t load this monitor</h1><p className="mt-2 text-sm text-[#78837c]">{loadError instanceof SitewatchApiError ? loadError.message : "Sitewatch is temporarily unavailable. Please try again."}</p><Link href="/dashboard" className="mt-5 inline-flex text-sm font-medium text-[#41624c] hover:underline">Back to watchlist</Link></main>;

  return <div className="mx-auto max-w-5xl px-5 py-9 sm:px-8 sm:py-12">
    <Link href="/dashboard" className="inline-flex items-center gap-2 text-sm font-medium text-[#748079] transition-colors hover:text-[var(--primary)]"><ArrowLeft className="size-4" />Back to watchlist</Link>
    <div className="mt-7 flex flex-wrap items-end justify-between gap-5"><div><p className="text-sm font-medium text-[#708078]">Monitor settings</p><h1 className="mt-1 text-3xl font-semibold tracking-[-0.04em] text-[#172522] sm:text-4xl">Edit monitor</h1><p className="mt-3 max-w-xl text-sm leading-6 text-[#748079]">Update the page or check settings. Changes apply to future checks.</p></div><span className="hidden items-center gap-2 rounded-full border border-[#e1e8e1] bg-white px-3.5 py-2 text-xs font-medium text-[#65746b] sm:inline-flex"><ShieldCheck className="size-4 text-[#587c61]" />Private to your account</span></div>
    <EditMonitorForm monitor={monitor} />
  </div>;
}
