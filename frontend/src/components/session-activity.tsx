"use client";

import { useEffect } from "react";

const ACTIVITY_REFRESH_INTERVAL = 15_000;

export function SessionActivity() {
  useEffect(() => {
    let lastRefresh = 0;
    let refreshing = false;

    const refreshSession = async () => {
      if (refreshing || document.visibilityState === "hidden" || Date.now() - lastRefresh < ACTIVITY_REFRESH_INTERVAL) return;
      refreshing = true;
      lastRefresh = Date.now();
      try {
        const response = await fetch("/api/auth/session", {
          credentials: "same-origin",
          cache: "no-store",
        });
        if (response.ok && await response.json() === null) {
          window.location.assign("/login?session=expired");
        }
      } catch {
        // A temporary network failure should not sign the user out.
      } finally {
        refreshing = false;
      }
    };

    const onActivity = () => { void refreshSession(); };
    const events: (keyof WindowEventMap)[] = ["pointerdown", "pointermove", "keydown", "touchstart", "wheel", "scroll"];
    for (const event of events) window.addEventListener(event, onActivity, { passive: true });

    return () => {
      for (const event of events) window.removeEventListener(event, onActivity);
    };
  }, []);

  return null;
}
