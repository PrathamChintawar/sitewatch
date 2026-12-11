"use client";

import Link from "next/link";
import { useActionState, useState } from "react";
import { AlertCircle, ArrowLeft, Check, Code2, Globe2 } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import type { MonitorResponse } from "@/lib/api/client";
import { editMonitorAction } from "./actions";

const frequencies = [
  { label: "Every minute", seconds: 60 }, { label: "Every 5 minutes", seconds: 300 },
  { label: "Every 15 minutes", seconds: 900 }, { label: "Every 30 minutes", seconds: 1800 },
  { label: "Every hour", seconds: 3600 }, { label: "Every 6 hours", seconds: 21600 },
  { label: "Every 12 hours", seconds: 43200 }, { label: "Every day", seconds: 86400 },
];

export function EditMonitorForm({ monitor }: { monitor: MonitorResponse }) {
  const action = editMonitorAction.bind(null, monitor.id);
  const [state, formAction, pending] = useActionState(action, null);
  const [validationError, setValidationError] = useState<string | null>(null);

  return <form action={formAction} onSubmit={(event) => {
    setValidationError(null);
    const data = new FormData(event.currentTarget);
    const rawUrl = data.get("url");
    if (typeof rawUrl !== "string" || !rawUrl.trim()) { event.preventDefault(); setValidationError("Enter the page URL."); return; }
    try {
      const url = new URL(rawUrl.trim());
      if (!["http:", "https:"].includes(url.protocol) || url.username || url.password) throw new Error();
    } catch { event.preventDefault(); setValidationError("Enter a complete public HTTP or HTTPS URL."); return; }
    const selector = data.get("css_selector");
    if (typeof selector === "string" && selector.trim()) {
      try { document.querySelector(selector.trim()); } catch { event.preventDefault(); setValidationError("Check the CSS selector syntax."); }
    }
  }} className="mt-8 space-y-5">
    <Card className="border-[#e4e9e4] bg-white shadow-[0_18px_60px_-42px_rgba(20,42,35,0.2)]"><CardContent className="p-5 sm:p-7">
      <div className="flex items-start gap-3.5"><span className="grid size-10 shrink-0 place-items-center rounded-xl bg-[#eff4ed] text-[#466552]"><Globe2 className="size-5" /></span><div><h2 className="font-semibold tracking-tight">Page details</h2><p className="mt-1 text-sm text-[#7a857d]">Change what Sitewatch checks and how often.</p></div></div>
      <div className="mt-6 grid gap-5 sm:grid-cols-[1fr_220px]"><label className="block text-sm font-medium text-[#536259]">Page URL<input name="url" type="url" defaultValue={monitor.url} required className="mt-2 h-11 w-full rounded-lg border border-[#dfe5df] bg-white px-3.5 text-sm outline-none focus:border-[var(--ring)] focus:ring-2 focus:ring-[#e0eadf]" /></label>
        <label className="block text-sm font-medium text-[#536259]">Check frequency<select name="frequency_seconds" defaultValue={monitor.frequency_seconds} className="mt-2 h-11 w-full rounded-lg border border-[#dfe5df] bg-white px-3 text-sm outline-none focus:border-[var(--ring)]">{frequencies.map((frequency) => <option key={frequency.seconds} value={frequency.seconds}>{frequency.label}</option>)}{!frequencies.some((frequency) => frequency.seconds === monitor.frequency_seconds) && <option value={monitor.frequency_seconds}>Current setting</option>}</select></label>
      </div>
      <label className="mt-5 block text-sm font-medium text-[#536259]">CSS selector <span className="font-normal text-[#929c94]">(optional)</span><input name="css_selector" defaultValue={monitor.css_selector ?? ""} placeholder="main article, #price" className="mt-2 h-11 w-full rounded-lg border border-[#dfe5df] bg-white px-3.5 font-mono text-sm outline-none focus:border-[var(--ring)] focus:ring-2 focus:ring-[#e0eadf]" /><span className="mt-1.5 block text-xs font-normal text-[#8b968e]">Leave blank to watch the main page content.</span></label>
    </CardContent></Card>
    <Card className="border-[#e4e9e4] bg-white shadow-[0_18px_60px_-42px_rgba(20,42,35,0.2)]"><CardContent className="flex items-center gap-3 p-5 sm:p-6"><span className="grid size-10 shrink-0 place-items-center rounded-xl bg-[#f0f2f7] text-[#596b8a]"><Code2 className="size-5" /></span><label className="flex flex-1 cursor-pointer items-center gap-3"><span><span className="block text-sm font-semibold">Use JavaScript</span><span className="mt-1 block text-xs leading-5 text-[#87918a]">Turn this on for pages that need a browser to render their content.</span></span><input name="use_js" type="checkbox" defaultChecked={monitor.use_js} className="ml-auto size-4 shrink-0 accent-[#244a3c]" /></label></CardContent></Card>
    {(validationError || state?.error) && <div role="alert" className="flex items-start gap-2.5 rounded-xl border border-[#efdad5] bg-[#fff8f6] px-4 py-3.5 text-sm leading-5 text-[#9d4c3b]"><AlertCircle className="mt-0.5 size-4 shrink-0" />{validationError ?? state?.error}</div>}
    <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-[#e4e9e4] bg-white p-4 sm:px-5"><p className="flex items-center gap-2 text-xs text-[#7d8980]"><Check className="size-4 text-[#66846b]" />Changes apply to future checks.</p><div className="flex w-full flex-col-reverse gap-2 sm:w-auto sm:flex-row"><Link href="/dashboard" className="inline-flex h-10 items-center justify-center gap-2 rounded-lg px-4 text-sm text-[#69766d] hover:bg-[#f5f7f4]"><ArrowLeft className="size-4" />Cancel</Link><button type="submit" disabled={pending} className="h-11 rounded-lg bg-[var(--primary)] px-5 text-sm font-medium text-[var(--primary-foreground)] transition hover:opacity-90 disabled:opacity-60">{pending ? "Savingâ€¦" : "Save changes"}</button></div></div>
  </form>;
}
