"use client";

import { useActionState, useMemo, useRef, useState, useTransition } from "react";
import { Activity, AlertCircle, Camera, ChevronDown, Clock3, Code2, EyeOff, Globe2, LoaderCircle, Plus, ScanEye, Search, Sparkles, Trash2, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import type { components } from "@/lib/api/schema";
import { captureMonitorPreviewAction, createMonitorAction, type AddMonitorState, type MonitorPreviewState } from "./actions";

type TriggerConfig = components["schemas"]["TriggerConfig"];
type TriggerType = TriggerConfig["type"];
type TriggerDraft = {
  id: string;
  type: TriggerType;
  keyword: string;
  pattern: string;
  operator: "<" | ">";
  threshold: string;
  valueType: "price" | "number";
  currency: string;
};

const frequencies = [
  { label: "Every minute", seconds: 60 },
  { label: "Every 5 minutes", seconds: 300 },
  { label: "Every 15 minutes", seconds: 900 },
  { label: "Every 30 minutes", seconds: 1800 },
  { label: "Every hour", seconds: 3600 },
  { label: "Every 6 hours", seconds: 21600 },
  { label: "Every 12 hours", seconds: 43200 },
  { label: "Every day", seconds: 86400 },
];

function newTrigger(id: string, type: TriggerType = "keyword_appears"): TriggerDraft {
  return { id, type, keyword: "", pattern: "", operator: "<", threshold: "", valueType: "price", currency: "USD" };
}

const triggerSuggestions: { label: string; type: TriggerType; icon: LucideIcon; tone: string }[] = [
  { label: "A keyword appears", type: "keyword_appears", icon: Search, tone: "blue" },
  { label: "A keyword disappears", type: "keyword_disappears", icon: EyeOff, tone: "violet" },
  { label: "Text matches a pattern", type: "regex_match", icon: Code2, tone: "amber" },
  { label: "A number crosses a threshold", type: "numeric_threshold", icon: Activity, tone: "teal" },
];

const suggestionTone: Record<string, string> = {
  blue: "border-[#d8e4f5] hover:border-[#9bb5db] dark:border-[#334968] dark:hover:border-[#5879a9]",
  violet: "border-[#e3dcf2] hover:border-[#b4a2d7] dark:border-[#443858] dark:hover:border-[#705d92]",
  amber: "border-[#eee3cd] hover:border-[#d2b678] dark:border-[#50432b] dark:hover:border-[#846d3e]",
  teal: "border-[#d5e7e4] hover:border-[#91bdb5] dark:border-[#304c4b] dark:hover:border-[#527c77]",
};

const suggestionIconTone: Record<string, string> = {
  blue: "bg-[#edf3fc] text-[#5579ad] dark:bg-[#24344c] dark:text-[#a9c5f2]",
  violet: "bg-[#f2eef9] text-[#8068a8] dark:bg-[#30283e] dark:text-[#c5b2ec]",
  amber: "bg-[#f7f1e5] text-[#92743b] dark:bg-[#3b3324] dark:text-[#e1c584]",
  teal: "bg-[#eaf3f1] text-[#4e7c73] dark:bg-[#213735] dark:text-[#9ac9bd]",
};

function toRule(draft: TriggerDraft) {
  const config: TriggerConfig = draft.type === "keyword_appears" || draft.type === "keyword_disappears"
    ? { type: draft.type, keyword: draft.keyword.trim() }
    : draft.type === "regex_match"
      ? { type: draft.type, pattern: draft.pattern }
      : {
          type: draft.type,
          operator: draft.operator,
          threshold: Number(draft.threshold),
          value_type: draft.valueType,
          ...(draft.valueType === "price" ? { currency: draft.currency.trim().toUpperCase() } : {}),
        };
  return { type: "trigger" as const, config };
}

function validateForm(form: HTMLFormElement, triggers: TriggerDraft[]): string | null {
  const data = new FormData(form);
  const rawUrl = data.get("url");
  if (typeof rawUrl !== "string" || !rawUrl.trim()) return "Enter the page URL you want to monitor.";
  let url: URL;
  try {
    url = new URL(rawUrl.trim());
  } catch {
    return "Enter a complete URL, including https:// or http://.";
  }
  if (!["http:", "https:"].includes(url.protocol) || url.username || url.password) return "Use a public HTTP or HTTPS URL without embedded credentials.";

  const selector = data.get("css_selector");
  if (typeof selector === "string" && selector.trim()) {
    try {
      document.querySelector(selector.trim());
    } catch {
      return "Check the CSS selector syntax.";
    }
  }

  for (const [index, trigger] of triggers.entries()) {
    if (trigger.type === "keyword_appears" || trigger.type === "keyword_disappears") {
      if (!trigger.keyword.trim()) return `Enter a keyword for trigger ${index + 1}.`;
    } else if (trigger.type === "regex_match") {
      if (!trigger.pattern) return `Enter a regular expression for trigger ${index + 1}.`;
      try {
        new RegExp(trigger.pattern);
      } catch {
        return `Check the regular expression in trigger ${index + 1}.`;
      }
    } else {
      if (trigger.threshold.trim() === "" || !Number.isFinite(Number(trigger.threshold))) return `Enter a valid number for trigger ${index + 1}.`;
      if (trigger.valueType === "price" && !/^[A-Za-z]{3}$/.test(trigger.currency.trim())) return `Use a three-letter currency code for trigger ${index + 1}.`;
    }
  }
  return null;
}

export function AddMonitorForm() {
  const router = useRouter();
  const [state, action, pending] = useActionState<AddMonitorState, FormData>(createMonitorAction, null);
  const [triggers, setTriggers] = useState<TriggerDraft[]>([]);
  const [validationError, setValidationError] = useState<string | null>(null);
  const [preview, setPreview] = useState<MonitorPreviewState | null>(null);
  const [previewPending, startPreviewTransition] = useTransition();
  const formRef = useRef<HTMLFormElement>(null);
  const previewRequestId = useRef(0);
  const triggerPayload = useMemo(() => JSON.stringify(triggers.map(toRule)), [triggers]);
  const error = validationError ?? state?.error;

  function updateTrigger(id: string, changes: Partial<TriggerDraft>) {
    setTriggers((current) => current.map((trigger) => trigger.id === id ? { ...trigger, ...changes } : trigger));
    setValidationError(null);
  }

  function takeSnapshot() {
    const form = formRef.current;
    if (!form) return;
    const data = new FormData(form);
    const url = data.get("url");
    if (typeof url !== "string" || !url.trim()) {
      setPreview({ error: "Enter a page URL before taking a snapshot." });
      return;
    }
    const requestId = ++previewRequestId.current;
    setPreview(null);
    startPreviewTransition(async () => {
      const result = await captureMonitorPreviewAction({ url: url.trim() });
      if (previewRequestId.current === requestId) setPreview(result);
    });
  }

  function invalidatePreview() {
    previewRequestId.current += 1;
    setPreview(null);
  }

  return (
    <form ref={formRef} action={action} onSubmit={(event) => {
      if (!preview?.imageDataUrl) {
        event.preventDefault();
        setValidationError("Take a snapshot of the page before creating this monitor.");
        return;
      }
      const message = validateForm(event.currentTarget, triggers);
      if (message) {
        event.preventDefault();
        setValidationError(message);
      } else {
        setValidationError(null);
      }
    }} className="mt-8 space-y-5">
      <Card className="border-[var(--line)] bg-card text-card-foreground shadow-[0_18px_60px_-42px_rgba(20,42,35,0.2)]">
        <CardContent className="p-5 sm:p-6">
          <div className="flex items-start gap-3.5">
            <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-[#edf3fc] text-[#49658c]"><Globe2 className="size-5" /></span>
            <div><h2 className="font-semibold tracking-tight">Page details</h2><p className="mt-1 text-sm text-[#7a857d]">Start with the web address you want us to check.</p></div>
          </div>
          <div className="mt-6">
            <label className="block text-sm font-medium text-[#46534c]">Page URL<span className="ml-1 text-[#ba614d]">*</span>
              <input name="url" type="url" required placeholder="https://example.com/product" autoComplete="url" onChange={invalidatePreview} className="mt-2 h-12 w-full rounded-xl border border-[#dfe5df] bg-[#fbfcfa] px-4 text-sm text-[#1c2b25] outline-none transition focus:border-[var(--ring)] focus:ring-4 focus:ring-[#e9f1e8]" />
              <span className="mt-1.5 block text-xs font-normal text-[#939d96]">Paste a full URL starting with http:// or https://</span>
            </label>
          </div>
        </CardContent>
      </Card>

      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_390px]">
      <Card className="overflow-hidden border-[#dfe5df] bg-white shadow-[0_18px_60px_-42px_rgba(20,42,35,0.2)]">
        <CardContent className="p-0">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#e7ebe7] bg-[#f8faf8] px-5 py-4 sm:px-6">
            <div className="flex min-w-0 items-center gap-3"><span className="grid size-9 shrink-0 place-items-center rounded-full bg-[#edf3fc] text-[#49658c]"><Globe2 className="size-4" /></span><div className="min-w-0"><p className="truncate text-sm font-semibold">{preview?.finalUrl ? new URL(preview.finalUrl).host : "Page preview"}</p><p className="truncate text-xs text-[#849087]">{preview?.finalUrl ?? "Take a snapshot to preview the page"}</p></div></div>
            <Button type="button" variant="outline" disabled={previewPending} onClick={takeSnapshot} className="h-9 shrink-0 rounded-lg border-[var(--snapshot-button-border)] bg-[var(--snapshot-button-bg)] text-sm font-semibold text-[var(--snapshot-button-ink)] hover:bg-[var(--snapshot-button-hover)] hover:text-[var(--snapshot-button-ink)]">{previewPending ? <LoaderCircle className="size-4" /> : <Camera className="size-4" />}{previewPending ? "Capturing..." : preview ? "Retake snapshot" : "Take snapshot"}</Button>
          </div>
          <div className="flex min-h-[420px] items-center justify-center bg-[#f4f7fa] p-3 sm:min-h-[600px] sm:p-5">
            {preview?.imageDataUrl ? <img src={preview.imageDataUrl} alt={`Snapshot preview of ${preview.finalUrl ?? "the page"}`} className="max-h-[720px] w-full rounded-lg border border-[#e0e6ed] bg-white object-contain object-top shadow-sm" /> : previewPending ? <div className="flex flex-col items-center gap-3 text-sm text-[#728096]"><LoaderCircle className="size-6 animate-spin text-[#6389c5]" />Loading page snapshot…</div> : <div className="mx-auto max-w-sm text-center"><ScanEye className="mx-auto size-8 text-[#8b9bb2]" /><p className="mt-3 font-medium text-[#354b68]">Preview your page before monitoring</p><p className="mt-1 text-sm leading-6 text-[#7c899b]">Enter a URL, then take a snapshot to see what Sitewatch will check.</p></div>}
          </div>
          {preview?.error && <p role="alert" className="border-t border-[#efdad5] bg-[#fff8f6] px-5 py-3 text-sm text-[#9d4c3b]">{preview.error}</p>}
          {preview?.imageDataUrl && <p className="border-t border-[#e7ebe7] px-5 py-3 text-xs text-[#7d8980]">This is a preview capture. Sitewatch saves the monitor’s baseline after its first successful check{preview.status ? ` (page returned ${preview.status})` : ""}.</p>}
        </CardContent>
      </Card>

      <Card className="border-[#e4e9e4] bg-white shadow-[0_18px_60px_-42px_rgba(20,42,35,0.2)]">
        <CardContent className="p-5 sm:p-7">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="flex items-start gap-3.5">
              <span className="grid size-10 shrink-0 place-items-center rounded-xl border border-[var(--line)] bg-[var(--accent)] text-[var(--accent-foreground)]"><Sparkles className="size-5" /></span>
              <div><h2 className="font-semibold tracking-tight text-[var(--foreground)]">Alert me when <span className="font-normal text-[var(--muted)]">(optional)</span></h2><p className="mt-1 max-w-lg text-sm leading-5 text-[var(--muted)]">Choose a specific condition, or leave this empty to track all page changes.</p></div>
            </div>
          </div>

          <label className="mt-5 block text-xs font-medium text-[var(--muted)]">Check frequency
            <span className="relative mt-1.5 block">
              <Clock3 className="pointer-events-none absolute left-3.5 top-1/2 size-4 -translate-y-1/2 text-[var(--muted)]" />
              <select name="frequency_seconds" defaultValue="3600" className="h-11 w-full appearance-none rounded-lg border border-[var(--line)] bg-[var(--background)] pl-10 pr-10 text-sm text-[var(--foreground)] outline-none focus:border-[var(--ring)]">
                {frequencies.map((frequency) => <option key={frequency.seconds} value={frequency.seconds}>{frequency.label}</option>)}
              </select>
              <ChevronDown className="pointer-events-none absolute right-3.5 top-1/2 size-4 -translate-y-1/2 text-[var(--muted)]" />
            </span>
            <span className="mt-1 block font-normal text-[var(--muted)]">You can change this later.</span>
          </label>

          {triggers.length === 0 ? (
            <div className="mt-5 rounded-xl border border-dashed border-[var(--line)] bg-[var(--accent)] px-4 py-3.5 text-sm leading-5 text-[var(--muted)]">Sitewatch will track all page changes. Add a condition to narrow the alerts.</div>
          ) : (
            <div className="mt-5 space-y-3">
              {triggers.map((trigger, index) => <div key={trigger.id} className="rounded-xl border border-[#e5eae5] bg-[#fcfdfb] p-4">
                <div className="mb-4 flex items-center justify-between"><p className="text-xs font-semibold uppercase tracking-[0.12em] text-[#8b958d]">Rule {index + 1}</p><button type="button" aria-label={`Remove rule ${index + 1}`} onClick={() => setTriggers((current) => current.filter((item) => item.id !== trigger.id))} className="grid size-8 place-items-center rounded-lg text-[var(--danger-ink)] transition hover:bg-[var(--danger-soft)] hover:text-[var(--danger-ink)]"><Trash2 className="size-4" /></button></div>
                <select aria-label={`Trigger type ${index + 1}`} value={trigger.type} onChange={(event) => updateTrigger(trigger.id, { type: event.target.value as TriggerType })} className="h-10 w-full rounded-lg border border-[#dfe5df] bg-white px-3 text-sm text-[#35453d] outline-none focus:border-[var(--ring)] sm:max-w-xs">
                  <option value="keyword_appears">Keyword appears</option><option value="keyword_disappears">Keyword disappears</option><option value="regex_match">Text matches a pattern</option><option value="numeric_threshold">Number crosses a threshold</option>
                </select>
                {(trigger.type === "keyword_appears" || trigger.type === "keyword_disappears") && <label className="mt-3 block text-xs font-medium text-[#69766d]">Keyword<input aria-label={`Keyword for rule ${index + 1}`} value={trigger.keyword} onChange={(event) => updateTrigger(trigger.id, { keyword: event.target.value })} placeholder="e.g. sold out" className="mt-1.5 h-10 w-full rounded-lg border border-[#dfe5df] bg-white px-3 text-sm outline-none focus:border-[var(--ring)] sm:max-w-lg" /></label>}
                {trigger.type === "regex_match" && <label className="mt-3 block text-xs font-medium text-[#69766d]">Regular expression<input aria-label={`Pattern for rule ${index + 1}`} value={trigger.pattern} onChange={(event) => updateTrigger(trigger.id, { pattern: event.target.value })} placeholder="e.g. Limited stock" spellCheck={false} className="mt-1.5 h-10 w-full rounded-lg border border-[#dfe5df] bg-white px-3 font-mono text-sm outline-none focus:border-[var(--ring)]" /><span className="mt-1 block font-normal text-[#939d96]">Matches text added or removed in the page.</span></label>}
                {trigger.type === "numeric_threshold" && <div className="mt-3 grid grid-cols-2 gap-3">
                  <label className="text-xs font-medium text-[#69766d]">Value<select value={trigger.valueType} onChange={(event) => updateTrigger(trigger.id, { valueType: event.target.value as TriggerDraft["valueType"] })} className="mt-1.5 h-10 w-full rounded-lg border border-[#dfe5df] bg-white px-3 text-sm outline-none focus:border-[var(--ring)]"><option value="price">Price</option><option value="number">Number</option></select></label>
                  <label className="text-xs font-medium text-[#69766d]">Compare<select aria-label={`Threshold direction ${index + 1}`} value={trigger.operator} onChange={(event) => updateTrigger(trigger.id, { operator: event.target.value as "<" | ">" })} className="mt-1.5 h-10 w-full rounded-lg border border-[#dfe5df] bg-white px-3 text-sm outline-none focus:border-[var(--ring)]"><option value="<">Less than</option><option value=">">Greater than</option></select></label>
                  <label className="text-xs font-medium text-[#69766d]">Threshold<input type="number" step="any" value={trigger.threshold} onChange={(event) => updateTrigger(trigger.id, { threshold: event.target.value })} placeholder="100" className="mt-1.5 h-10 w-full rounded-lg border border-[#dfe5df] bg-white px-3 text-sm outline-none focus:border-[var(--ring)]" /></label>
                  {trigger.valueType === "price" && <label className="text-xs font-medium text-[#69766d]">Currency<input value={trigger.currency} onChange={(event) => updateTrigger(trigger.id, { currency: event.target.value.toUpperCase().slice(0, 3) })} placeholder="USD" maxLength={3} className="mt-1.5 h-10 w-full rounded-lg border border-[#dfe5df] bg-white px-3 text-sm uppercase outline-none focus:border-[var(--ring)]" /></label>}
                </div>}
              </div>)}
            </div>
          )}

          <div className="mt-5">
            <p className="mb-2.5 text-xs font-medium text-[var(--muted)]">Suggestions</p>
            <div className="grid grid-cols-2 gap-2">
              {triggerSuggestions.map(({ label, type, icon: Icon, tone }) => <button key={type} type="button" onClick={() => { setTriggers((current) => [...current, newTrigger(crypto.randomUUID(), type)]); setValidationError(null); }} className={`flex min-h-11 items-center gap-2 rounded-lg border bg-[var(--card)] px-3 py-2 text-left text-xs leading-4 text-[var(--foreground)] transition hover:bg-[var(--accent)] ${suggestionTone[tone]}`}><span className={`grid size-7 shrink-0 place-items-center rounded-md ${suggestionIconTone[tone]}`}><Icon className="size-4" /></span>{label}</button>)}
            </div>
          </div>

          <details className="mt-5 border-t border-[var(--line)] pt-4">
            <summary className="cursor-pointer text-sm font-medium text-[var(--foreground)]">More settings</summary>
            <label className="mt-4 block text-sm font-medium text-[#46534c]">Focus on part of the page <span className="font-normal text-[#9aa39c]">(optional)</span>
              <input name="css_selector" type="text" placeholder="main .price, #availability" spellCheck={false} className="mt-2 h-11 w-full rounded-xl border border-[#dfe5df] bg-[#fbfcfa] px-4 font-mono text-sm text-[#1c2b25] outline-none transition placeholder:font-sans placeholder:text-[#a0a9a2] focus:border-[var(--ring)] focus:ring-4 focus:ring-[#e9f1e8]" />
              <span className="mt-1.5 block text-xs font-normal text-[#939d96]">Add a CSS selector to watch just one section. Leave blank to watch the full page.</span>
            </label>
          </details>

          {(error || state?.partial) && <div role="alert" className={`mt-5 flex items-start gap-2.5 rounded-xl border px-4 py-3.5 text-sm leading-5 ${state?.partial ? "border-[#eadcc3] bg-[#fffaf1] text-[#78613e]" : "border-[#efdad5] bg-[#fff8f6] text-[#9d4c3b]"}`}><AlertCircle className="mt-0.5 size-4 shrink-0" /><p>{error ?? state?.partial}</p></div>}
          {state?.partial ? (
            <div className="mt-5 rounded-xl border border-[#e4e9e4] bg-white p-4"><p className="text-sm text-[#637168]">Your monitor is saved. You can continue to your watchlist.</p><Link href="/dashboard" className="mt-3 inline-flex h-10 items-center justify-center rounded-lg bg-[var(--primary)] px-4 text-sm font-medium text-[var(--primary-foreground)] shadow-sm transition hover:opacity-90">Go to watchlist</Link></div>
          ) : (
            <div className="mt-6 flex flex-col gap-2 border-t border-[var(--line)] pt-5">
              <Button type="submit" disabled={pending} className="h-11 w-full bg-[var(--primary)] px-5 text-[var(--primary-foreground)] hover:opacity-90 disabled:opacity-80">{pending ? "Starting monitor..." : "Start monitoring"}{pending ? <LoaderCircle className="size-4 animate-spin" /> : <Plus className="size-4" />}</Button>
              <Button type="button" variant="ghost" className="h-10 text-[#69766d]" onClick={() => router.push("/dashboard")}>Cancel</Button>
              {/* <p className="text-center text-xs text-[#7d8980]">You can pause or edit monitors later.</p> */}
            </div>
          )}
        </CardContent>
      </Card>
      </div>

      <input type="hidden" name="trigger_rules" value={triggerPayload} />
    </form>
  );
}
