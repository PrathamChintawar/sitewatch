import Link from "next/link";
import { ArrowDownRight, ArrowRight, ArrowUpRight, Check } from "lucide-react";
import { SiteMenu } from "@/components/site-menu";
import { HomeFeatureRail } from "@/components/home-feature-rail";
import { ComparisonPreview } from "@/components/comparison-preview";
import { HomeScrollStory } from "@/components/home-scroll-story";

export default function HomePage() {
  return <main className="min-h-screen bg-[var(--page)] text-[var(--ink)]">
    <SiteMenu />
    <section className="relative overflow-hidden px-5 pb-24 pt-20 sm:px-8 sm:pb-32 sm:pt-28">
      <div className="pointer-events-none absolute -right-36 -top-52 size-[42rem] rounded-full border border-[var(--line)] opacity-70" /><div className="pointer-events-none absolute -right-8 -top-24 size-[26rem] rounded-full border border-[var(--line)] opacity-70" />
      <div className="relative mx-auto grid max-w-7xl items-center gap-14 lg:grid-cols-[1.05fr_.95fr]">
        <div><p className="inline-flex items-center gap-2 rounded-full border border-[var(--line)] bg-[var(--surface)] px-3.5 py-2 text-xs font-medium text-[var(--muted)]"><span className="size-1.5 rounded-full bg-[var(--ring)]" />A calmer way to keep up with the web</p>
          <h1 className="mt-7 max-w-2xl text-5xl font-semibold leading-[1.04] tracking-[-0.055em] sm:text-6xl lg:text-7xl">Know what changed. <span className="text-[var(--ring)]">Skip the rechecking.</span></h1>
          <p className="mt-6 max-w-xl text-base leading-7 text-[var(--muted)] sm:text-lg sm:leading-8">Compare prices, availability, release notes, policies, and other page content. Sitewatch brings the differences back to you.</p>
          <div className="mt-9 flex flex-wrap items-center gap-3"><Link href="/signup" className="inline-flex h-12 items-center gap-2 rounded-full bg-[var(--primary)] px-6 text-sm font-semibold text-[var(--primary-foreground)] shadow-sm transition hover:opacity-90">Get started <ArrowRight className="size-4" /></Link><Link href="/login" className="inline-flex h-12 items-center gap-2 rounded-full border border-[var(--line)] bg-[var(--surface)] px-6 text-sm font-semibold text-[var(--ink)] transition hover:bg-[var(--page)]">Log in <ArrowUpRight className="size-4" /></Link></div>
          <div className="mt-8 flex flex-wrap gap-2 text-xs">{["Prices", "Stock", "Release notes", "Policies"].map((item) => <span key={item} className="rounded-full border border-[var(--line)] bg-[var(--surface)] px-3 py-1.5 text-[var(--muted)]">{item}</span>)}</div>
        </div>
        <div className="relative mx-auto w-full max-w-xl">
          <div className="absolute -inset-6 rounded-[2.5rem] bg-[radial-gradient(ellipse_at_center,var(--glow),transparent_68%)]" />
          <div className="relative overflow-hidden rounded-[1.6rem] border border-[var(--line)] bg-[var(--surface)] p-5 shadow-[0_30px_100px_-50px_rgba(35,58,91,.22)] sm:p-7">
            <div className="flex items-center justify-between border-b border-[var(--line)] pb-4"><div><p className="text-xs text-[var(--muted)]">YOUR WATCHLIST</p><p className="mt-1 text-sm font-semibold">A few things to keep up with</p></div><span className="rounded-full bg-[var(--accent)] px-3 py-1.5 text-[10px] font-semibold text-[var(--primary)]">3 ACTIVE</span></div>
            <div className="space-y-3 py-4">{[
              ["Northstar", "Product pricing", "$79", "Price updated"],
              ["Fieldnotes", "Release notes", "v2.8", "New version posted"],
              ["Open Ledger", "Terms of service", "Updated 2h ago", "Text changed"],
            ].map(([brand, title, value, note]) => <div key={brand} className="flex items-center gap-3 rounded-xl border border-[var(--line)] bg-[var(--surface)] p-3.5"><span className="grid size-10 shrink-0 place-items-center rounded-xl bg-[var(--accent)] text-[var(--primary)]">{brand.slice(0, 1)}</span><div className="min-w-0 flex-1"><div className="flex items-center justify-between gap-2"><p className="truncate text-xs text-[var(--muted)]">{brand} · {title}</p><span className="text-xs font-semibold">{value}</span></div><p className="mt-1.5 flex items-center gap-1.5 text-[11px] text-[var(--ring)]"><Check className="size-3" />{note}</p></div><ArrowDownRight className="size-4 shrink-0 text-[var(--muted)]/60" /></div>)}</div>
            <div className="rounded-xl bg-[var(--page)] px-4 py-3"><div className="flex items-center justify-between text-[11px]"><span className="font-medium">Last check</span><span className="text-[var(--muted)]">A moment ago</span></div><div className="mt-3 h-1.5 overflow-hidden rounded-full bg-[var(--line)]"><div className="h-full w-[78%] rounded-full bg-[var(--ring)]" /></div></div>
          </div>
          <span className="absolute -bottom-5 -left-4 rounded-xl border border-[var(--line)] bg-[var(--surface)] px-4 py-3 text-xs shadow-lg sm:-left-10"><span className="mb-1 block text-[var(--muted)]">New change found</span><span className="font-semibold">Price: $99 → $79</span></span>
        </div>
      </div>
    </section>
    <section id="compare" className="scroll-mt-20 px-5 pb-20 sm:px-8 sm:pb-24"><div className="mx-auto max-w-7xl">
      <div className="mb-9 max-w-2xl"><p className="text-xs font-semibold uppercase tracking-[.18em] text-[var(--ring)]">What can you compare?</p><h2 className="mt-4 text-3xl font-semibold tracking-[-.04em] sm:text-4xl">From a price tag to a paragraph of fine print.</h2><p className="mt-4 text-sm leading-7 text-[var(--muted)] sm:text-base">If it appears in the page content Sitewatch captures, you can follow how it changes over time.</p></div>
      <ComparisonPreview />
    </div></section>
    <HomeScrollStory />
    <section id="features" className="scroll-mt-20 border-y border-[var(--line)] bg-[var(--surface)] px-5 py-20 sm:px-8 sm:py-24"><div className="mx-auto max-w-7xl">
      <div className="mb-10 flex flex-wrap items-end justify-between gap-5"><div className="max-w-2xl"><p className="text-xs font-semibold uppercase tracking-[.18em] text-[var(--ring)]">What we bring to the table</p><h2 className="mt-4 text-3xl font-semibold tracking-[-.04em] sm:text-4xl">A better way to keep an eye on things.</h2><p className="mt-4 text-sm leading-7 text-[var(--muted)] sm:text-base">From choosing exactly what to watch to seeing the useful changes, Sitewatch keeps the whole loop clear.</p></div><p className="text-xs text-[var(--muted)]">Swipe or use the arrows to explore</p></div>
      <HomeFeatureRail />
    </div></section>
    <section className="px-5 py-20 sm:px-8 sm:py-24"><div className="mx-auto flex max-w-7xl flex-col items-start justify-between gap-7 rounded-[1.75rem] bg-[var(--primary)] px-7 py-10 text-[var(--primary-foreground)] sm:px-12 sm:py-14 md:flex-row md:items-center"><div><p className="text-xs font-medium uppercase tracking-[.18em] opacity-75">Ready when you are</p><h2 className="mt-3 max-w-xl text-3xl font-semibold tracking-[-.04em] sm:text-4xl">Let the next update come to you.</h2><p className="mt-3 text-sm opacity-75">Start your watchlist in just a few minutes.</p></div><Link href="/signup" className="inline-flex h-12 shrink-0 items-center gap-2 rounded-full bg-[var(--primary-foreground)] px-6 text-sm font-semibold text-[var(--primary)] transition hover:opacity-90">Create your account <ArrowRight className="size-4" /></Link></div></section>
    <footer className="border-t border-[var(--line)] px-5 py-7 sm:px-8"><div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 text-xs text-[var(--muted)]"><span>© {new Date().getFullYear()} Sitewatch</span><div className="flex gap-5"><Link href="/login" className="hover:text-[var(--ink)]">Log in</Link><Link href="/signup" className="hover:text-[var(--ink)]">Sign up</Link></div></div></footer>
  </main>;
}
