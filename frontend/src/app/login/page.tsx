import { redirect } from "next/navigation";
import Link from "next/link";
import { Activity, ArrowLeft, ShieldCheck } from "lucide-react";
import { auth } from "@/auth";
import { PasswordForm } from "./password-form";
import { GoogleSignInButton } from "./google-sign-in-button";
import { ThemeToggle } from "@/components/theme-toggle";

export default async function LoginPage() {
  const session = await auth();
  if (session) redirect("/dashboard");

  return <main className="min-h-screen bg-[var(--page)] px-5 py-8 text-[var(--ink)] sm:px-8">
    <div className="mx-auto max-w-6xl"><div className="flex items-center justify-between"><Link href="/" className="inline-flex items-center gap-2 text-sm text-[var(--muted)] hover:text-[var(--ink)]"><ArrowLeft className="size-4" />Back to home</Link><ThemeToggle /></div>
      <div className="mx-auto mt-14 max-w-md"><Link href="/" className="mb-8 inline-flex items-center gap-2.5"><span className="grid size-10 place-items-center rounded-xl bg-[var(--primary)] text-[var(--primary-foreground)]"><Activity className="size-5" /></span><span className="text-lg font-semibold">sitewatch</span></Link>
        <p className="text-sm font-medium text-[var(--ring)]">Welcome back</p><h1 className="mt-2 text-3xl font-semibold tracking-[-0.04em]">Log in to Sitewatch</h1><p className="mt-3 text-sm leading-6 text-[var(--muted)]">Pick up where you left off and keep an eye on the pages that matter.</p>
        <section className="mt-7 rounded-2xl border border-[var(--line)] bg-[var(--surface)] p-6 shadow-[0_20px_60px_-40px_rgba(20,42,35,.32)] sm:p-8"><div className="space-y-5"><PasswordForm /><div className="flex items-center gap-3 text-xs text-[var(--muted)]"><span className="h-px flex-1 bg-[var(--line)]" />OR<span className="h-px flex-1 bg-[var(--line)]" /></div><GoogleSignInButton /><p className="text-center text-xs leading-5 text-[var(--muted)]">Only monitor pages youâ€™re permitted to access.</p></div></section>
        <p className="mt-6 flex items-center justify-center gap-2 text-xs text-[var(--muted)]"><ShieldCheck className="size-3.5" />Your account stays yours.</p>
      </div>
    </div>
  </main>;
}
