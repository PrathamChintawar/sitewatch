import Link from "next/link";
import { Activity, AlertCircle, ArrowDown, ArrowRight, ArrowUp, CheckCircle2, Clock3, Code2, ExternalLink, Globe2, History, Layers3, Pencil, Plus, ShieldAlert, PauseCircle } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { listMonitors, SitewatchApiError, type MonitorResponse } from "@/lib/api/client";
import { getSitewatchAccessToken } from "@/lib/api/token";

const PAGE_SIZE = 25;

type StatusLabel = "healthy" | "blocked" | "broken" | "paused" | "unknown";

const statusPresentation: Record<StatusLabel, { label: string; className: string; icon: LucideIcon }> = {
  healthy: { label: "Healthy", className: "border-[#dce9db] bg-[#f1f8ef] text-[#4d7150]", icon: CheckCircle2 },
  blocked: { label: "Blocked", className: "border-[#f0e2c9] bg-[#fff8eb] text-[#92703c]", icon: ShieldAlert },
  broken: { label: "Broken", className: "border-[#efd9d4] bg-[#fff5f2] text-[#a85b4a]", icon: AlertCircle },
  paused: { label: "Paused", className: "border-[#e2e7e3] bg-[#f4f6f4] text-[#6f7b73]", icon: PauseCircle },
  unknown: { label: "Unknown", className: "border-[#e2e7e3] bg-[#f4f6f4] text-[#6f7b73]", icon: Activity },
};

function statusFor(value: string): StatusLabel {
  if (value === "active") return "healthy";
  if (value === "blocked" || value === "broken" || value === "paused") return value;
  return "unknown";
}

function frequencyLabel(seconds: number): string {
  if (seconds % 86400 === 0) return `Every ${seconds / 86400} day${seconds === 86400 ? "" : "s"}`;
  if (seconds % 3600 === 0) return `Every ${seconds / 3600} hour${seconds === 3600 ? "" : "s"}`;
  if (seconds % 60 === 0) return `Every ${seconds / 60} minute${seconds === 60 ? "" : "s"}`;
  return `Every ${seconds} seconds`;
}

