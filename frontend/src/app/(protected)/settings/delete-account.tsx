"use client";

import { useState, useTransition } from "react";
import { LoaderCircle, Trash2 } from "lucide-react";
import { deleteAccountAction } from "./actions";

export function DeleteAccount() {
  const [open, setOpen] = useState(false);
  const [confirmation, setConfirmation] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();
  function submit() {
    setError(null);
    startTransition(async () => {
      const result = await deleteAccountAction();
      if (result?.error) setError(result.error);
    });
  }
  return <>
    <button type="button" onClick={() => setOpen(true)} className="inline-flex h-10 items-center gap-2 rounded-lg border border-[var(--danger-line)] px-4 text-sm font-medium text-[var(--danger-ink)] transition hover:bg-[var(--danger-soft)]"><Trash2 className="size-4" />Delete account</button>
    {open && <div className="fixed inset-0 z-[80] flex items-center justify-center bg-black/55 p-5" onMouseDown={(event) => { if (event.target === event.currentTarget && !pending) setOpen(false); }}>
      <section role="alertdialog" aria-modal="true" aria-labelledby="delete-account-title" className="w-full max-w-md rounded-2xl border border-[var(--line)] bg-[var(--surface)] p-6 text-[var(--ink)] shadow-2xl">
        <div className="grid size-10 place-items-center rounded-xl bg-[var(--danger-soft)] text-[var(--danger-ink)]"><Trash2 className="size-5" /></div><h2 id="delete-account-title" className="mt-4 text-lg font-semibold">Delete your account?</h2>
        <p className="mt-2 text-sm leading-6 text-[var(--muted)]">This permanently deletes your account, monitors, change history, masks, and saved screenshots. This can’t be undone.</p>
        <label className="mt-5 block text-sm font-medium">Type <span className="font-mono">DELETE</span> to confirm<input autoFocus value={confirmation} onChange={(event) => setConfirmation(event.target.value)} className="mt-2 h-11 w-full rounded-lg border border-[var(--line)] bg-[var(--surface)] px-3 font-mono text-sm text-[var(--ink)] outline-none focus:border-[var(--danger)]" /></label>
        {error && <p role="alert" className="mt-3 text-sm text-red-600">{error}</p>}
        <div className="mt-6 flex justify-end gap-2"><button type="button" disabled={pending} onClick={() => setOpen(false)} className="h-10 rounded-lg border border-[var(--line)] px-4 text-sm hover:bg-[var(--page)]">Cancel</button><button type="button" disabled={pending || confirmation !== "DELETE"} onClick={submit} className="inline-flex h-10 items-center gap-2 rounded-lg bg-[var(--danger)] px-4 text-sm font-semibold text-[var(--danger-foreground)] transition hover:opacity-90 disabled:opacity-60">{pending && <LoaderCircle className="size-4 animate-spin" />}Delete account</button></div>
      </section>
    </div>}
  </>;
}
