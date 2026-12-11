import Link from "next/link";
import { Activity, ArrowLeft } from "lucide-react";
import { ResetPasswordForm } from "./reset-password-form";
import { ThemeToggle } from "@/components/theme-toggle";

export default async function ResetPasswordPage({ searchParams }: { searchParams: Promise<{ token?: string }> }) {
  const { token } = await searchParams;
  return <main className="min-h-screen bg-[var(--page)] px-5 py-8 text-[var(--ink)] sm:px-8">
    <div className="mx-auto max-w-6xl"><div className="flex items-center justify-between"><Link href="/login" className="inline-flex items-center gap-2 text-sm text-[var(--muted)] hover:text-[var(--ink)]"><ArrowLeft className="size-4" />Back to log in</Link><ThemeToggle /></div>
      <div className="mx-auto mt-14 max-w-md"><Link href="/" className="mb-8 inline-flex items-center gap-2.5"><span className="grid size-10 place-items-center rounded-xl bg-[var(--primary)] text-[var(--primary-foreground)]"><Activity className="size-5" /></span><span className="text-lg font-semibold">sitewatch</span></Link>
        <p className="text-sm font-medium text-[var(--ring)]">Account recovery</p><h1 className="mt-2 text-3xl font-semibold tracking-[-0.04em]">Choose a new password</h1><p className="mt-3 text-sm leading-6 text-[var(--muted)]">Use a strong password you haven’t used for Sitewatch before.</p>
        <section className="mt-7 rounded-2xl border border-[var(--line)] bg-[var(--surface)] p-6 shadow-[0_20px_60px_-40px_rgba(20,42,35,.32)] sm:p-8"><ResetPasswordForm token={token ?? ""} /></section>
      </div>
    </div>
  </main>;
}
