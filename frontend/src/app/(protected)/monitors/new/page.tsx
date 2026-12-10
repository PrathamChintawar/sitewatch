import { ArrowLeft, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { AddMonitorForm } from "./form";

export default function NewMonitorPage() {
  return (
    <div className="mx-auto max-w-5xl px-5 py-9 sm:px-8 sm:py-12">
      <Link href="/dashboard" className="inline-flex items-center gap-2 text-sm font-medium text-[#748079] transition-colors hover:text-[var(--primary)]"><ArrowLeft className="size-4" />Back to watchlist</Link>
      <div className="mt-7 flex flex-wrap items-end justify-between gap-5">
        <div>
          <p className="text-sm font-medium text-[#708078]">Monitor setup</p>
          <h1 className="mt-1 text-3xl font-semibold tracking-[-0.04em] text-[#172522] sm:text-4xl">Add a page to watch</h1>
          <p className="mt-3 max-w-xl text-sm leading-6 text-[#748079]">Choose a page and how often to check it. Sitewatch will keep track of meaningful updates.</p>
        </div>
        <span className="hidden items-center gap-2 rounded-full border border-[#dce5f2] bg-white px-3.5 py-2 text-xs font-medium text-[#657080] sm:inline-flex"><ShieldCheck className="size-4 text-[#607da7]" />Private to your account</span>
      </div>

      <AddMonitorForm />
      <div className="mt-5 flex items-start gap-2.5 rounded-xl border border-[#e1e7f0] bg-white/70 px-4 py-3.5 text-xs leading-5 text-[#78837c]"><ShieldCheck className="mt-0.5 size-4 shrink-0 text-[#607da7]" /><p>Only monitor pages you are allowed to access. Some sites restrict automated requests; Sitewatch respects those responses.</p></div>
    </div>
  );
}
