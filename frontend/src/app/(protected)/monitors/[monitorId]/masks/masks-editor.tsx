"use client";

import { useActionState, useState, useTransition } from "react";
import { Eye, EyeOff, Plus, Trash2 } from "lucide-react";
import { addMaskAction, deleteMaskAction, toggleMaskAction, type MaskActionState } from "./actions";
import type { MaskResponse, ScreenshotMetadata } from "@/lib/api/client";

function AddMaskForm({ monitorId }: { monitorId: string }) {
  const action = addMaskAction.bind(null, monitorId);
  const [state, formAction, pending] = useActionState<MaskActionState, FormData>(action, null);
  const [selectorError, setSelectorError] = useState<string | null>(null);

  return (
    <form action={formAction} onSubmit={(event) => {
      setSelectorError(null);
      const selector = new FormData(event.currentTarget).get("selector");
      if (typeof selector !== "string" || !selector.trim()) return;
      try { document.querySelector(selector); } catch { event.preventDefault(); setSelectorError("Enter a valid CSS selector."); }
    }} className="mt-5 grid gap-3 sm:grid-cols-[1fr_1fr_auto]">
      <label className="text-xs font-medium text-[#607067]">CSS selector
        <input name="selector" placeholder=".price, #stock-status" maxLength={2000} required className="mt-1.5 h-10 w-full rounded-lg border border-[#dfe6df] bg-white px-3 font-mono text-xs text-[#24372e] outline-none focus:border-[#78927e] focus:ring-2 focus:ring-[#dce8d9]" />
      </label>
      <label className="text-xs font-medium text-[#607067]">Reason
        <input name="reason" placeholder="Changes often but aren't meaningful" maxLength={500} required className="mt-1.5 h-10 w-full rounded-lg border border-[#dfe6df] bg-white px-3 text-sm text-[#24372e] outline-none focus:border-[#78927e] focus:ring-2 focus:ring-[#dce8d9]" />
      </label>
      <button disabled={pending} className="mt-auto inline-flex h-10 items-center justify-center gap-2 rounded-lg bg-[#17332e] px-4 text-sm font-medium text-[#d9f27b] transition hover:bg-[#294b40] disabled:opacity-60"><Plus className="size-4" />{pending ? "Addingâ€¦" : "Add mask"}</button>
      {(selectorError || state?.error || state?.success) && <p role={state?.error || selectorError ? "alert" : "status"} className={`sm:col-span-3 text-sm ${state?.error || selectorError ? "text-[#a35645]" : "text-[#507050]"}`}>{selectorError ?? state?.error ?? state?.success}</p>}
    </form>
  );
}

function MaskControls({ monitorId, mask }: { monitorId: string; mask: MaskResponse }) {
  const [pending, startTransition] = useTransition();
  const [state, setState] = useState<MaskActionState>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const toggle = () => startTransition(async () => setState(await toggleMaskAction(monitorId, mask.id, !mask.active)));
  const remove = () => startTransition(async () => {
    const result = await deleteMaskAction(monitorId, mask.id);
    setState(result);
    if (!result?.error) setConfirmDelete(false);
  });
  return <div className="flex items-center gap-1.5">
    <button type="button" disabled={pending} onClick={toggle} aria-label={`${mask.active ? "Disable" : "Enable"} mask`} className="grid size-9 place-items-center rounded-lg text-[#75847a] hover:bg-[#f0f4ef] hover:text-[#304e3a] disabled:opacity-50">{mask.active ? <Eye className="size-4" /> : <EyeOff className="size-4" />}</button>
    {!confirmDelete ? <button type="button" disabled={pending} onClick={() => setConfirmDelete(true)} aria-label="Delete mask" className="grid size-9 place-items-center rounded-lg text-[var(--danger-ink)] hover:bg-[var(--danger-soft)] hover:text-[var(--danger-ink)] disabled:opacity-50"><Trash2 className="size-4" /></button> : <button type="button" disabled={pending} onClick={remove} className="rounded-md bg-[var(--danger)] px-2.5 py-1.5 text-xs font-medium text-[var(--danger-foreground)] disabled:opacity-60">{pending ? "Deletingâ€¦" : "Confirm"}</button>}
    {state?.error && <span role="alert" className="max-w-40 text-xs text-[#a35645]">{state.error}</span>}
  </div>;
}

function regionForMask(mask: MaskResponse, metadata: ScreenshotMetadata) {
  return metadata.regions.filter((region) => mask.source === "auto"
    ? region.dom_path === mask.dom_path
    : Boolean(mask.selector && region.selector === mask.selector));
}

