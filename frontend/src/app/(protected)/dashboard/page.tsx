import Link from "next/link";
import { Activity, AlertCircle, ArrowDown, ArrowRight, ArrowUp, CheckCircle2, Clock3, Code2, ExternalLink, Globe2, Plus, ShieldAlert, PauseCircle } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { listMonitors, SitewatchApiError, type MonitorResponse } from "@/lib/api/client";
import { getSitewatchAccessToken } from "@/lib/api/token";
import { MonitorActions } from "./monitor-actions";

const PAGE_SIZE = 25;

type StatusLabel = "active" | "blocked" | "broken" | "paused" | "unknown";

const statusPresentation: Record<StatusLabel, { label: string; className: string; icon: LucideIcon }> = {
  active: { label: "Active", className: "border-[var(--status-active-line)] bg-[var(--status-active-bg)] text-[var(--status-active-ink)]", icon: CheckCircle2 },
  blocked: { label: "Blocked", className: "border-[#f0e2c9] bg-[#fff8eb] text-[#92703c]", icon: ShieldAlert },
  broken: { label: "Broken", className: "border-[#efd9d4] bg-[#fff5f2] text-[#a85b4a]", icon: AlertCircle },
  paused: { label: "Paused", className: "border-[var(--status-paused-line)] bg-[var(--status-paused-bg)] text-[var(--status-paused-ink)]", icon: PauseCircle },
  unknown: { label: "Unknown", className: "border-[#e2e7e3] bg-[#f4f6f4] text-[#6f7b73]", icon: Activity },
};

function statusFor(value: string): StatusLabel {
  if (value === "active") return "active";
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

function scheduledLabel(value: string): string {
  return new Intl.DateTimeFormat("en", { dateStyle: "medium", timeStyle: "short" }).format(new Date(value));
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
      <CardContent className="monitor-card p-4 sm:p-5">
        <div className="flex items-start gap-3.5">
          <span className="mt-0.5 grid size-10 shrink-0 place-items-center rounded-xl bg-[#edf3fc] text-[#49658c]"><Globe2 className="size-4.5" /></span>
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1"><a href={monitor.url} target="_blank" rel="noreferrer" className="group inline-flex max-w-full items-center gap-1.5 text-sm font-semibold text-[#24372e] hover:text-[#56765d]"><span className="truncate">{hostname}</span><ExternalLink className="size-3 shrink-0 opacity-0 transition group-hover:opacity-70" /></a><span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium ${presentation.className}`}><StatusIcon className="size-3.5" />{presentation.label}</span></div>
            <p className="mt-1 truncate text-xs text-[#909a92]" title={monitor.url}>{monitor.url}</p>
          </div>
          <MonitorActions monitorId={monitor.id} hostname={hostname} status={monitor.status} />
        </div>
        <div className="monitor-card-details ml-[54px] mt-4 flex flex-col gap-3 border-t border-[#eff1ef] pt-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex min-w-0 flex-wrap items-center gap-x-4 gap-y-2 text-xs text-[#758078]">
            <span className="inline-flex items-center gap-1.5"><Clock3 className="size-3.5 text-[#98a29b]" />{frequencyLabel(monitor.frequency_seconds)}</span>
            {monitor.use_js && <span className="inline-flex items-center gap-1.5"><Code2 className="size-3.5 text-[#98a29b]" />JavaScript</span>}
            {monitor.css_selector && <span className="max-w-56 truncate rounded-md bg-[#f4f6f3] px-2 py-1 font-mono text-[11px] text-[#77847a]" title={monitor.css_selector}>{monitor.css_selector}</span>}
          </div>
          <div className="flex flex-wrap gap-x-5 gap-y-1 text-[11px] text-[#7d8880] sm:justify-end"><span title={monitor.last_checked_at ?? undefined}><span className="text-[#a0aaa2]">Last check:</span> {lastChecked}</span><span title={monitor.next_check_at}><span className="text-[#a0aaa2]">Next check:</span> {scheduledLabel(monitor.next_check_at)}</span></div>
        </div>
      </CardContent>
    </Card>
  );
}

function AddMonitorLink() {
  return <Link href="/monitors/new" className="inline-flex h-10 items-center justify-center gap-2 rounded-lg bg-[var(--primary)] px-4 text-sm font-medium text-[var(--primary-foreground)] shadow-sm transition hover:opacity-90"><Plus className="size-4" />Add a monitor</Link>;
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
        <h2 className="mt-4 text-base font-semibold text-[#613d34]">Couldnâ€™t load your monitors</h2>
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
          <p className="mt-2 text-sm text-[#748079]">A clear view of the pages you are keeping an eye on.</p>
          <p className="mt-1 max-w-xl text-xs leading-5 text-[#89948c]">Active means scheduled for checks. Blocked or broken marks a check problem.</p>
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
          <div className="mt-8 space-y-3 sm:mt-10">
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
