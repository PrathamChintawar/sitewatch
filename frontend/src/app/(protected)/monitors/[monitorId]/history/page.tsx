import Link from "next/link";
import { ArrowDown, ArrowLeft, ArrowRight, ArrowUp, CalendarClock, CheckCircle2, Clock3, FileText, History, Sparkles } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { getMonitor, listChangeEvents, listChecks, SitewatchApiError, type ChangeEventResponse, type MonitorResponse } from "@/lib/api/client";
import { getSitewatchAccessToken } from "@/lib/api/token";
import { ChangeFeedbackButton } from "./change-feedback";
import { VisualComparison } from "./visual-comparison";

const PAGE_SIZE = 20;

type RecordValue = Record<string, unknown>;
type TextBlock = { kind: string; text: string };
type WordDiff = { operation: "equal" | "insert" | "delete"; text: string };

function isRecord(value: unknown): value is RecordValue {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

function textBlock(value: unknown): TextBlock | null {
  if (!isRecord(value) || typeof value.text !== "string") return null;
  return { kind: typeof value.kind === "string" ? value.kind : "content", text: value.text };
}

function blocks(report: RecordValue, key: string): TextBlock[] {
  const value = report[key];
  if (!Array.isArray(value)) return [];
  return value.map(textBlock).filter((block): block is TextBlock => block !== null);
}

function modifiedBlocks(report: RecordValue): { before: TextBlock; after: TextBlock; wordDiff: WordDiff[] }[] {
  if (!Array.isArray(report.modified)) return [];
  return report.modified.flatMap((item) => {
    if (!isRecord(item)) return [];
    const before = textBlock(item.old);
    const after = textBlock(item.new);
    if (!before || !after) return [];
    const wordDiff = Array.isArray(item.word_diff)
      ? item.word_diff.flatMap((part) => isRecord(part) && typeof part.text === "string" && ["equal", "insert", "delete"].includes(String(part.operation))
        ? [{ operation: part.operation as WordDiff["operation"], text: part.text }]
        : [])
      : [];
    return [{ before, after, wordDiff }];
  });
}

function currencyPrefix(value: unknown): string {
  if (typeof value !== "string") return "";
  const prefixes: Record<string, string> = { USD: "$", CAD: "CA$", AUD: "A$", EUR: "â‚¬", GBP: "Â£", INR: "â‚¹", JPY: "Â¥" };
  return prefixes[value.toUpperCase()] ?? `${value.toUpperCase()} `;
}

function displayTypedValue(value: unknown, type: string, currency: unknown): string {
  if (value === null || value === undefined || value === "") return "not detected";
  const stringValue = String(value);
  if (type === "price") return `${currencyPrefix(currency)}${stringValue}`;
  if (type === "stock_status") return stringValue.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
  return stringValue;
}

function typedChangeLabel(change: RecordValue): string {
  const type = typeof change.type === "string" ? change.type : "Change";
  const title = type === "stock_status" ? "Stock status" : type.charAt(0).toUpperCase() + type.slice(1);
  const before = displayTypedValue(change.before, type, change.currency);
  const after = displayTypedValue(change.after, type, change.currency);
  return `${title}: ${before} to ${after}`;
}

function kindLabel(kind: string): string {
  return ({ heading: "Heading", paragraph: "Paragraph", list_item: "List item", table_row: "Table row" } as Record<string, string>)[kind] ?? "Page content";
}

function CollapsedContext({ text, index }: { text: string; index: number }) {
  return (
    <details className="inline">
      <summary aria-label={`Show unchanged context ${index + 1}`} className="inline cursor-pointer rounded px-1 text-[#8a948c] underline decoration-dotted underline-offset-2 hover:bg-[#eef2ee] hover:text-[#44554a]">â€¦</summary>
      <span className="whitespace-pre-wrap text-[#647168]">{text}</span>
    </details>
  );
}

function WordHighlightedText({ parts, side, fallback }: { parts: WordDiff[]; side: "before" | "after"; fallback: string }) {
  if (!parts.length) return <span>{fallback}</span>;
  return <span className="whitespace-pre-wrap">{parts.map((part, index) => {
    if (part.operation === "equal") return <CollapsedContext key={index} text={part.text} index={index} />;
    if (side === "before" && part.operation === "delete") return <del key={index} className="rounded-sm bg-[#fde7e4] px-0.5 text-[#a7473e] decoration-[#c36156]">{part.text}</del>;
    if (side === "after" && part.operation === "insert") return <ins key={index} className="rounded-sm bg-[#e1f2df] px-0.5 text-[#32663d] decoration-transparent no-underline">{part.text}</ins>;
    return null;
  })}</span>;
}

function ChangeGroup({ title, tone, items }: { title: string; tone: "added" | "removed"; items: TextBlock[] }) {
  if (!items.length) return null;
  const added = tone === "added";
  return (
    <section className="mt-5">
      <div className="mb-2.5 flex items-center gap-2">
        <span className={`size-2 rounded-full ${added ? "bg-[#58a363]" : "bg-[#cc7267]"}`} />
        <h4 className="text-xs font-semibold uppercase tracking-[0.12em] text-[#59665d]">{title}</h4>
        <span className="text-xs text-[#9ba49d]">{items.length}</span>
      </div>
      <div className="space-y-2">
        {items.map((item, index) => <div key={`${item.text}-${index}`} className={`rounded-lg border px-3.5 py-3 ${added ? "border-[#d9ead8] bg-[#f4faf2]" : "border-[#f0ddda] bg-[#fff7f5]"}`}>
          <p className={`mb-1 text-[10px] font-semibold uppercase tracking-[0.1em] ${added ? "text-[#6c8d6b]" : "text-[#aa7169]"}`}>{kindLabel(item.kind)}</p>
          <p className={`whitespace-pre-wrap text-sm leading-6 ${added ? "text-[#355b3b]" : "text-[#864b44] line-through decoration-[#d1887d]"}`}>{item.text}</p>
        </div>)}
      </div>
    </section>
  );
}

function ModifiedGroup({ items }: { items: ReturnType<typeof modifiedBlocks> }) {
  if (!items.length) return null;
  return (
    <section className="mt-5">
      <div className="mb-2.5 flex items-center gap-2"><span className="size-2 rounded-full bg-[#c0a459]" /><h4 className="text-xs font-semibold uppercase tracking-[0.12em] text-[#59665d]">Modified text</h4><span className="text-xs text-[#9ba49d]">{items.length}</span></div>
      <div className="space-y-3">
        {items.map((item, index) => <div key={`${item.before.text}-${index}`} className="overflow-hidden rounded-lg border border-[#e7e9dd] bg-[#fdfdf9]">
          <div className="flex border-b border-[#f0ebe0] bg-[#faf9f3] px-3.5 py-2"><span className="text-[10px] font-semibold uppercase tracking-[0.1em] text-[#8b805e]">{kindLabel(item.after.kind)}</span></div>
          <div className="grid divide-y divide-[#f0f1ed] sm:grid-cols-2 sm:divide-x sm:divide-y-0">
            <div className="p-3.5"><p className="mb-1.5 text-[10px] font-semibold uppercase tracking-[0.1em] text-[#a36a60]">Before</p><p className="text-sm leading-6 text-[#5f6861]"><WordHighlightedText parts={item.wordDiff} side="before" fallback={item.before.text} /></p></div>
            <div className="p-3.5"><p className="mb-1.5 text-[10px] font-semibold uppercase tracking-[0.1em] text-[#5b805d]">After</p><p className="text-sm leading-6 text-[#394a3e]"><WordHighlightedText parts={item.wordDiff} side="after" fallback={item.after.text} /></p></div>
          </div>
        </div>)}
      </div>
    </section>
  );
}

function formatDate(value: string | undefined): string | null {
  if (!value) return null;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return null;
  return new Intl.DateTimeFormat("en", { dateStyle: "medium", timeStyle: "short" }).format(date);
}

function ChangeEventCard({
  event,
  index,
  monitorId,
  timestamp,
}: {
  event: ChangeEventResponse;
  index: number;
  monitorId: string;
  timestamp?: string;
}) {
  const report = isRecord(event.report) ? event.report : {};
  const typedChanges = event.typed_changes.filter(isRecord);
  const added = blocks(report, "added");
  const removed = blocks(report, "removed");
  const modified = modifiedBlocks(report);
  const when = formatDate(timestamp);
  const summary = typeof report.summary === "string" ? report.summary : "Page content changed";

  return (
    <Card className="border-[#e4e9e4] bg-white shadow-[0_16px_48px_-38px_rgba(20,42,35,0.25)]">
      <CardContent className="p-5 sm:p-7">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-2.5">
              <span className="grid size-8 place-items-center rounded-lg bg-[#f0f4ef] text-[#577362]"><History className="size-4" /></span>
              <h2 className="text-base font-semibold tracking-tight text-[#24342b]">Change {index}</h2>
              {when && <span className="inline-flex items-center gap-1.5 text-xs text-[#8b958e]"><CalendarClock className="size-3.5" /><time dateTime={timestamp}>{when}</time></span>}
            </div>
            <p className="mt-2 text-sm text-[#748078]">{summary}</p>
          </div>
          <ChangeFeedbackButton eventId={event.id} monitorId={monitorId} alreadyMarked={event.user_feedback === "not_relevant"} />
        </div>

        <section className="mt-6">
          <div className="mb-3 flex items-center gap-2"><Sparkles className="size-4 text-[#ab8e46]" /><h3 className="text-xs font-semibold uppercase tracking-[0.13em] text-[#69766e]">Detected changes</h3></div>
          {typedChanges.length ? <div className="grid gap-2 sm:grid-cols-2">
            {typedChanges.map((change, changeIndex) => <div key={`${String(change.type)}-${changeIndex}`} className="flex items-center gap-2.5 rounded-lg border border-[#eee8d8] bg-[#fffdf6] px-3.5 py-3"><span className="size-1.5 shrink-0 rounded-full bg-[#c0a459]" /><p className="text-sm font-medium text-[#514b38]">{typedChangeLabel(change)}</p></div>)}
          </div> : <p className="rounded-lg bg-[#f7f8f5] px-3.5 py-3 text-sm text-[#78837b]">No typed values detected in this change.</p>}
        </section>

        <div className="mt-5 border-t border-[#edf0ed] pt-1">
          <ChangeGroup title="Added on page" tone="added" items={added} />
          <ChangeGroup title="Removed from page" tone="removed" items={removed} />
          <ModifiedGroup items={modified} />
          {!added.length && !removed.length && !modified.length && <div className="mt-4 flex items-center gap-2 rounded-lg bg-[#f7f8f5] px-3.5 py-3 text-sm text-[#78837b]"><FileText className="size-4" />This event has no text diff details.</div>}
        </div>
        <VisualComparison monitorId={monitorId} checkId={event.check_id} />
      </CardContent>
    </Card>
  );
}

function ErrorState({ message }: { message: string }) {
  return <Card className="mt-8 border-[#efd9d4] bg-[#fff8f6] shadow-none"><CardContent className="flex min-h-52 flex-col items-center justify-center px-6 text-center"><p className="text-base font-semibold text-[#764c43]">Couldn't load this history</p><p className="mt-2 text-sm text-[#8b655b]">{message}</p><Link href="/dashboard" className="mt-5 text-sm font-medium text-[#42644f] hover:text-[#274633]">Return to watchlist</Link></CardContent></Card>;
}

export default async function MonitorHistoryPage({
  params,
  searchParams,
}: {
  params: Promise<{ monitorId: string }>;
  searchParams: Promise<{ page?: string }>;
}) {
  const [{ monitorId }, query] = await Promise.all([params, searchParams]);
  const requestedPage = Number.parseInt(query.page ?? "1", 10);
  const currentPage = Number.isFinite(requestedPage) && requestedPage > 0 ? requestedPage : 1;
  const token = await getSitewatchAccessToken();

  let monitor: MonitorResponse | undefined;
  let eventPage: Awaited<ReturnType<typeof listChangeEvents>> | undefined;
  let checkPage: Awaited<ReturnType<typeof listChecks>> | undefined;
  let error: string | null = null;

  if (!token) {
    error = "Your sign-in has expired. Please sign in again to view this history.";
  } else {
    try {
      [monitor, eventPage, checkPage] = await Promise.all([
        getMonitor(token, monitorId),
        listChangeEvents(token, monitorId, { limit: PAGE_SIZE, offset: (currentPage - 1) * PAGE_SIZE }),
        listChecks(token, monitorId, { limit: 100, offset: 0 }).catch(() => undefined),
      ]);
    } catch (cause) {
      error = cause instanceof SitewatchApiError ? cause.message : "Sitewatch is temporarily unavailable. Please try again.";
    }
  }

  const events = eventPage?.items ?? [];
  const total = eventPage?.total ?? 0;
  const pageCount = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const checkTimes = new Map((checkPage?.items ?? []).map((check) => [check.id, check.started_at]));
  const hostname = (() => {
    try { return monitor ? new URL(monitor.url).hostname : "Monitor"; } catch { return "Monitor"; }
  })();

  return (
    <div className="mx-auto max-w-5xl px-5 py-9 sm:px-8 sm:py-12">
      <Link href="/dashboard" className="inline-flex items-center gap-2 text-sm font-medium text-[#748079] transition-colors hover:text-[var(--primary)]"><ArrowLeft className="size-4" />Back to watchlist</Link>
      <div className="mt-7 flex flex-wrap items-end justify-between gap-5">
        <div className="min-w-0"><p className="text-sm font-medium text-[#708078]">Change history</p><h1 className="mt-1 truncate text-3xl font-semibold tracking-[-0.04em] text-[#172522] sm:text-4xl">{hostname}</h1>{monitor && <p className="mt-2 truncate text-sm text-[#849087]">{monitor.url}</p>}</div>
        {!error && <span className="inline-flex items-center gap-2 rounded-full border border-[#e2e8e2] bg-white px-3 py-1.5 text-xs font-medium text-[#738078]"><History className="size-3.5" />{total} {total === 1 ? "change" : "changes"}</span>}
      </div>

      {error ? <ErrorState message={error} /> : events.length === 0 ? (
        <Card className="mt-8 border-dashed border-[#dce3dd] bg-white/75 shadow-none"><CardContent className="flex min-h-72 flex-col items-center justify-center px-6 text-center"><span className="grid size-12 place-items-center rounded-2xl bg-[#eef3ed] text-[#385950]"><CheckCircle2 className="size-5" /></span><h2 className="mt-5 text-lg font-semibold">{(checkPage?.total ?? 0) > 0 ? "No meaningful changes yet" : "No successful checks yet"}</h2><p className="mt-2 max-w-lg text-sm leading-6 text-[#78837c]">{(checkPage?.total ?? 0) > 0 ? `Sitewatch has recorded ${checkPage?.total} check${checkPage?.total === 1 ? "" : "s"} and has not found a text change yet. For JavaScript pages, make sure browser checks are running and set a CSS selector if the changing content is outside the main page text.` : "Checks run on schedule while the Sitewatch scheduler and matching HTTP or browser worker are running. Use Check now on the watchlist to start one immediately."}</p><div className="mt-5 flex flex-wrap justify-center gap-4"><Link href={`/monitors/${monitorId}/edit`} className="inline-flex items-center gap-2 text-sm font-medium text-[#42644f] hover:text-[#274633]">Review monitor settings<ArrowRight className="size-4" /></Link><Link href={`/monitors/${monitorId}/masks`} className="inline-flex items-center gap-2 text-sm font-medium text-[#42644f] hover:text-[#274633]">View snapshot and masks<ArrowRight className="size-4" /></Link><Link href="/dashboard" className="inline-flex items-center gap-2 text-sm font-medium text-[#42644f] hover:text-[#274633]">Back to watchlist<ArrowRight className="size-4" /></Link></div></CardContent></Card>
      ) : (
        <>
          <div className="mb-4 mt-8 flex items-center gap-2 text-xs text-[#879188]"><Clock3 className="size-3.5" />Newest changes first. Unchanged text inside edited blocks is collapsed; expand an ellipsis to reveal it.</div>
          <div className="space-y-5">{events.map((event, index) => <ChangeEventCard key={event.id} event={event} index={(currentPage - 1) * PAGE_SIZE + index + 1} monitorId={monitorId} timestamp={checkTimes.get(event.check_id)} />)}</div>
          {pageCount > 1 && <nav aria-label="Change history pages" className="mt-6 flex items-center justify-between rounded-xl border border-[#e5eae5] bg-white px-4 py-3"><span className="text-xs text-[#808b83]">Page {currentPage} of {pageCount}</span><div className="flex gap-2">{currentPage > 1 && <Link href={`/monitors/${monitorId}/history?page=${currentPage - 1}`} className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-[#e0e6e0] px-3 text-xs font-medium text-[#56645b] hover:bg-[#f6f8f5]"><ArrowDown className="size-3.5 rotate-90" />Previous</Link>}{currentPage < pageCount && <Link href={`/monitors/${monitorId}/history?page=${currentPage + 1}`} className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-[#e0e6e0] px-3 text-xs font-medium text-[#56645b] hover:bg-[#f6f8f5]">Next<ArrowUp className="size-3.5 rotate-90" /></Link>}</div></nav>}
        </>
      )}
    </div>
  );
}