function lastCheckedLabel(value: string | null): string {
  if (!value) return "Never checked";
  return new Intl.DateTimeFormat("en", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
}

function MonitorRow({ monitor }: { monitor: MonitorResponse }) {
  const presentation = statusPresentation[statusFor(monitor.status)];
  const StatusIcon = presentation.icon;
  const lastChecked = lastCheckedLabel(monitor.last_checked_at);
  let hostname = monitor.url;
  try {
    hostname = new URL(monitor.url).hostname;
  } catch {
    // The API validates stored URLs; keep the original visible if old data is malformed.
  }

  return (
    <Card className="border-[#e5eae5] bg-white shadow-[0_12px_38px_-30px_rgba(20,42,35,0.22)] transition hover:border-[#d4dfd5] hover:shadow-[0_18px_42px_-30px_rgba(20,42,35,0.24)]">
      <CardContent className="flex flex-col gap-4 p-4 sm:flex-row sm:items-center sm:px-5 sm:py-4">
        <div className="flex min-w-0 flex-1 items-center gap-3.5">
          <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-[#f0f4ef] text-[#587363]"><Globe2 className="size-4.5" /></span>
          <div className="min-w-0">
            <a href={monitor.url} target="_blank" rel="noreferrer" className="group inline-flex max-w-full items-center gap-1.5 text-sm font-semibold text-[#24372e] hover:text-[#56765d]">
              <span className="truncate">{hostname}</span><ExternalLink className="size-3 shrink-0 opacity-0 transition group-hover:opacity-70" />
            </a>
            <p className="truncate text-xs text-[#909a92]">{monitor.url}</p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-x-5 gap-y-2 pl-[54px] text-xs text-[#758078] sm:pl-0">
          <span className="inline-flex items-center gap-1.5"><Clock3 className="size-3.5 text-[#98a29b]" />{frequencyLabel(monitor.frequency_seconds)}</span>
          {monitor.use_js && <span className="inline-flex items-center gap-1.5"><Code2 className="size-3.5 text-[#98a29b]" />JavaScript</span>}
          {monitor.css_selector && <span className="max-w-44 truncate rounded-md bg-[#f4f6f3] px-2 py-1 font-mono text-[11px] text-[#77847a]" title={monitor.css_selector}>{monitor.css_selector}</span>}
        </div>

        <div className="flex items-center justify-between gap-3 border-t border-[#eff1ef] pt-3 pl-[54px] sm:min-w-[18rem] sm:justify-end sm:border-0 sm:pt-0 sm:pl-0">
          <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium ${presentation.className}`}><StatusIcon className="size-3.5" />{presentation.label}</span>
          <span className="min-w-32 text-right text-xs text-[#7d8880]" title={monitor.last_checked_at ?? undefined}>
            <span className="block text-[10px] uppercase tracking-[0.1em] text-[#a1aaa3]">Last checked</span>
            <time dateTime={monitor.last_checked_at ?? undefined}>{lastChecked}</time>
          </span>
          <Link href={`/monitors/${monitor.id}/history`} aria-label={`View change history for ${hostname}`} className="grid size-9 shrink-0 place-items-center rounded-lg text-[#819087] transition hover:bg-[#f0f4ef] hover:text-[#3d5d49]"><History className="size-4" /></Link>
          <Link href={`/monitors/${monitor.id}/masks`} aria-label={`Edit masks for ${hostname}`} className="grid size-9 shrink-0 place-items-center rounded-lg text-[#819087] transition hover:bg-[#f0f4ef] hover:text-[#3d5d49]"><Layers3 className="size-4" /></Link>
          <Link href={`/monitors/${monitor.id}/edit`} aria-label={`Edit monitor ${hostname}`} title="Edit monitor" className="grid size-9 shrink-0 place-items-center rounded-lg text-[#819087] transition hover:bg-[#f0f4ef] hover:text-[#3d5d49]"><Pencil className="size-4" /></Link>
        </div>
      </CardContent>
    </Card>
  );
}

function AddMonitorLink() {
  return <Link href="/monitors/new" className="inline-flex h-10 items-center justify-center gap-2 rounded-lg bg-[#102d2a] px-4 text-sm font-medium text-[#d6f36a] shadow-sm transition hover:bg-[#21443e]"><Plus className="size-4" />Add a monitor</Link>;
}

function EmptyState({ pageHasNoItems }: { pageHasNoItems: boolean }) {
  return (
    <Card className="mt-8 border-dashed border-[#dce3dd] bg-white/75 shadow-none">
      <CardContent className="flex min-h-72 flex-col items-center justify-center px-6 text-center">
        <span className="grid size-12 place-items-center rounded-2xl bg-[#eef3ed] text-[#385950]"><Globe2 className="size-5" /></span>
        <h2 className="mt-5 text-lg font-semibold">{pageHasNoItems ? "No monitors on this page" : "Your watchlist is empty"}</h2>
        <p className="mt-2 max-w-sm text-sm leading-6 text-[#78837c]">{pageHasNoItems ? "Go back to the previous page of your watchlist." : "Add a page and Sitewatch will check it on a schedule, keeping an eye out for meaningful updates."}</p>
        <div className="mt-5">{pageHasNoItems ? <Link href="/dashboard" className="inline-flex items-center gap-1.5 text-sm font-medium text-[#42644f] hover:text-[#274633]"><ArrowLeftIcon />Back to first page</Link> : <AddMonitorLink />}</div>
      </CardContent>
    </Card>
  );
}

function ArrowLeftIcon() {
  return <ArrowRight className="size-4 rotate-180" />;
}

function ListError({ message }: { message: string }) {
  return (
    <Card className="mt-8 border-[#eddbd5] bg-[#fffaf8] shadow-none">
      <CardContent className="flex min-h-64 flex-col items-center justify-center px-6 text-center">
        <span className="grid size-11 place-items-center rounded-xl bg-[#f9e9e4] text-[#a95c49]"><AlertCircle className="size-5" /></span>
        <h2 className="mt-4 text-base font-semibold text-[#613d34]">Couldn’t load your monitors</h2>
        <p className="mt-2 max-w-md text-sm leading-6 text-[#8b655b]">{message}</p>
        <Link href="/dashboard?refresh=1" className="mt-5 inline-flex items-center gap-2 rounded-lg border border-[#e8d7d2] bg-white px-3.5 py-2 text-sm font-medium text-[#785146] transition hover:bg-[#fff4f0]">Try again<ArrowRight className="size-4" /></Link>
      </CardContent>
    </Card>
  );
}

export default async function DashboardPage({
  searchParams,
}: {
  searchParams: Promise<{ created?: string; updated?: string; page?: string }>;
}) {
  const params = await searchParams;
  const requestedPage = Number.parseInt(params.page ?? "1", 10);
  const currentPage = Number.isFinite(requestedPage) && requestedPage > 0 ? requestedPage : 1;
  const token = await getSitewatchAccessToken();

  let data;
  let error: string | null = null;
  if (!token) {
    error = "Your sign-in has expired. Please sign in again to view your watchlist.";
  } else {
    try {
      data = await listMonitors(token, { limit: PAGE_SIZE, offset: (currentPage - 1) * PAGE_SIZE });
    } catch (cause) {
      error = cause instanceof SitewatchApiError ? cause.message : "Sitewatch is temporarily unavailable. Please try again.";
    }
  }

  const total = data?.total ?? 0;
  const pageCount = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const monitors = data?.items ?? [];

  return (
    <div id="monitors" className="mx-auto max-w-7xl px-5 py-9 sm:px-8 sm:py-12">
      <div className="flex flex-wrap items-end justify-between gap-5">
        <div>
          <p className="text-sm font-medium text-[#708078]">Your workspace</p>
          <h1 className="mt-1 text-3xl font-semibold tracking-[-0.04em] text-[#172522] sm:text-4xl">Watchlist</h1>
          <p className="mt-2 text-sm text-[#748079]">A clear view of the pages you’re keeping an eye on.</p>
        </div>
        <div className="flex w-full items-center justify-between gap-4 sm:w-auto">
          {!error && <span className="text-xs font-medium text-[#8a948d]">{total} {total === 1 ? "monitor" : "monitors"}</span>}
          <AddMonitorLink />
        </div>
      </div>

      {params.created === "1" && <p role="status" className="mt-6 rounded-xl border border-[#dce8d9] bg-[#f2f8ef] px-4 py-3 text-sm text-[#456449]">Your monitor was created successfully.</p>}
      {params.updated === "1" && <p role="status" className="mt-6 rounded-xl border border-[#dce8d9] bg-[#f2f8ef] px-4 py-3 text-sm text-[#456449]">Monitor settings saved.</p>}

      {error ? <ListError message={error} /> : monitors.length === 0 ? (
        <EmptyState pageHasNoItems={total > 0} />
      ) : (
        <>
          <div className="mb-3 mt-8 hidden items-center px-5 text-[10px] font-semibold uppercase tracking-[0.14em] text-[#a0aaa2] sm:flex">
            <span className="flex-1">Page</span><span className="w-[34rem]">Settings</span><span className="min-w-64 text-right">Status and last check</span>
          </div>
          <div className="space-y-3">
            {monitors.map((monitor) => <MonitorRow key={monitor.id} monitor={monitor} />)}
          </div>
          {pageCount > 1 && <nav aria-label="Monitor pages" className="mt-6 flex items-center justify-between rounded-xl border border-[#e5eae5] bg-white px-4 py-3">
            <span className="text-xs text-[#808b83]">Page {currentPage} of {pageCount}</span>
            <div className="flex gap-2">
              {currentPage > 1 && <Link href={`/dashboard?page=${currentPage - 1}`} className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-[#e0e6e0] px-3 text-xs font-medium text-[#56645b] hover:bg-[#f6f8f5]"><ArrowDown className="size-3.5 rotate-90" />Previous</Link>}
              {currentPage < pageCount && <Link href={`/dashboard?page=${currentPage + 1}`} className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-[#e0e6e0] px-3 text-xs font-medium text-[#56645b] hover:bg-[#f6f8f5]">Next<ArrowUp className="size-3.5 rotate-90" /></Link>}
            </div>
          </nav>}
        </>
      )}
    </div>
  );
}
