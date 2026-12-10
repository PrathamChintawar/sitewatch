"use client";

import { useActionState } from "react";
import { savePreferencesAction } from "./actions";

export function SettingsForm({ cadence }: { cadence: "hourly" | "daily" }) {
  const [state, action, pending] = useActionState(savePreferencesAction, null);
  return <form action={action} className="mt-5 grid gap-x-4 gap-y-3 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-start">
    <label className="block min-w-0 text-sm font-medium text-[var(--ink)]">Email digest schedule
      <select name="digest_cadence" defaultValue={cadence} className="mt-2 h-11 w-full rounded-lg border border-[var(--line)] bg-[var(--surface)] px-3 text-sm text-[var(--ink)] outline-none focus:border-[#78977e]"><option value="hourly">Hourly</option><option value="daily">Daily</option></select>
      <span className="mt-1.5 block text-xs font-normal text-[var(--muted)]">Change alerts are grouped into a digest.</span>
    </label>
    <button disabled={pending} className="h-11 rounded-lg bg-[#102d2a] px-4 text-sm font-medium text-[#d6f36a] disabled:opacity-60 sm:mt-[1.875rem]">{pending ? "Saving…" : "Save settings"}</button>
    {state?.error && <p role="alert" className="text-sm text-red-600 sm:col-span-2">{state.error}</p>}
    {state?.success && <p role="status" className="text-sm text-[#4e7655] sm:col-span-2">{state.success}</p>}
  </form>;
}
