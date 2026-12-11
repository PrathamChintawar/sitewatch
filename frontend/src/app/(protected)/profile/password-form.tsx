"use client";

import Link from "next/link";
import { useActionState, useState, type FormEvent } from "react";
import { PasswordInput } from "@/components/password-input";
import { PasswordRules } from "@/components/password-rules";
import { passwordValidationError } from "@/lib/auth-validation";
import { updatePasswordAction } from "./actions";

const inputClass = "mt-2 h-11 w-full rounded-lg border border-[var(--line)] bg-[var(--page)] px-3 pr-12 text-sm text-[var(--ink)] outline-none focus:border-[var(--ring)]";

export function ProfilePasswordForm() {
  const [state, action, pending] = useActionState(updatePasswordAction, null);
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [clientError, setClientError] = useState<string | null>(null);
  function validateBeforeSubmit(event: FormEvent<HTMLFormElement>) {
    const form = new FormData(event.currentTarget);
    const currentPassword = String(form.get("current_password") ?? "");
    const error = passwordValidationError(password)
      ?? (password !== confirmation ? "Those passwords do not match." : null)
      ?? (currentPassword && currentPassword === password ? "Choose a password different from your current one." : null);
    setClientError(error);
    if (error) event.preventDefault();
  }
  return <form action={action} onSubmit={validateBeforeSubmit} className="mt-5 grid max-w-3xl gap-4 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-end">
    <div className="space-y-4">
      <PasswordInput label="Current password (if you have one)" inputClass={inputClass} name="current_password" autoComplete="current-password" maxLength={128} placeholder="Required if you already use a password" />
      <div><PasswordInput label="New password" inputClass={inputClass} name="new_password" autoComplete="new-password" minLength={8} maxLength={128} required placeholder="Create a strong password" value={password} onChange={(event) => setPassword(event.target.value)} /><PasswordRules value={password} /></div>
      <PasswordInput label="Confirm new password" inputClass={inputClass} name="confirmation" autoComplete="new-password" minLength={8} maxLength={128} required placeholder="Type it again" value={confirmation} onChange={(event) => setConfirmation(event.target.value)} />
    </div>
    <button disabled={pending} className="h-11 rounded-md bg-[var(--primary)] px-4 text-sm font-medium text-[var(--primary-foreground)] disabled:opacity-60 sm:mb-0.5">{pending ? "Saving..." : "Update password"}</button>
    {(clientError || state?.error) && <p role="alert" className="text-sm text-[var(--danger-ink)] sm:col-span-2">{clientError ?? state?.error}</p>}
    {state?.success && <p role="status" className="text-sm text-[var(--status-active-ink)] sm:col-span-2">{state.success}</p>}
    <p className="text-xs leading-5 text-[var(--muted)] sm:col-span-2">Google sign-in users can leave the current password blank to set one. <Link href="/forgot-password" className="font-medium text-[var(--ring)] hover:underline">Forgot your current password?</Link></p>
  </form>;
}
