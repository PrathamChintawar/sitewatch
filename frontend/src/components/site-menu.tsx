"use client";

import Link from "next/link";
import { useState } from "react";
import { Activity, Menu, X } from "lucide-react";
import { ThemeToggle } from "@/components/theme-toggle";

export function SiteMenu({ dashboard = false }: { dashboard?: boolean }) {
  const [open, setOpen] = useState(false);
  return <header className="relative z-20 border-b border-[var(--line)] bg-[var(--surface)]/90 backdrop-blur">
    <div className="mx-auto flex h-[76px] max-w-7xl items-center justify-between px-5 sm:px-8">
      <Link href="/" className="flex items-center gap-2.5 text-[var(--ink)]"><span className="grid size-9 place-items-center rounded-xl bg-[var(--primary)] text-[var(--primary-foreground)]"><Activity className="size-4.5" /></span><span className="text-lg font-semibold tracking-[-0.03em]">sitewatch</span></Link>
      <nav className="hidden items-center gap-8 md:flex" aria-label="Main navigation">
        <a href={dashboard ? "#monitors" : "#how-it-works"} className="text-sm text-[var(--muted)] transition hover:text-[var(--ink)]">How it works</a>
        <a href={dashboard ? "#monitors" : "#features"} className="text-sm text-[var(--muted)] transition hover:text-[var(--ink)]">Features</a>
        {dashboard && <Link href="/dashboard" className="text-sm text-[var(--muted)] transition hover:text-[var(--ink)]">Dashboard</Link>}
      </nav>
      <div className="hidden items-center gap-3 md:flex"><ThemeToggle /><Link href="/login" className="rounded-full px-4 py-2.5 text-sm font-medium text-[var(--ink)] transition hover:bg-[var(--page)]">Log in</Link><Link href="/signup" className="rounded-full bg-[var(--primary)] px-5 py-2.5 text-sm font-medium text-[var(--primary-foreground)] transition hover:opacity-90">Sign up</Link></div>
      <div className="flex items-center gap-2 md:hidden"><ThemeToggle /><button type="button" onClick={() => setOpen(!open)} aria-label={open ? "Close menu" : "Open menu"} aria-expanded={open} className="grid size-10 place-items-center rounded-full border border-[var(--line)] text-[var(--ink)]">{open ? <X className="size-4" /> : <Menu className="size-4" />}</button></div>
    </div>
    {open && <nav aria-label="Mobile navigation" className="absolute inset-x-0 top-full grid gap-1 border-b border-[var(--line)] bg-[var(--surface)] p-4 shadow-xl md:hidden"><a href="#how-it-works" onClick={() => setOpen(false)} className="rounded-lg px-3 py-3 text-sm text-[var(--ink)] hover:bg-[var(--page)]">How it works</a><a href="#features" onClick={() => setOpen(false)} className="rounded-lg px-3 py-3 text-sm text-[var(--ink)] hover:bg-[var(--page)]">Features</a><Link href="/login" onClick={() => setOpen(false)} className="rounded-lg px-3 py-3 text-sm text-[var(--ink)] hover:bg-[var(--page)]">Log in</Link><Link href="/signup" onClick={() => setOpen(false)} className="rounded-lg bg-[var(--primary)] px-3 py-3 text-sm font-medium text-[var(--primary-foreground)]">Create an account</Link></nav>}
  </header>;
}
