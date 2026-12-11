"use client";

import { useEffect, useSyncExternalStore } from "react";
import { Moon, Sun } from "lucide-react";
import { saveThemePreferenceAction } from "@/components/theme-actions";

type Theme = "light" | "dark" | "system";

export function ThemeToggle({ savedTheme }: { savedTheme?: Theme } = {}) {
  const dark = useSyncExternalStore(
    (onChange) => {
      const observer = new MutationObserver(onChange);
      observer.observe(document.documentElement, { attributes: true, attributeFilter: ["class"] });
      return () => observer.disconnect();
    },
    () => document.documentElement.classList.contains("dark"),
    () => false,
  );
  useEffect(() => {
    const saved = localStorage.getItem("sitewatch-theme");
    const validLocalTheme = saved === "dark" || saved === "light" || saved === "system" ? saved : null;
    const theme = savedTheme === "system" && validLocalTheme && validLocalTheme !== "system"
      ? validLocalTheme
      : savedTheme ?? validLocalTheme ?? "system";
    localStorage.setItem("sitewatch-theme", theme);
    const media = window.matchMedia("(prefers-color-scheme: dark)");
    const sync = () => {
      const current = localStorage.getItem("sitewatch-theme") ?? theme;
      document.documentElement.classList.toggle("dark", current === "dark" || (current === "system" && media.matches));
    };
    sync();
    media.addEventListener("change", sync);
    return () => media.removeEventListener("change", sync);
  }, [savedTheme]);

  function toggle() {
    const nextDark = !document.documentElement.classList.contains("dark");
    const nextTheme = nextDark ? "dark" : "light";
    document.documentElement.classList.toggle("dark", nextDark);
    localStorage.setItem("sitewatch-theme", nextTheme);
    window.dispatchEvent(new CustomEvent("sitewatch-theme-change", { detail: nextTheme }));
    void saveThemePreferenceAction(nextTheme);
  }

  return <button type="button" onClick={toggle} aria-label={dark ? "Use light theme" : "Use dark theme"} className="grid size-10 place-items-center rounded-full border border-[var(--line)] bg-[var(--surface)] text-[var(--muted)] transition hover:text-[var(--ink)]">{dark ? <Sun className="size-4" /> : <Moon className="size-4" />}</button>;
}
