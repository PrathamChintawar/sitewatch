"use client";

import { useActionState, useMemo, useRef, useState, useTransition } from "react";
import { AlertCircle, Camera, Check, ChevronDown, Clock3, Globe2, LoaderCircle, Plus, ScanEye, Sparkles, Trash2 } from "lucide-react";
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

function newTrigger(id: string): TriggerDraft {
  return { id, type: "keyword_appears", keyword: "", pattern: "", operator: "<", threshold: "", valueType: "price", currency: "USD" };
}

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
      <Card className="border-[#e4e9e4] bg-white shadow-[0_18px_60px_-42px_rgba(20,42,35,0.2)]">
        <CardContent className="p-5 sm:p-7">
          <div className="flex items-start gap-3.5">
            <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-[#edf3fc] text-[#49658c]"><Globe2 className="size-5" /></span>
            <div><h2 className="font-semibold tracking-tight">Page details</h2><p className="mt-1 text-sm text-[#7a857d]">Start with the web address you want us to check.</p></div>
          </div>
          <div className="mt-6 grid gap-5 sm:grid-cols-[1fr_220px]">
            <label className="block text-sm font-medium text-[#46534c]">Page URL<span className="ml-1 text-[#ba614d]">*</span>
              <input name="url" type="url" required placeholder="https://example.com/product" autoComplete="url" onChange={invalidatePreview} className="mt-2 h-12 w-full rounded-xl border border-[#dfe5df] bg-[#fbfcfa] px-4 text-sm text-[#1c2b25] outline-none transition focus:border-[var(--ring)] focus:ring-4 focus:ring-[#e9f1e8]" />
              <span className="mt-1.5 block text-xs font-normal text-[#939d96]">Paste a full URL starting with http:// or https://</span>
            </label>
            <label className="block text-sm font-medium text-[#46534c]">Check frequency
              <span className="relative mt-2 block">
                <Clock3 className="pointer-events-none absolute left-3.5 top-1/2 size-4 -translate-y-1/2 text-[#718078]" />
                <select name="frequency_seconds" defaultValue="3600" className="h-12 w-full appearance-none rounded-xl border border-[#dfe5df] bg-[#fbfcfa] pl-10 pr-10 text-sm text-[#1c2b25] outline-none transition focus:border-[var(--ring)] focus:ring-4 focus:ring-[#e9f1e8]">
                  {frequencies.map((frequency) => <option key={frequency.seconds} value={frequency.seconds}>{frequency.label}</option>)}
                </select>
                <ChevronDown className="pointer-events-none absolute right-3.5 top-1/2 size-4 -translate-y-1/2 text-[#88938b]" />
              </span>
              <span className="mt-1.5 block text-xs font-normal text-[#939d96]">You can change this later.</span>
            </label>
          </div>

          <div className="mt-6 border-t border-[#edf0ed] pt-5">
            <label className="block text-sm font-medium text-[#46534c]">Focus on part of the page <span className="font-normal text-[#9aa39c]">(optional)</span>
              <input name="css_selector" type="text" placeholder="main .price, #availability" spellCheck={false} className="mt-2 h-11 w-full rounded-xl border border-[#dfe5df] bg-[#fbfcfa] px-4 font-mono text-sm text-[#1c2b25] outline-none transition placeholder:font-sans placeholder:text-[#a0a9a2] focus:border-[var(--ring)] focus:ring-4 focus:ring-[#e9f1e8]" />
              <span className="mt-1.5 block text-xs font-normal text-[#939d96]">Add a CSS selector to watch just one section. Leave blank to watch the full page.</span>
            </label>
          </div>
        </CardContent>
      </Card>

      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_390px]">
      <Card className="overflow-hidden border-[#dfe5df] bg-white shadow-[0_18px_60px_-42px_rgba(20,42,35,0.2)]">
        <CardContent className="p-0">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#e7ebe7] bg-[#f8faf8] px-5 py-4 sm:px-6">
            <div className="flex min-w-0 items-center gap-3"><span className="grid size-9 shrink-0 place-items-center rounded-full bg-[#edf3fc] text-[#49658c]"><Globe2 className="size-4" /></span><div className="min-w-0"><p className="truncate text-sm font-semibold">{preview?.finalUrl ? new URL(preview.finalUrl).host : "Page preview"}</p><p className="truncate text-xs text-[#849087]">{preview?.finalUrl ?? "Take a snapshot to preview the page"}</p></div></div>
            <Button type="button" variant="outline" disabled={previewPending} onClick={takeSnapshot} className="h-9 shrink-0 rounded-lg border-[#dfe5df] text-xs">{previewPending ? <LoaderCircle className="size-4 animate-spin" /> : <Camera className="size-4" />}{previewPending ? "Capturing..." : preview ? "Retake snapshot" : "Take snapshot"}</Button>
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
              <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-[#f2f1e9] text-[#8a7443]"><Sparkles className="size-5" /></span>
              <div><h2 className="font-semibold tracking-tight">Trigger rules <span className="font-normal text-[#9aa39c]">(optional)</span></h2><p className="mt-1 max-w-lg text-sm leading-5 text-[#7a857d]">Get notified when a keyword appears or disappears, a pattern matches, or a number crosses a threshold.</p></div>
            </div>
              <Button type="button" variant="outline" className="h-9 rounded-lg border-[#dfe5df] text-xs" onClick={() => { setTriggers((current) => [...current, newTrigger(crypto.randomUUID())]); setValidationError(null); }}><Plus className="size-3.5" />Add rule</Button>
          </div>

          {triggers.length === 0 ? (
            <div className="mt-6 flex items-center gap-3 rounded-xl border border-dashed border-[#dfe5df] bg-[#fbfcfa] px-4 py-4 text-sm text-[#849087]"><span className="grid size-8 place-items-center rounded-lg bg-white text-[#607da7]"><Sparkles className="size-4" /></span>No rules yet. Sitewatch will still track page changes.</div>
          ) : (
            <div className="mt-6 space-y-3">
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
        </CardContent>
      </Card>
      </div>

      <input type="hidden" name="trigger_rules" value={triggerPayload} />
      {(error || state?.partial) && <div role="alert" className={`flex items-start gap-2.5 rounded-xl border px-4 py-3.5 text-sm leading-5 ${state?.partial ? "border-[#eadcc3] bg-[#fffaf1] text-[#78613e]" : "border-[#efdad5] bg-[#fff8f6] text-[#9d4c3b]"}`}><AlertCircle className="mt-0.5 size-4 shrink-0" /><p>{error ?? state?.partial}</p></div>}
      {state?.partial ? (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#e4e9e4] bg-white p-4"><p className="text-sm text-[#637168]">Your monitor is saved. You can continue to your watchlist.</p><Link href="/dashboard" className="inline-flex h-10 items-center justify-center rounded-lg bg-[var(--primary)] px-4 text-sm font-medium text-[var(--primary-foreground)] shadow-sm transition hover:opacity-90">Go to watchlist</Link></div>
      ) : (
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-[#e4e9e4] bg-white p-4 sm:px-5">
          <p className="flex items-center gap-2 text-xs text-[#7d8980]"><Check className="size-4 text-[#607da7]" />You can pause or edit monitors later.</p>
          <div className="flex w-full flex-col-reverse gap-2 sm:w-auto sm:flex-row"><Button type="button" variant="ghost" className="text-[#69766d]" onClick={() => router.push("/dashboard")}>Cancel</Button><Button type="submit" disabled={pending} className="h-11 bg-[var(--primary)] px-5 text-[var(--primary-foreground)] hover:opacity-90 disabled:opacity-80">{pending ? "Starting monitor..." : "Start monitoring"}{pending ? <LoaderCircle className="size-4 animate-spin" /> : <Plus className="size-4" />}</Button></div>
        </div>
      )}
    </form>
  );
}
