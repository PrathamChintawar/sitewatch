"use client";

import Link from "next/link";
import { useEffect, useRef, useState, useTransition } from "react";
import { History, LoaderCircle, MoreHorizontal, Pause, Pencil, PlayCircle, ScanEye, Trash2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { checkMonitorAction, deleteMonitorAction, setMonitorStatusAction, type MonitorActionResult } from "./actions";

const menuItem = "flex h-10 w-full items-center gap-3 rounded-lg px-3 text-left text-sm text-[var(--ink)] transition hover:bg-[var(--page)] disabled:opacity-50";

export function MonitorActions({ monitorId, hostname, status }: { monitorId: string; hostname: string; status: string }) {
  const router = useRouter();
  const menuRef = useRef<HTMLDivElement>(null);
  const [open, setOpen] = useState(false);
  const [pending, startTransition] = useTransition();
  const [result, setResult] = useState<MonitorActionResult | null>(null);
  const [confirming, setConfirming] = useState(false);

  useEffect(() => {
    if (!result) return;
    const timeout = window.setTimeout(() => setResult(null), 4000);
    return () => window.clearTimeout(timeout);
  }, [result]);

  useEffect(() => {
    if (!open) return;
    function closeMenu(event: MouseEvent | KeyboardEvent) {
      if (event instanceof KeyboardEvent && event.key === "Escape") setOpen(false);
      if (event instanceof MouseEvent && !menuRef.current?.contains(event.target as Node)) setOpen(false);
    }
    document.addEventListener("mousedown", closeMenu);
    document.addEventListener("keydown", closeMenu);
    return () => {
      document.removeEventListener("mousedown", closeMenu);
      document.removeEventListener("keydown", closeMenu);
    };
  }, [open]);

  function checkNow() {
    setOpen(false);
    setResult(null);
    startTransition(async () => {
      const response = await checkMonitorAction(monitorId);
      setResult(response);
      if (response.success) router.refresh();
    });
  }

  function toggleStatus() {
    setOpen(false);
    setResult(null);
    startTransition(async () => {
      const response = await setMonitorStatusAction(monitorId, status === "active" ? "paused" : "active");
      setResult(response);
      if (response.success) router.refresh();
    });
  }

  function remove() {
    startTransition(async () => {
      const response = await deleteMonitorAction(monitorId);
      setResult(response);
      if (response.success) { setConfirming(false); router.refresh(); }
    });
  }

  return <>
    <div ref={menuRef} className="relative shrink-0">
      <button type="button" aria-label={`Actions for ${hostname}`} aria-haspopup="menu" aria-expanded={open} title="Monitor actions" onClick={() => setOpen((value) => !value)} className="grid size-9 place-items-center rounded-lg text-[#819087] transition hover:bg-[#f0f4ef] hover:text-[#304e3a]"><MoreHorizontal className="size-5" /></button>
      {open && <div role="menu" aria-label={`Actions for ${hostname}`} className="absolute right-0 top-11 z-30 w-52 rounded-xl border border-[var(--line)] bg-[var(--surface)] p-1.5 shadow-xl">
        <Link role="menuitem" href={`/monitors/${monitorId}/history`} onClick={() => setOpen(false)} className={menuItem}><History className="size-4 text-[var(--muted)]" />Change history</Link>
        <Link role="menuitem" href={`/monitors/${monitorId}/masks`} onClick={() => setOpen(false)} className={menuItem}><ScanEye className="size-4 text-[var(--muted)]" />Snapshot and masks</Link>
        <Link role="menuitem" href={`/monitors/${monitorId}/edit`} onClick={() => setOpen(false)} className={menuItem}><Pencil className="size-4 text-[var(--muted)]" />Edit monitor</Link>
        <div className="my-1.5 border-t border-[var(--line)]" />
        <button role="menuitem" type="button" disabled={pending || status !== "active"} onClick={checkNow} className={menuItem}><LoaderCircle className={`size-4 text-[var(--muted)] ${pending ? "animate-spin" : "hidden"}`} /><ScanEye className={`size-4 text-[var(--muted)] ${pending ? "hidden" : ""}`} />Check now</button>
        <button role="menuitem" type="button" disabled={pending} onClick={toggleStatus} className={menuItem}>{status === "active" ? <Pause className="size-4 text-[var(--muted)]" /> : <PlayCircle className="size-4 text-[var(--muted)]" />}{status === "active" ? "Pause monitoring" : "Resume monitoring"}</button>
        <div className="my-1.5 border-t border-[var(--line)]" />
        <button role="menuitem" type="button" disabled={pending} onClick={() => { setOpen(false); setResult(null); setConfirming(true); }} className={`${menuItem} !text-[var(--danger-ink)] hover:!bg-[var(--danger-soft)]`}><Trash2 className="size-4" />Delete monitor</button>
      </div>}
    </div>
    {!confirming && result && <div role={result.error ? "alert" : "status"} aria-live="polite" className={`fixed bottom-5 right-5 z-50 w-72 rounded-xl border px-4 py-3 text-sm shadow-lg ${result.error ? "border-[var(--danger-line)] bg-[var(--danger-soft)] text-[var(--danger-ink)]" : "border-[var(--status-active-line)] bg-[var(--status-active-bg)] text-[var(--status-active-ink)]"}`}>{result.error ?? result.success}</div>}
    {confirming && <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/45 p-5" onMouseDown={(event) => { if (event.target === event.currentTarget && !pending) setConfirming(false); }}>
      <section role="alertdialog" aria-modal="true" aria-labelledby={`delete-title-${monitorId}`} className="w-full max-w-md rounded-2xl border border-[var(--line)] bg-[var(--surface)] p-6 text-[var(--ink)] shadow-2xl"><h2 id={`delete-title-${monitorId}`} className="text-lg font-semibold">Delete this monitor?</h2><p className="mt-2 text-sm leading-6 text-[var(--muted)]">This will remove <strong className="font-semibold text-[var(--ink)]">{hostname}</strong> and its saved history and screenshots. This can’t be undone.</p><div className="mt-6 flex justify-end gap-2"><button type="button" onClick={() => setConfirming(false)} disabled={pending} className="h-10 rounded-lg border border-[var(--line)] px-4 text-sm hover:bg-[var(--page)]">Cancel</button><button type="button" onClick={remove} disabled={pending} className="inline-flex h-10 items-center gap-2 rounded-lg bg-[var(--danger)] px-4 text-sm font-semibold text-[var(--danger-foreground)] transition hover:opacity-90 disabled:opacity-60">{pending ? <LoaderCircle className="size-4 animate-spin" /> : <Trash2 className="size-4" />}Delete monitor</button></div>{result?.error && <p role="alert" className="mt-4 text-sm text-red-600">{result.error}</p>}</section>
    </div>}
  </>;
}
