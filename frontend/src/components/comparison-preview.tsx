"use client";

import { useState } from "react";
import { ArrowRight, Check, Minus, Plus } from "lucide-react";

const examples = [
  {
    label: "Price",
    title: "Catch a price change",
    context: "Product page / price selector",
    beforeLabel: "Was",
    before: "$99.00",
    afterLabel: "Now",
    after: "$79.00",
    note: "Price dropped by $20",
    kind: "value",
  },
  {
    label: "Availability",
    title: "Know when stock changes",
    context: "Store listing / availability",
    beforeLabel: "Previous check",
    before: "In stock",
    afterLabel: "Latest check",
    after: "Sold out",
    note: "Availability changed",
    kind: "status",
  },
  {
    label: "Release notes",
    title: "Follow product updates",
    context: "Changelog / full page",
    beforeLabel: "Removed",
    before: "Legacy sync support",
    afterLabel: "Added",
    after: "Team workspaces",
    note: "One addition, one removal",
    kind: "copy",
  },
  {
    label: "Policies",
    title: "Spot policy edits",
    context: "Terms / selected section",
    beforeLabel: "Previous wording",
    before: "Returns accepted within 30 days",
    afterLabel: "New wording",
    after: "Returns accepted within 45 days",
    note: "Return window was extended",
    kind: "copy",
  },
] as const;

export function ComparisonPreview() {
  const [active, setActive] = useState(0);
  const example = examples[active];

  return <div className="grid overflow-hidden rounded-3xl border border-[var(--line)] bg-[var(--surface)] shadow-[0_28px_80px_-55px_rgba(35,58,91,.22)] lg:grid-cols-[.85fr_1.15fr]">
    <div className="flex flex-col justify-between border-b border-[var(--line)] p-6 sm:p-8 lg:border-b-0 lg:border-r lg:p-10">
      <div>
        <p className="text-xs font-semibold uppercase tracking-[.16em] text-[var(--ring)]">A few things worth watching</p>
        <h3 className="mt-4 text-2xl font-semibold tracking-[-.035em] sm:text-3xl">{example.title}</h3>
        <p className="mt-3 text-sm leading-6 text-[var(--muted)]">Sitewatch compares page snapshots and brings changed text and values into focus, so you can review the update without starting over.</p>
        <div className="mt-7 flex flex-wrap gap-2">
          {["Prices", "Availability", "Product specs", "Release notes", "Documentation", "Terms & policies", "Job listings", "Event pages"].map((item) => <span key={item} className="rounded-full border border-[var(--line)] bg-[var(--page)] px-3 py-1.5 text-xs text-[var(--muted)]">{item}</span>)}
        </div>
      </div>
      <p className="mt-8 flex items-center gap-2 text-xs font-medium text-[var(--ring)]"><Check className="size-4" />Watch a full page or focus on a CSS selector</p>
    </div>

    <div className="min-w-0 p-5 sm:p-8 lg:p-10">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div><p className="text-[10px] font-semibold uppercase tracking-[.16em] text-[var(--muted)]">Example change</p><p className="mt-1 text-xs text-[var(--muted)]">{example.context}</p></div>
        <div className="flex rounded-full border border-[var(--line)] bg-[var(--page)] p-1" role="tablist" aria-label="Compare different page updates">
          {examples.map((item, index) => <button key={item.label} type="button" role="tab" aria-selected={active === index} onClick={() => setActive(index)} className={`rounded-full px-3 py-1.5 text-xs transition ${active === index ? "bg-[var(--surface)] font-semibold text-[var(--ink)] shadow-sm" : "text-[var(--muted)] hover:text-[var(--ink)]"}`}>{item.label}</button>)}
        </div>
      </div>

      <div className="mt-6 grid gap-3 sm:grid-cols-[1fr_auto_1fr] sm:items-stretch">
        <div className="rounded-2xl border border-[var(--line)] bg-[var(--page)] p-4 sm:p-5">
          <p className="text-[10px] font-semibold uppercase tracking-[.12em] text-[var(--muted)]">{example.beforeLabel}</p>
          <p className={`mt-5 text-lg font-semibold leading-snug ${example.kind === "copy" && active === 2 ? "line-through decoration-[#bd8c7c]" : ""}`}>{example.before}</p>
          <p className="mt-5 inline-flex items-center gap-1.5 text-[11px] text-[var(--muted)]"><Minus className="size-3" />Previous snapshot</p>
        </div>
        <span className="grid size-9 place-items-center justify-self-center self-center rounded-full border border-[var(--line)] bg-[var(--surface)] text-[var(--muted)]"><ArrowRight className="size-4" /></span>
        <div className="rounded-2xl border border-[var(--line)] bg-[var(--accent)] p-4 sm:p-5">
          <p className="text-[10px] font-semibold uppercase tracking-[.12em] text-[var(--ring)]">{example.afterLabel}</p>
          <p className="mt-5 text-lg font-semibold leading-snug text-[var(--ink)]">{example.after}</p>
          <p className="mt-5 inline-flex items-center gap-1.5 text-[11px] font-medium text-[var(--ring)]"><Plus className="size-3" />{example.note}</p>
        </div>
      </div>
      <p className="mt-4 text-xs leading-5 text-[var(--muted)]">Illustrative examples. What Sitewatch detects depends on the page and the content it exposes.</p>
    </div>
  </div>;
}
