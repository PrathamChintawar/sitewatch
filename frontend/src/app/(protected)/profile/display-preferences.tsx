"use client";

import { useEffect, useState } from "react";
import { saveThemePreferenceAction } from "@/components/theme-actions";

type Theme = "light" | "dark" | "system";

function applyTheme(theme: Theme) {
  const dark = theme === "dark" || (theme === "system" && window.matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.classList.toggle("dark", dark);
  localStorage.setItem("sitewatch-theme", theme);
}

export function DisplayPreferences({ savedTheme }: { savedTheme: Theme }) {
  const [theme, setTheme] = useState<Theme>(savedTheme);
  const [compact, setCompact] = useState(false);
  const [themeSaveMessage, setThemeSaveMessage] = useState("");

  useEffect(() => {
    const storedTheme = localStorage.getItem("sitewatch-theme");
    const validLocalTheme = storedTheme === "light" || storedTheme === "dark" || storedTheme === "system" ? storedTheme : null;
    const initialTheme = savedTheme === "system" && validLocalTheme && validLocalTheme !== "system"
      ? validLocalTheme
      : savedTheme;
    const compactMode = localStorage.getItem("sitewatch-compact") === "true";
    setTheme(initialTheme);
    setCompact(compactMode);
    applyTheme(initialTheme);
    document.documentElement.classList.toggle("compact", compactMode);

    function syncThemePreference(event: Event) {
      const next = (event as CustomEvent<Theme>).detail;
      if (next === "light" || next === "dark" || next === "system") setTheme(next);
    }
    window.addEventListener("sitewatch-theme-change", syncThemePreference);
    return () => window.removeEventListener("sitewatch-theme-change", syncThemePreference);
  }, [savedTheme]);

  function chooseTheme(next: Theme) {
    setTheme(next);
    applyTheme(next);
    setThemeSaveMessage("Saving theme preference…");
    void saveThemePreferenceAction(next).then((result) => setThemeSaveMessage(result?.error ?? "Theme preference saved to your account."));
  }

  function chooseCompact(enabled: boolean) {
    setCompact(enabled);
    localStorage.setItem("sitewatch-compact", String(enabled));
    document.documentElement.classList.toggle("compact", enabled);
  }

  return <div className="mt-5 grid max-w-3xl gap-5 sm:grid-cols-2">
    <fieldset>
      <legend className="text-sm font-medium">Theme</legend>
      <p className="mt-1 text-xs text-[var(--muted)]">Choose light, dark, or follow your device.</p>
      <div className="mt-3 inline-flex rounded-lg border border-[var(--line)] bg-[var(--page)] p-1">
        {(["light", "dark", "system"] as const).map((option) => <button key={option} type="button" aria-pressed={theme === option} onClick={() => chooseTheme(option)} className={`rounded-md px-3 py-1.5 text-xs capitalize ${theme === option ? "bg-[var(--surface)] text-[var(--ink)] shadow-sm" : "text-[var(--muted)]"}`}>{option}</button>)}
      </div>
      <p role="status" className="mt-2 min-h-4 text-xs text-[var(--muted)]">{themeSaveMessage}</p>
    </fieldset>
    <label className="flex items-center justify-between gap-4 self-start">
      <span><span className="block text-sm font-medium">Compact mode</span><span className="mt-1 block text-xs text-[var(--muted)]">Fit more monitors on the dashboard.</span></span>
      <input type="checkbox" checked={compact} onChange={(event) => chooseCompact(event.target.checked)} className="size-4 accent-[var(--primary)]" />
    </label>
  </div>;
}
