"use client";

import Link from "next/link";
import { useActionState } from "react";
import { requestPasswordResetAction } from "@/app/login/actions";
import { emailPattern } from "@/lib/auth-validation";

const inputClass = "mt-2 h-12 w-full rounded-xl border border-[var(--line)] bg-[var(--surface)] px-4 text-sm text-[var(--ink)] outline-none transition placeholder:text-[var(--muted)]/60 focus:border-[var(--ring)] focus:ring-4 focus:ring-[var(--ring)]/10";

export function ForgotPasswordForm() {
  const [state, action, pending] = useActionState(requestPasswordResetAction, null);
  return <form action={action} className="space-y-5">
    <label className="block text-sm font-medium text-[var(--ink)]">Email<input className={inputClass} name="email" type="email" autoComplete="email" pattern={emailPattern.source} maxLength={320} required placeholder="you@example.com" /></label>
    {state?.error && <p role="alert" className="text-sm text-[var(--danger-ink)]">{state.error}</p>}
    {state?.success && <p role="status" className="rounded-xl border border-[var(--status-active-line)] bg-[var(--status-active-bg)] px-4 py-3 text-sm text-[var(--status-active-ink)]">{state.success}</p>}
    <button disabled={pending} className="flex h-12 w-full items-center justify-center rounded-xl bg-[var(--primary)] text-sm font-semibold text-[var(--primary-foreground)] transition hover:opacity-90 disabled:opacity-60">{pending ? "Sending..." : "Send reset link"}</button>
    <p className="text-center text-sm text-[var(--muted)]"><Link href="/login" className="font-semibold text-[var(--ink)] underline underline-offset-4">Back to log in</Link></p>
  </form>;
}
