import { redirect } from "next/navigation";
import { Activity, ArrowUpRight, Globe2, ShieldCheck } from "lucide-react";
import { auth } from "@/auth";
import { Card, CardContent } from "@/components/ui/card";
import { GoogleSignInButton } from "./google-sign-in-button";

export default async function LoginPage() {
  const session = await auth();
  if (session) redirect("/dashboard");

  return (
    <main className="grid min-h-screen bg-[#f7f8f6] lg:grid-cols-[1.08fr_0.92fr]">
      <section className="relative hidden overflow-hidden bg-[#102d2a] px-12 py-10 text-white lg:flex lg:flex-col lg:justify-between xl:px-20">
        <div className="absolute -right-28 top-16 size-[32rem] rounded-full border border-white/10" />
        <div className="absolute -right-4 top-40 size-[23rem] rounded-full border border-white/10" />
        <div className="relative flex items-center gap-3">
          <span className="grid size-10 place-items-center rounded-xl bg-[#d6f36a] text-[#102d2a]"><Activity className="size-5" /></span>
          <span className="text-lg font-semibold tracking-tight">sitewatch</span>
        </div>
        <div className="relative max-w-xl pb-12">
          <p className="mb-5 text-sm font-medium uppercase tracking-[0.2em] text-[#d6f36a]">The web, kept in view</p>
          <h1 className="text-5xl font-semibold leading-[1.08] tracking-[-0.045em] xl:text-6xl">Know when the pages you care about change.</h1>
          <p className="mt-6 max-w-md text-lg leading-8 text-white/65">A quieter way to keep tabs on the details that matter.</p>
          <div className="mt-12 flex gap-3 text-sm text-white/75">
            <span className="flex items-center gap-2 rounded-full border border-white/15 px-4 py-2"><Globe2 className="size-4 text-[#d6f36a]" />Any public page</span>
            <span className="flex items-center gap-2 rounded-full border border-white/15 px-4 py-2"><ShieldCheck className="size-4 text-[#d6f36a]" />Private by default</span>
          </div>
        </div>
        <p className="relative text-xs text-white/40">Stay a step ahead of the next update.</p>
      </section>

      <section className="flex min-h-screen items-center justify-center px-5 py-12 sm:px-10">
        <div className="w-full max-w-md">
          <div className="mb-10 flex items-center gap-3 lg:hidden">
            <span className="grid size-10 place-items-center rounded-xl bg-[#102d2a] text-[#d6f36a]"><Activity className="size-5" /></span>
            <span className="text-lg font-semibold tracking-tight text-[#102d2a]">sitewatch</span>
          </div>
          <div className="mb-8">
            <p className="mb-3 text-sm font-medium text-[#738079]">Welcome to Sitewatch</p>
            <h2 className="text-3xl font-semibold tracking-[-0.04em] text-[#172522]">Sign in to your workspace</h2>
            <p className="mt-3 text-sm leading-6 text-[#697570]">Pick up where you left off and keep an eye on the pages that matter.</p>
          </div>
          <Card className="border-[#e5e9e5] bg-white shadow-[0_18px_60px_-36px_rgba(20,42,35,0.24)]">
            <CardContent className="space-y-6 p-6 sm:p-8">
              <GoogleSignInButton />
              <div className="flex items-center gap-3 text-xs text-[#a1aaa4]"><span className="h-px flex-1 bg-[#e9ece9]" /><span>SECURE SIGN IN</span><span className="h-px flex-1 bg-[#e9ece9]" /></div>
              <p className="text-center text-xs leading-5 text-[#87918b]">By continuing, you agree to use Sitewatch responsibly and only monitor pages you are permitted to access.</p>
            </CardContent>
          </Card>
          <div className="mt-8 flex items-center justify-center gap-1.5 text-xs text-[#98a19b]"><ShieldCheck className="size-3.5" /> Your sign-in is protected by Google <ArrowUpRight className="size-3" /></div>
        </div>
      </section>
    </main>
  );
}
