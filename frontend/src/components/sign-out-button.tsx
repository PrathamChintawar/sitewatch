"use client";

import { useId, useState } from "react";
import { LogOut } from "lucide-react";

export function SignOutButton({ action }: { action: () => Promise<void> }) {
  const [open, setOpen] = useState(false);
  const titleId = useId();
  return <>
    <button type="button" onClick={() => setOpen(true)} className="flex h-10 w-full items-center gap-3 rounded-lg px-3 text-sm text-[var(--muted)] transition hover:bg-[var(--page)] hover:text-[var(--ink)]"><LogOut className="size-4" />Sign out</button>
    {open && <div className="fixed inset-0 z-[70] flex items-center justify-center bg-black/50 p-5" onMouseDown={(event) => { if (event.target === event.currentTarget) setOpen(false); }}><section role="alertdialog" aria-modal="true" aria-labelledby={titleId} className="w-full max-w-sm rounded-2xl border border-[var(--line)] bg-[var(--surface)] p-6 text-[var(--ink)] shadow-2xl"><h2 id={titleId} className="text-lg font-semibold">Sign out of Sitewatch?</h2><p className="mt-2 text-sm text-[var(--muted)]">Youâ€™ll need to log in again to see your watchlist.</p><div className="mt-6 flex justify-end gap-2"><button type="button" onClick={() => setOpen(false)} className="h-10 rounded-lg border border-[var(--line)] px-4 text-sm hover:bg-[var(--page)]">Stay signed in</button><form action={action}><button className="inline-flex h-10 items-center gap-2 rounded-lg bg-[var(--primary)] px-4 text-sm font-semibold text-[var(--primary-foreground)]"><LogOut className="size-4" />Sign out</button></form></div></section></div>}
  </>;
}
