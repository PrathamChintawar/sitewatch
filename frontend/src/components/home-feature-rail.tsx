"use client";

import { useRef, useState } from "react";
import { ArrowLeft, ArrowRight, Bell, Code2, Eye, ScanSearch } from "lucide-react";

const features = [
  {
    icon: Eye,
    title: "Choose what matters",
    body: "Track prices, stock labels, product specifications, job posts, policies, or anything else written on a page. Watch the whole page or narrow it to a CSS selector.",
    outcome: "Fewer pages to revisit by hand",
    number: "01",
  },
  {
    icon: Code2,
    title: "Handle pages that need a browser",
    body: "Some pages fill in their content after loading. Enable JavaScript rendering so Sitewatch can capture the finished page and compare it.",
    outcome: "Coverage for dynamic pages",
    number: "02",
  },
  {
    icon: ScanSearch,
    title: "See the difference at a glance",
    body: "See what was added, removed, or edited, with word-level highlights and nearby context to make the difference easy to scan.",
    outcome: "Less rereading, more signal",
    number: "03",
  },
  {
    icon: Bell,
    title: "Get the alerts you want",
    body: "Set keyword or number-threshold rules. Turn page-change and monitor-status emails on or off separately, then choose an hourly or daily digest.",
    outcome: "Updates on your terms",
    number: "04",
  },
];

export function HomeFeatureRail() {
  const railRef = useRef<HTMLDivElement>(null);
  const [active, setActive] = useState(0);

  function updateActive() {
    const rail = railRef.current;
    if (!rail) return;
    const card = rail.querySelector<HTMLElement>("[data-feature-card]");
    if (!card) return;
    const step = card.offsetWidth + Number.parseFloat(getComputedStyle(rail).columnGap || "0");
    setActive(Math.min(features.length - 1, Math.round(rail.scrollLeft / step)));
  }

  function moveTo(index: number) {
    const rail = railRef.current;
    const card = rail?.querySelector<HTMLElement>("[data-feature-card]");
    if (!rail || !card) return;
    const step = card.offsetWidth + Number.parseFloat(getComputedStyle(rail).columnGap || "0");
    rail.scrollTo({ left: index * step, behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
    setActive(index);
  }

  return <div>
    <div ref={railRef} onScroll={updateActive} role="group" aria-label="Sitewatch features" className="-mx-5 flex snap-x snap-mandatory gap-4 overflow-x-auto px-5 pb-5 [scrollbar-width:thin] sm:-mx-8 sm:px-8 lg:-mx-0 lg:px-0">
      {features.map(({ icon: Icon, title, body, outcome, number }) => <article key={number} data-feature-card className="w-[min(84vw,390px)] shrink-0 snap-start rounded-2xl border border-[var(--line)] bg-[var(--page)] p-6 sm:p-7">
        <div className="flex items-center justify-between"><span className="grid size-11 place-items-center rounded-xl bg-[var(--surface)] text-[var(--ring)]"><Icon className="size-5" /></span><span className="font-mono text-xs text-[var(--muted)]">{number} / 04</span></div>
        <h3 className="mt-8 text-lg font-semibold tracking-tight">{title}</h3>
        <p className="mt-3 min-h-20 text-sm leading-6 text-[var(--muted)]">{body}</p>
        <p className="mt-6 border-t border-[var(--line)] pt-4 text-xs font-semibold text-[var(--ring)]">{outcome}</p>
      </article>)}
    </div>
    <div className="mt-3 flex items-center justify-between gap-5">
      <div className="flex items-center gap-2" aria-label={`Feature ${active + 1} of ${features.length}`}>
        {features.map((feature, index) => <button key={feature.number} type="button" onClick={() => moveTo(index)} aria-label={`Show feature ${index + 1}: ${feature.title}`} aria-current={active === index ? "step" : undefined} className={`h-1.5 rounded-full transition-all ${active === index ? "w-8 bg-[var(--primary)]" : "w-1.5 bg-[var(--line)] hover:bg-[var(--ring)]"}`} />)}
      </div>
      <div className="flex gap-2">
        <button type="button" onClick={() => moveTo(Math.max(0, active - 1))} disabled={active === 0} aria-label="Previous feature" className="grid size-10 place-items-center rounded-full border border-[var(--line)] text-[var(--ink)] transition hover:bg-[var(--surface)] disabled:cursor-not-allowed disabled:opacity-40"><ArrowLeft className="size-4" /></button>
        <button type="button" onClick={() => moveTo(Math.min(features.length - 1, active + 1))} disabled={active === features.length - 1} aria-label="Next feature" className="grid size-10 place-items-center rounded-full border border-[var(--line)] text-[var(--ink)] transition hover:bg-[var(--surface)] disabled:cursor-not-allowed disabled:opacity-40"><ArrowRight className="size-4" /></button>
      </div>
    </div>
  </div>;
}