export function MasksEditor({ monitorId, masks, metadata }: { monitorId: string; masks: MaskResponse[]; metadata: ScreenshotMetadata }) {
  const automatic = masks.filter((mask) => mask.source === "auto");
  const user = masks.filter((mask) => mask.source === "user");
  return <>
    <section className="overflow-hidden rounded-2xl border border-[#e2e8e2] bg-white shadow-[0_14px_42px_-32px_rgba(20,42,35,0.25)]">
      <div className="flex items-center justify-between border-b border-[#edf0ed] px-5 py-4 sm:px-6"><div><h2 className="font-semibold text-[#22352c]">Latest screenshot</h2><p className="mt-1 text-xs text-[#829087]">Mask areas are outlined on the captured page.</p></div>{metadata.captured_at && <time className="text-xs text-[#87938a]" dateTime={metadata.captured_at}>{new Intl.DateTimeFormat("en", { dateStyle: "medium", timeStyle: "short" }).format(new Date(metadata.captured_at))}</time>}</div>
      {metadata.available ? <div className="bg-[#f2f4f1] p-3 sm:p-5"><div className="relative mx-auto w-full max-w-5xl overflow-hidden rounded-xl border border-[#dce2dc] bg-white shadow-sm">
        {/* eslint-disable-next-line @next/next/no-img-element -- Authenticated proxy image has page-specific full-page dimensions. */}
        <img src={`/api/monitors/${monitorId}/screenshot`} alt="Latest monitor screenshot with mask areas overlaid" className="block h-auto w-full" />
        <svg aria-hidden="true" className="pointer-events-none absolute inset-0 z-10 h-full w-full" viewBox="0 0 100 100" preserveAspectRatio="none">
          {masks.flatMap((mask) => regionForMask(mask, metadata).map((region, index) => (
            <rect
              key={`${mask.id}-${index}`}
              x={region.left * 100}
              y={region.top * 100}
              width={region.width * 100}
              height={region.height * 100}
              rx="0.4"
              fill={mask.source === "auto" ? "#76bd7b" : "#75a8e8"}
              fillOpacity={mask.active ? "0.2" : "0.08"}
              stroke={mask.source === "auto" ? "#5e9c66" : "#5488c7"}
              strokeWidth="0.35"
              strokeDasharray={mask.active ? undefined : "1 0.7"}
            >
              <title>{`${mask.source === "auto" ? "Automatic" : "User"} mask: ${mask.reason || mask.selector || mask.dom_path}`}</title>
            </rect>
          )))}
        </svg>
      </div></div> : <div className="flex min-h-52 flex-col items-center justify-center bg-[#f8faf7] px-6 text-center"><p className="text-sm font-medium text-[#536258]">No screenshot is available yet</p><p className="mt-1.5 max-w-md text-xs leading-5 text-[#849087]">Enable JavaScript for this monitor and wait for a successful check. Your automatic masks remain listed below.</p></div>}
    </section>

    <section className="mt-7 rounded-2xl border border-[#e2e8e2] bg-white p-5 shadow-[0_14px_42px_-32px_rgba(20,42,35,0.25)] sm:p-6">
      <div className="flex items-start justify-between gap-4"><div><h2 className="font-semibold text-[#22352c]">Masks</h2><p className="mt-1 text-xs leading-5 text-[#829087]">Automatic masks are always shown and managed by Sitewatch. User masks can be toggled or removed.</p></div><span className="rounded-full bg-[#f1f4f0] px-2.5 py-1 text-xs text-[#69796d]">{masks.length} total</span></div>
      <AddMaskForm monitorId={monitorId} />
      <div className="mt-6 divide-y divide-[#edf0ed]">
        {automatic.map((mask) => <MaskRow key={mask.id} mask={mask} />)}
        {user.map((mask) => <MaskRow key={mask.id} mask={mask}><MaskControls monitorId={monitorId} mask={mask} /></MaskRow>)}
        {masks.length === 0 && <p className="py-8 text-center text-sm text-[#87938a]">No masks yet. Automatic masks will appear after Sitewatch detects repeated changes.</p>}
      </div>
    </section>
  </>;
}

function MaskRow({ mask, children }: { mask: MaskResponse; children?: React.ReactNode }) {
  return <article className="flex items-start gap-3 py-4 first:pt-5 last:pb-1">
    <span className={`mt-0.5 size-2.5 shrink-0 rounded-full ${mask.source === "auto" ? "bg-[#68a16e]" : "bg-[#5d91d1]"}`} />
    <div className="min-w-0 flex-1"><div className="flex flex-wrap items-center gap-2"><span className="text-sm font-medium text-[#304239]">{mask.source === "auto" ? "Automatic mask" : "Custom mask"}</span><span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.08em] ${mask.source === "auto" ? "bg-[#eef6ec] text-[#557b58]" : "bg-[#eef4fb] text-[#557ba6]"}`}>{mask.source}</span><span className={`text-xs ${mask.active ? "text-[var(--ring)]" : "text-[#929b94]"}`}>{mask.active ? "Active" : "Inactive"}</span></div>
      <code className="mt-1.5 block break-all text-xs text-[#68786d]">{mask.selector ?? mask.dom_path ?? "Unknown target"}</code><p className="mt-1 text-xs leading-5 text-[#87938a]">{mask.reason || (mask.source === "auto" ? "Repeated change detected by Sitewatch." : "No reason provided.")}</p>
    </div>{children}
  </article>;
}
