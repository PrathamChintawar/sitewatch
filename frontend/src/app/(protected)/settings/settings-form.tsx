"use client";

import { useActionState } from "react";
import { savePreferencesAction } from "./actions";

function EmailToggle({ name, label, description, checked }: { name: string; label: string; description: string; checked: boolean }) {
  return <label className="flex items-center justify-between gap-6 border-b border-[var(--line)] py-4 last:border-0">
    <span><span className="block text-sm font-medium text-[var(--ink)]">{label}</span><span className="mt-1 block text-xs text-[var(--muted)]">{description}</span></span>
    <span className="relative inline-flex shrink-0 items-center">
      <input type="checkbox" role="switch" aria-label={label} name={name} defaultChecked={checked} className="switch-input peer sr-only" />
      <span aria-hidden="true" className="switch-track h-6 w-11 rounded-full transition peer-focus-visible:outline peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-[var(--ring)] after:absolute after:left-0.5 after:top-0.5 after:size-5 after:rounded-full after:bg-white after:shadow-sm after:transition-transform peer-checked:after:translate-x-5" />
    </span>
  </label>;
}

export function SettingsForm({ cadence, enabled, changeAlertsEnabled, statusAlertsEnabled }: { cadence: "hourly" | "daily"; enabled: boolean; changeAlertsEnabled: boolean; statusAlertsEnabled: boolean }) {
  const [state, action, pending] = useActionState(savePreferencesAction, null);
  return <form action={action} className="mt-5 max-w-4xl">
    <EmailToggle name="change_alerts_enabled" label="Change alerts" description="Email when Sitewatch detects page content changes." checked={enabled && changeAlertsEnabled} />
    <EmailToggle name="status_alerts_enabled" label="Monitor status alerts" description="Email when a monitor becomes blocked or broken." checked={enabled && statusAlertsEnabled} />
    <div className="grid gap-3 pt-4 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-start">
      <label className="block min-w-0 text-sm font-medium text-[var(--ink)]">Email digest schedule
        <select name="digest_cadence" defaultValue={cadence} className="mt-2 h-11 w-full rounded-lg border border-[var(--line)] bg-[var(--surface)] px-3 text-sm text-[var(--ink)] outline-none focus:border-[var(--ring)]"><option value="hourly">Hourly</option><option value="daily">Daily</option></select>
        <span className="mt-1.5 block text-xs font-normal text-[var(--muted)]">Change alerts are grouped into a digest. Account and security notices are always sent.</span>
      </label>
      <button disabled={pending} className="h-11 rounded-lg bg-[var(--primary)] px-4 text-sm font-medium text-[var(--primary-foreground)] disabled:opacity-60 sm:mt-7">{pending ? "Saving..." : "Save settings"}</button>
    </div>
    {state?.error && <p role="alert" className="mt-3 text-sm text-red-600">{state.error}</p>}
    {state?.success && <p role="status" className="mt-3 text-sm text-[#4e7655]">{state.success}</p>}
  </form>;
}
