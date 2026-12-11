"use client";

import { useActionState } from "react";
import { ArrowUpRight, LoaderCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { signInWithGoogle } from "./actions";

export function GoogleSignInButton() {
  const [result, action, pending] = useActionState(signInWithGoogle, null);

  return (
    <form action={action} className="space-y-3">
      <Button className="h-12 w-full rounded-xl border border-[var(--line)] bg-[var(--surface)] text-[var(--ink)] shadow-sm hover:bg-[var(--page)] dark:border-[#31425f] dark:bg-[#1b2940] dark:text-[#e6eefb] dark:hover:bg-[#243753]" disabled={pending}>
        {pending ? <LoaderCircle className="size-4 animate-spin" /> : <GoogleMark />}
        <span>{pending ? "Connecting to Google…" : "Continue with Google"}</span>
        {!pending && <ArrowUpRight className="ml-auto size-4 text-[var(--muted)]" />}
      </Button>
      {result?.error && <p role="alert" className="text-sm text-red-600">{result.error}</p>}
    </form>
  );
}

function GoogleMark() {
  return <svg aria-hidden="true" viewBox="0 0 24 24" className="size-5 shrink-0">
    <path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92a5.05 5.05 0 0 1-2.21 3.31v2.77h3.57c2.08-1.91 3.28-4.73 3.28-8.09Z" />
    <path fill="#34A853" d="M12 23c2.97 0 5.46-.99 7.28-2.66l-3.57-2.77c-.99.66-2.25 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.15v2.87A11 11 0 0 0 12 23Z" />
    <path fill="#FBBC05" d="M5.84 14.1a6.6 6.6 0 0 1 0-4.2V7.03H2.15a11 11 0 0 0 0 9.94l3.69-2.87Z" />
    <path fill="#EA4335" d="M12 4.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 1.09 14.97 0 12 0A11 11 0 0 0 2.15 7.03l3.69 2.87C6.71 7.31 9.14 4.38 12 4.38Z" />
  </svg>;
}
