"use client";

import Link from "next/link";
import { useActionState, useState, type FormEvent } from "react";
import { signUpWithPassword } from "@/app/login/actions";
import { PasswordInput } from "@/components/password-input";
import { PasswordRules } from "@/components/password-rules";
import { emailPattern, passwordValidationError } from "@/lib/auth-validation";

const inputClass = "mt-2 h-12 w-full rounded-xl border border-[var(--line)] bg-[var(--surface)] px-4 text-sm text-[var(--ink)] outline-none transition placeholder:text-[var(--muted)]/60 focus:border-[var(--ring)] focus:ring-4 focus:ring-[var(--ring)]/10";

export function SignUpForm() {
  const [state, action, pending] = useActionState(signUpWithPassword, null);
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [clientError, setClientError] = useState<string | null>(null);
  function validateBeforeSubmit(event: FormEvent<HTMLFormElement>) {
    const form = new FormData(event.currentTarget);
    const email = String(form.get("email") ?? "").trim();
    const strengthError = passwordValidationError(password);
    const message = !emailPattern.test(email) ? "Enter a valid email address." : strengthError ?? (password !== confirmation ? "Those passwords do not match." : null);
    setClientError(message);
    if (message) event.preventDefault();
  }
  return <form action={action} onSubmit={validateBeforeSubmit} className="space-y-5">
    <label className="block text-sm font-medium text-[var(--ink)]">Full name<input className={inputClass} name="name" type="text" autoComplete="name" maxLength={100} required placeholder="Your name" /></label>
    <label className="block text-sm font-medium text-[var(--ink)]">Email<input className={inputClass} name="email" type="email" autoComplete="email" required pattern={emailPattern.source} maxLength={320} placeholder="you@example.com" /></label>
    <div><PasswordInput label="Password" inputClass={inputClass} name="password" autoComplete="new-password" minLength={8} maxLength={128} required placeholder="Create a strong password" value={password} onChange={(event) => setPassword(event.target.value)} /><PasswordRules value={password} /></div>
    <PasswordInput label="Confirm password" inputClass={inputClass} name="confirmation" autoComplete="new-password" minLength={8} maxLength={128} required placeholder="Type it again" value={confirmation} onChange={(event) => setConfirmation(event.target.value)} />
    {(clientError || state?.error) && <p role="alert" className="text-sm text-red-600">{clientError ?? state?.error}</p>}
    <button disabled={pending} className="flex h-12 w-full items-center justify-center rounded-xl bg-[var(--primary)] text-sm font-semibold text-[var(--primary-foreground)] transition hover:opacity-90 disabled:opacity-60">{pending ? "Creating account..." : "Create account"}</button>
    <p className="text-center text-sm text-[var(--muted)]">Already have an account? <Link href="/login" className="font-semibold text-[var(--ink)] underline decoration-[#9caf9e] underline-offset-4">Log in</Link></p>
  </form>;
}
