import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { ProfilePasswordForm } from "../password-form";

export default function ProfileResetPasswordPage() {
  return <main className="mx-auto max-w-5xl px-5 py-8 text-[var(--ink)] sm:px-8 sm:py-10">
    <Link href="/profile" className="inline-flex items-center gap-2 text-sm font-medium text-[var(--muted)] transition hover:text-[var(--ink)]"><ArrowLeft className="size-4" />Back to profile</Link>
    <header className="mt-7 border-b border-[var(--line)] pb-5">
      <p className="text-sm font-medium text-[var(--ring)]">Account security</p>
      <h1 className="mt-1 text-3xl font-semibold tracking-[-0.04em]">Reset password</h1>
      <p className="mt-2 max-w-xl text-sm leading-6 text-[var(--muted)]">Set a password or change the one you use to sign in.</p>
    </header>
    <section className="mt-7 rounded-2xl border border-[var(--line)] bg-[var(--surface)] p-5 sm:p-7">
      <ProfilePasswordForm />
    </section>
  </main>;
}
