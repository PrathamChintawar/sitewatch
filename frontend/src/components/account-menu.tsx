"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { Settings } from "lucide-react";
import { SignOutButton } from "@/components/sign-out-button";
import { ThemeToggle } from "@/components/theme-toggle";
import { UserAvatar } from "@/components/user-avatar";

export function AccountMenu({ avatarUrl, initial, themePreference, signOutAction }: {
  avatarUrl: string | null;
  initial: string;
  themePreference: "light" | "dark" | "system";
  signOutAction: () => Promise<void>;
}) {
  const [open, setOpen] = useState(false);
  const closeTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  function keepOpen() {
    if (closeTimer.current) clearTimeout(closeTimer.current);
    closeTimer.current = null;
    setOpen(true);
  }

  function scheduleClose() {
    if (closeTimer.current) clearTimeout(closeTimer.current);
    closeTimer.current = setTimeout(() => {
      setOpen(false);
      closeTimer.current = null;
    }, 250);
  }

  useEffect(() => () => {
    if (closeTimer.current) clearTimeout(closeTimer.current);
  }, []);

  return <div
    className="relative"
    onMouseEnter={keepOpen}
    onMouseLeave={scheduleClose}
    onFocus={() => setOpen(true)}
    onBlur={(event) => {
      if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setOpen(false);
    }}
  >
    <button
      type="button"
      aria-label="Open account menu"
      aria-expanded={open}
      onClick={() => setOpen((value) => !value)}
      className="cursor-pointer rounded-full outline-none focus-visible:ring-2 focus-visible:ring-[var(--ring)] focus-visible:ring-offset-2"
    >
      <UserAvatar src={avatarUrl} initial={initial} className="size-9 text-xs" />
    </button>
    {open && <div className="absolute right-0 top-full z-50 w-56 rounded-xl border border-[var(--line)] bg-[var(--surface)] p-1.5 text-[var(--ink)] shadow-xl" onMouseEnter={keepOpen} onMouseLeave={scheduleClose}>
      <Link href="/profile" onClick={() => setOpen(false)} className="flex h-10 items-center gap-2.5 rounded-lg px-3 text-sm text-[var(--ink)] hover:bg-[var(--page)]">
        <Settings className="size-4 text-[var(--muted)]" />Profile settings
      </Link>
      <div className="flex h-11 items-center justify-between rounded-lg px-3 text-sm text-[var(--ink)] hover:bg-[var(--page)]">
        <span>Theme</span><ThemeToggle savedTheme={themePreference} />
      </div>
      <div className="my-1 border-t border-[var(--line)]" />
      <SignOutButton action={signOutAction} />
    </div>}
  </div>;
}
