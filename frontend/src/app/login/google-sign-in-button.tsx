"use client";

import { useActionState } from "react";
import { ArrowUpRight, Chrome, LoaderCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { signInWithGoogle } from "./actions";

export function GoogleSignInButton() {
  const [result, action, pending] = useActionState(signInWithGoogle, null);

  return (
    <form action={action} className="space-y-3">
      <Button className="h-12 w-full rounded-xl bg-slate-950 text-white hover:bg-slate-800" disabled={pending}>
        {pending ? <LoaderCircle className="size-4 animate-spin" /> : <Chrome className="size-4" />}
        <span>{pending ? "Connecting to Google…" : "Continue with Google"}</span>
        {!pending && <ArrowUpRight className="ml-auto size-4 opacity-60" />}
      </Button>
      {result?.error && <p role="alert" className="text-sm text-red-600">{result.error}</p>}
    </form>
  );
}
