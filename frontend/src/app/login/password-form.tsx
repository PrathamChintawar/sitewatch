"use client";

import Link from "next/link";
import { useActionState } from "react";
import { signInWithPassword } from "./actions";
import { PasswordInput } from "@/components/password-input";
import { emailPattern } from "@/lib/auth-validation";

const inputClass = "mt-2 h-12 w-full rounded-xl border border-[var(--line)] bg-[var(--surface)] px-4 text-sm text-[var(--ink)] outline-none transition placeholder:text-[var(--muted)]/60 focus:border-[var(--ring)] focus:ring-4 focus:ring-[var(--ring)]/10";

export function PasswordForm() {
  const [state, action, pending] = useActionState(signInWithPassword, null);
  return <form action={action} className="space-y-5">
    <label className="block text-sm font-medium text-[var(--ink)]">Email<input className={inputClass} name="email" type="email" autoComplete="email" required pattern={emailPattern.source} maxLength={320} placeholder="you@example.com" /></label>
    <div className="space-y-2"><PasswordInput label="Password" inputClass={inputClass} name="password" autoComplete="current-password" required placeholder="Your password" /><div className="flex justify-end"><Link href="/forgot-password" className="text-xs font-medium text-[var(--ring)] hover:underline">Forgot password?</Link></div></div>
    {state?.error && <p role="alert" className="text-sm text-red-600">{state.error}</p>}
    <button disabled={pending} className="flex h-12 w-full items-center justify-center rounded-xl bg-[var(--primary)] text-sm font-semibold text-[var(--primary-foreground)] transition hover:opacity-90 disabled:opacity-60">{pending ? "Logging in..." : "Log in"}</button>
    <p className="text-center text-sm text-[var(--muted)]">New to Sitewatch? <Link href="/signup" className="font-semibold text-[var(--ink)] underline decoration-[#9caf9e] underline-offset-4">Create an account</Link></p>
  </form>;
}
