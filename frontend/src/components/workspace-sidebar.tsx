"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { Activity, ChevronRight, LayoutDashboard, Menu, Plus, X } from "lucide-react";
import { SignOutButton } from "@/components/sign-out-button";
import { AccountMenu } from "@/components/account-menu";
import { UserAvatar } from "@/components/user-avatar";

const items = [
  { href: "/dashboard", label: "Watchlist", icon: LayoutDashboard },
  { href: "/monitors/new", label: "Add monitor", icon: Plus },
];

export function WorkspaceSidebar({ email, name, avatarUrl, themePreference, signOutAction, children }: { email: string; name: string; avatarUrl: string | null; themePreference: "light" | "dark" | "system"; signOutAction: () => Promise<void>; children: React.ReactNode }) {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const initial = (name || email).slice(0, 1);
  const nav = <>
    <Link href="/dashboard" onClick={() => setOpen(false)} className="flex items-center gap-2.5 px-5 py-6 text-[var(--ink)]"><span className="grid size-9 place-items-center rounded-xl bg-[var(--primary)] text-[var(--primary-foreground)]"><Activity className="size-4.5" /></span><span className="text-lg font-semibold tracking-[-.03em]">sitewatch</span></Link>
    <div className="px-3 pt-4"><p className="px-3 pb-2 text-[10px] font-semibold uppercase tracking-[.16em] text-[var(--muted)]">Workspace</p>{items.map(({ href, label, icon: Icon }) => {
      const active = pathname === href || (href !== "/dashboard" && pathname.startsWith(href));
      return <Link key={href} href={href} onClick={() => setOpen(false)} className={`mb-1 flex h-10 items-center gap-3 rounded-lg px-3 text-sm transition ${active ? "bg-[var(--accent)] font-semibold text-[var(--primary)]" : "text-[var(--muted)] hover:bg-[var(--page)] hover:text-[var(--ink)]"}`}><Icon className="size-4" />{label}{active && <ChevronRight className="ml-auto size-3.5" />}</Link>;
    })}</div>
    <div className="mt-auto border-t border-[var(--line)] p-4"><Link href="/profile" onClick={() => setOpen(false)} aria-label="Profile settings" className="mb-3 flex items-center gap-3 rounded-lg px-2 py-2 transition hover:bg-[var(--page)]"><UserAvatar src={avatarUrl} initial={initial} className="size-9 text-xs" /><span className="min-w-0"><span className="block truncate text-xs font-medium text-[var(--ink)]" title={name || email}>{name || "Profile settings"}</span><span className="block truncate text-[11px] text-[var(--muted)]" title={email}>{email}</span></span></Link><SignOutButton action={signOutAction} /></div>
  </>;

  return <div className="min-h-screen bg-[var(--page)] text-[var(--ink)] lg:pl-64">
    <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 flex-col border-r border-[var(--line)] bg-[var(--surface)] lg:flex">{nav}</aside>
    <header className="sticky top-0 z-20 flex h-14 items-center justify-between border-b border-[var(--line)] bg-[var(--surface)]/95 px-4 backdrop-blur lg:hidden"><button type="button" onClick={() => setOpen(true)} aria-label="Open workspace menu" className="grid size-9 place-items-center rounded-lg text-[var(--ink)]"><Menu className="size-5" /></button><span className="text-sm font-semibold">sitewatch</span><AccountMenu avatarUrl={avatarUrl} initial={initial} themePreference={themePreference} signOutAction={signOutAction} /></header>
    {open && <div className="fixed inset-0 z-40 bg-black/40 lg:hidden" onMouseDown={(event) => { if (event.target === event.currentTarget) setOpen(false); }}><aside className="flex h-full w-[min(82vw,300px)] flex-col border-r border-[var(--line)] bg-[var(--surface)]"><div className="flex justify-end px-3 pt-3"><button type="button" onClick={() => setOpen(false)} aria-label="Close workspace menu" className="grid size-9 place-items-center rounded-lg text-[var(--muted)]"><X className="size-4" /></button></div>{nav}</aside></div>}
    <div className="hidden h-14 items-center justify-end border-b border-[var(--line)] bg-[var(--surface)] px-7 lg:flex"><AccountMenu avatarUrl={avatarUrl} initial={initial} themePreference={themePreference} signOutAction={signOutAction} /></div>
    <main>{children}</main>
  </div>;
}
