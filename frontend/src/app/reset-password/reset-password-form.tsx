"use client";

import Link from "next/link";
import { useActionState, useEffect, useState, type FormEvent } from "react";
import { confirmPasswordResetAction } from "@/app/login/actions";
import { PasswordInput } from "@/components/password-input";
import { PasswordRules } from "@/components/password-rules";
import { passwordValidationError } from "@/lib/auth-validation";

const inputClass = "mt-2 h-12 w-full rounded-xl border border-[var(--line)] bg-[var(--surface)] px-4 text-sm text-[var(--ink)] outline-none transition placeholder:text-[var(--muted)]/60 focus:border-[var(--ring)] focus:ring-4 focus:ring-[var(--ring)]/10";

export function ResetPasswordForm({ token }: { token: string }) {
  const [state, action, pending] = useActionState(confirmPasswordResetAction, null);
  const [formToken, setFormToken] = useState(token);
  const [mounted, setMounted] = useState(false);
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [clientError, setClientError] = useState<string | null>(null);
  useEffect(() => {
    const url = new URL(window.location.href);
    const fragmentToken = new URLSearchParams(url.hash.slice(1)).get("token");
    setFormToken(fragmentToken ?? token);
    url.hash = "";
    url.searchParams.delete("token");
    window.history.replaceState(window.history.state, "", `${url.pathname}${url.search}`);
    setMounted(true);
  }, [token]);
  function validateBeforeSubmit(event: FormEvent<HTMLFormElement>) {
    const error = passwordValidationError(password) ?? (password !== confirmation ? "Those passwords do not match." : null);
    setClientError(error);
    if (error) event.preventDefault();
  }
  if (!mounted) return <p className="text-sm text-[var(--muted)]">Loading reset link...</p>;
  if (!formToken) return <div><p role="alert" className="text-sm text-[var(--danger-ink)]">This password reset link is missing. Request a new one.</p><Link href="/forgot-password" className="mt-5 inline-flex text-sm font-semibold text-[var(--ring)] hover:underline">Request a reset link</Link></div>;
  if (state?.success) return <div><p role="status" className="text-sm text-[var(--ink)]">{state.success}</p><Link href="/login" className="mt-5 inline-flex text-sm font-semibold text-[var(--ring)] hover:underline">Log in</Link></div>;
  return <form action={action} onSubmit={validateBeforeSubmit} className="space-y-5">
    <input type="hidden" name="token" value={formToken} />
    <div><PasswordInput label="New password" inputClass={inputClass} name="password" autoComplete="new-password" minLength={8} maxLength={128} required placeholder="Create a strong password" value={password} onChange={(event) => setPassword(event.target.value)} /><PasswordRules value={password} /></div>
    <PasswordInput label="Confirm password" inputClass={inputClass} name="confirmation" autoComplete="new-password" minLength={8} maxLength={128} required placeholder="Type it again" value={confirmation} onChange={(event) => setConfirmation(event.target.value)} />
    {(clientError || state?.error) && <p role="alert" className="text-sm text-[var(--danger-ink)]">{clientError ?? state?.error}</p>}
    <button disabled={pending} className="flex h-12 w-full items-center justify-center rounded-xl bg-[var(--primary)] text-sm font-semibold text-[var(--primary-foreground)] transition hover:opacity-90 disabled:opacity-60">{pending ? "Updating..." : "Reset password"}</button>
  </form>;
}
