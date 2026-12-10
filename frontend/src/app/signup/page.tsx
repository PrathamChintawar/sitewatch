import { redirect } from "next/navigation";
import Link from "next/link";
import { auth } from "@/auth";
import { Activity, ArrowLeft, ShieldCheck } from "lucide-react";
import { SignUpForm } from "./signup-form";
import { ThemeToggle } from "@/components/theme-toggle";
import { GoogleSignInButton } from "@/app/login/google-sign-in-button";

export default async function SignupPage() {
  const session = await auth();
  if (session) redirect("/dashboard");
  return <main className="min-h-screen bg-[var(--page)] px-5 py-8 text-[var(--ink)] sm:px-8">
    <div className="mx-auto max-w-6xl"><div className="flex items-center justify-between"><Link href="/" className="inline-flex items-center gap-2 text-sm text-[var(--muted)] hover:text-[var(--ink)]"><ArrowLeft className="size-4" />Back to home</Link><ThemeToggle /></div>
      <div className="mx-auto mt-14 max-w-md">
        <Link href="/" className="mb-8 inline-flex items-center gap-2.5"><span className="grid size-10 place-items-center rounded-xl bg-[var(--primary)] text-[var(--primary-foreground)]"><Activity className="size-5" /></span><span className="text-lg font-semibold">sitewatch</span></Link>
        <p className="text-sm font-medium text-[var(--ring)]">Start keeping an eye on things</p><h1 className="mt-2 text-3xl font-semibold tracking-[-0.04em]">Create your account</h1><p className="mt-3 text-sm leading-6 text-[var(--muted)]">Get a clear view when the pages you follow change.</p>
        <section className="mt-7 rounded-2xl border border-[var(--line)] bg-[var(--surface)] p-6 shadow-[0_20px_60px_-40px_rgba(20,42,35,.32)] sm:p-8"><SignUpForm /><div className="my-5 flex items-center gap-3 text-xs text-[var(--muted)]"><span className="h-px flex-1 bg-[var(--line)]" />OR<span className="h-px flex-1 bg-[var(--line)]" /></div><GoogleSignInButton /></section>
        <p className="mt-6 flex items-center justify-center gap-2 text-xs text-[var(--muted)]"><ShieldCheck className="size-3.5" />Your password is stored securely.</p>
      </div>
    </div>
  </main>;
}
