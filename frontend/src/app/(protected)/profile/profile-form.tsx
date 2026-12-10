"use client";

import { useActionState } from "react";
import { saveProfileAction } from "./actions";

export function ProfileForm({ name }: { name: string }) {
  const [state, action, pending] = useActionState(saveProfileAction, null);
  return <form action={action} className="mt-5 grid gap-4 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-start">
    <label className="block text-sm font-medium text-[var(--ink)]">Full name
      <input name="name" type="text" autoComplete="name" defaultValue={name} maxLength={100} required className="mt-2 h-11 w-full rounded-lg border border-[var(--line)] bg-[var(--page)] px-3 text-sm text-[var(--ink)] outline-none focus:border-[var(--ring)]" />
      <span className="mt-1.5 block text-xs font-normal text-[var(--muted)]">This name appears on your Sitewatch profile.</span>
    </label>
    <button disabled={pending} className="h-11 rounded-md bg-[var(--primary)] px-4 text-sm font-medium text-[var(--primary-foreground)] disabled:opacity-60 sm:mt-7">{pending ? "Saving..." : "Save profile"}</button>
    {state?.error && <p role="alert" className="text-sm text-red-600 sm:col-span-2">{state.error}</p>}
    {state?.success && <p role="status" className="text-sm text-[#4e7655] sm:col-span-2">{state.success}</p>}
  </form>;
}
