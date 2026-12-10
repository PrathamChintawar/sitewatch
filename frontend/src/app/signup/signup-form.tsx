"use client";

import Link from "next/link";
import { useActionState } from "react";
import { signUpWithPassword } from "@/app/login/actions";

const inputClass = "mt-2 h-12 w-full rounded-xl border border-[var(--line)] bg-[var(--surface)] px-4 text-sm text-[var(--ink)] outline-none transition placeholder:text-[var(--muted)]/60 focus:border-[var(--ring)] focus:ring-4 focus:ring-[var(--ring)]/10";

export function SignUpForm() {
  const [state, action, pending] = useActionState(signUpWithPassword, null);
  return <form action={action} className="space-y-5">
    <label className="block text-sm font-medium text-[var(--ink)]">Full name<input className={inputClass} name="name" type="text" autoComplete="name" maxLength={100} required placeholder="Your name" /></label>
    <label className="block text-sm font-medium text-[var(--ink)]">Email<input className={inputClass} name="email" type="email" autoComplete="email" required placeholder="you@example.com" /></label>
    <label className="block text-sm font-medium text-[var(--ink)]">Password<input className={inputClass} name="password" type="password" autoComplete="new-password" minLength={8} maxLength={128} required placeholder="At least 8 characters" /></label>
    <label className="block text-sm font-medium text-[var(--ink)]">Confirm password<input className={inputClass} name="confirmation" type="password" autoComplete="new-password" minLength={8} maxLength={128} required placeholder="Type it again" /></label>
    {state?.error && <p role="alert" className="text-sm text-red-600">{state.error}</p>}
    <button disabled={pending} className="flex h-12 w-full items-center justify-center rounded-xl bg-[var(--primary)] text-sm font-semibold text-[var(--primary-foreground)] transition hover:opacity-90 disabled:opacity-60">{pending ? "Creating accountâ€¦" : "Create account"}</button>
    <p className="text-center text-sm text-[var(--muted)]">Already have an account? <Link href="/login" className="font-semibold text-[var(--ink)] underline decoration-[#9caf9e] underline-offset-4">Log in</Link></p>
  </form>;
}
