"use client";

import { useEffect, useRef, useState } from "react";
import { ArrowDown, Bell, Check, Clock3, Code2, Globe2, Plus, Search, ShieldAlert } from "lucide-react";

const scenes = [
  {
    eyebrow: "01 / Compare page checks",
    title: "Catch changes in the details you care about.",
    body: "Sitewatch compares each scheduled check with the last snapshot. Follow prices, availability, product copy, release notes, and policy wording without rereading the whole page.",
    points: ["Price and availability changes side by side", "Added, removed, and edited text highlighted", "Earlier checks kept in page history"],
  },
  {
    eyebrow: "02 / Keep your pages together",
    title: "See every monitored page and its status in one place.",
    body: "Check the schedule, last run, and next run for each page. Sitewatch also shows when a page is healthy, blocked, broken, or paused.",
    points: ["Your chosen check schedule", "Last check and next check at a glance", "Run now, pause, edit, or remove a monitor"],
  },
  {
    eyebrow: "03 / Choose what reaches you",
    title: "Get alerts for the changes you care about.",
    body: "Add a keyword, pattern, or number threshold as a trigger. Choose separately whether to receive page-change emails and monitor-status emails.",
    points: ["Keyword and pattern triggers", "Number thresholds", "Hourly or daily email digests"],
  },
];

function DiffMock() {
  return <div className="overflow-hidden rounded-2xl border border-[var(--line)] bg-[var(--surface)] shadow-[0_30px_80px_-55px_rgba(35,58,91,.22)]">
    <div className="flex items-center justify-between border-b border-[var(--line)] px-5 py-4"><div><p className="text-xs font-semibold">Product page</p><p className="mt-1 text-[10px] text-[var(--muted)]">Checked just now Â· 3 changes</p></div><span className="rounded-full bg-[var(--accent)] px-2.5 py-1 text-[10px] font-semibold text-[var(--primary)]">Change found</span></div>
    <div className="grid grid-cols-2 border-b border-[var(--line)] text-[10px] font-semibold uppercase tracking-[.12em] text-[var(--muted)]"><span className="px-5 py-3">Previous</span><span className="border-l border-[var(--line)] px-5 py-3">Current</span></div>
    <div className="grid grid-cols-2 font-mono text-xs leading-6">
      <div className="space-y-3 p-5"><p className="text-[10px] text-[var(--muted)]">PRICE</p><p>$<span className="rounded bg-[#f7e9e5] px-1 text-[#955747] line-through">99</span>.00</p><p className="text-[10px] text-[var(--muted)]">AVAILABILITY</p><p>In stock</p><p className="text-[10px] text-[var(--muted)]">DETAILS</p><p>Ships in <span className="rounded bg-[#f7e9e5] px-1 text-[#955747] line-through">2</span> days</p></div>
      <div className="space-y-3 border-l border-[var(--line)] p-5"><p className="text-[10px] text-[var(--muted)]">PRICE</p><p>$<span className="rounded bg-[var(--accent)] px-1 text-[var(--primary)]">79</span>.00</p><p className="text-[10px] text-[var(--muted)]">AVAILABILITY</p><p>In stock</p><p className="text-[10px] text-[var(--muted)]">DETAILS</p><p>Ships in <span className="rounded bg-[var(--accent)] px-1 text-[var(--primary)]">4</span> days</p></div>
    </div>
    <div className="flex items-center gap-2 border-t border-[var(--line)] bg-[var(--page)] px-5 py-3 text-[11px] text-[var(--muted)]"><Search className="size-3.5" />Review the exact text and values that changed.</div>
  </div>;
}

function WatchlistMock() {
  const rows = [
    { name: "Northstar", url: "northstar.example/pricing", detail: "Every 1 hour", status: "Healthy", icon: Globe2 },
    { name: "Fieldnotes", url: "fieldnotes.example/updates", detail: "Every 6 hours", status: "Healthy", icon: Globe2 },
    { name: "Open Ledger", url: "openledger.example/terms", detail: "Every 1 day", status: "Blocked", icon: ShieldAlert },
  ];
  return <div className="overflow-hidden rounded-2xl border border-[var(--line)] bg-[var(--surface)] shadow-[0_30px_80px_-55px_rgba(35,58,91,.22)]">
    <div className="flex items-end justify-between border-b border-[var(--line)] px-5 py-4"><div><p className="text-xs font-semibold">Your watchlist</p><p className="mt-1 text-[10px] text-[var(--muted)]">Pages youâ€™re keeping an eye on</p></div><span className="inline-flex items-center gap-1 text-[10px] font-medium text-[var(--ring)]"><Plus className="size-3" />Add page</span></div>
    <div className="divide-y divide-[var(--line)]">{rows.map(({ name, url, detail, status, icon: Icon }) => <div key={name} className="flex items-center gap-3 px-5 py-4"><span className="grid size-9 shrink-0 place-items-center rounded-xl bg-[var(--page)] text-[var(--ring)]"><Icon className="size-4" /></span><div className="min-w-0 flex-1"><p className="text-xs font-semibold">{name}</p><p className="mt-1 truncate text-[10px] text-[var(--muted)]">{url}</p></div><div className="hidden text-right sm:block"><p className="inline-flex items-center gap-1 text-[10px] text-[var(--muted)]"><Clock3 className="size-3" />{detail}</p><p className={`mt-1 text-[10px] ${status === "Blocked" ? "text-[#8b704c]" : "text-[var(--ring)]"}`}>{status}</p></div></div>)}</div>
    <div className="flex items-center justify-between bg-[var(--page)] px-5 py-3 text-[10px] text-[var(--muted)]"><span>3 pages Â· 1 needs attention</span><span>View watchlist <ArrowDown className="ml-1 inline size-3 -rotate-90" /></span></div>
  </div>;
}

function AlertsMock() {
  return <div className="mx-auto max-w-lg rounded-2xl border border-[var(--line)] bg-[var(--surface)] p-5 shadow-[0_30px_80px_-55px_rgba(35,58,91,.22)] sm:p-7">
    <div className="flex items-center gap-3 border-b border-[var(--line)] pb-5"><span className="grid size-10 place-items-center rounded-xl bg-[var(--page)] text-[var(--ring)]"><Bell className="size-5" /></span><div><p className="text-sm font-semibold">Alert preferences</p><p className="mt-1 text-[11px] text-[var(--muted)]">Choose which updates reach your inbox.</p></div></div>
    <div className="divide-y divide-[var(--line)]">
      {[["Change alerts", true], ["Monitor status alerts", false]].map(([label, on]) => <div key={String(label)} className="flex items-center justify-between gap-4 py-4"><span><span className="block text-xs font-medium">{label}</span><span className="mt-1 block text-[10px] text-[var(--muted)]">{label === "Change alerts" ? "Page content updates" : "Blocked or broken checks"}</span></span><span className={`relative h-5 w-9 rounded-full ${on ? "bg-[var(--primary)]" : "bg-[var(--line)]"}`}><span className={`absolute top-0.5 size-4 rounded-full bg-[var(--primary-foreground)] shadow-sm ${on ? "left-[18px]" : "left-0.5"}`} /></span></div>)}
    </div>
    <div className="mt-2 rounded-xl bg-[var(--page)] p-4"><p className="flex items-center gap-2 text-[10px] font-semibold uppercase tracking-[.1em] text-[var(--muted)]"><Code2 className="size-3.5" />Example trigger</p><p className="mt-3 text-xs">Notify me when <span className="rounded bg-[var(--accent)] px-1.5 py-1 font-medium text-[var(--primary)]">price</span> falls below <span className="font-semibold">$80</span></p></div>
    <div className="mt-4 flex items-center justify-between text-[10px] text-[var(--muted)]"><span>Email digest</span><span className="font-medium text-[var(--ink)]">Hourly <ArrowDown className="ml-1 inline size-3" /></span></div>
  </div>;
}

const previews = [DiffMock, WatchlistMock, AlertsMock];

export function HomeScrollStory() {
  const [active, setActive] = useState(0);
  const sceneRefs = useRef<Array<HTMLElement | null>>([]);
  const scrollAreaRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    const scrollArea = scrollAreaRef.current;
    if (!scrollArea) return;

    const updateActiveScene = () => {
      const areaBounds = scrollArea.getBoundingClientRect();
      const isInternallyScrollable = scrollArea.scrollHeight > scrollArea.clientHeight + 1;
      const centerY = isInternallyScrollable
        ? areaBounds.top + scrollArea.clientHeight / 2
        : window.innerHeight / 2;
      let closestIndex = 0;
      let closestDistance = Number.POSITIVE_INFINITY;

      sceneRefs.current.forEach((scene, index) => {
        if (!scene) return;
        const bounds = scene.getBoundingClientRect();
        const distance = Math.abs((bounds.top + bounds.bottom) / 2 - centerY);
        if (distance < closestDistance) {
          closestDistance = distance;
          closestIndex = index;
        }
      });

      setActive((current) => current === closestIndex ? current : closestIndex);
    };

    let frame = 0;
    const scheduleUpdate = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(updateActiveScene);
    };

    scrollArea.addEventListener("scroll", scheduleUpdate, { passive: true });
    window.addEventListener("scroll", scheduleUpdate, { passive: true });
    window.addEventListener("resize", scheduleUpdate);
    scheduleUpdate();

    return () => {
      cancelAnimationFrame(frame);
      scrollArea.removeEventListener("scroll", scheduleUpdate);
      window.removeEventListener("scroll", scheduleUpdate);
      window.removeEventListener("resize", scheduleUpdate);
    };
  }, []);

  const Preview = previews[active];
  return <>
    <section id="how-it-works" className="scroll-mt-20 bg-[var(--page)] px-5 py-10 sm:px-8 sm:py-12">
      <div className="mx-auto max-w-[90rem] text-center"><p className="text-xs font-semibold uppercase tracking-[.18em] text-[var(--ring)]">From check to useful update</p><h2 className="mt-4 text-3xl font-semibold tracking-[-.04em] sm:text-4xl">A closer look at what Sitewatch does.</h2></div>
    </section>
    <section ref={scrollAreaRef} className="border-y border-[#d8e1ef] bg-[#edf3fc] px-5 py-4 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden sm:px-8 sm:py-6 lg:h-[80vh] lg:overflow-y-auto">
      <div className="mx-auto max-w-[90rem]">
        <div className="grid items-start gap-8 lg:grid-cols-[.7fr_1.3fr] lg:gap-12">
          <div className="border-l-2 border-[var(--ring)] lg:space-y-0">{scenes.map((scene, index) => {
            const ScenePreview = previews[index];
            return <article key={scene.eyebrow} ref={(element) => { sceneRefs.current[index] = element; }} data-story-index={index} className="flex min-h-[54vh] scroll-mt-28 flex-col justify-center py-8 pl-6 sm:pl-8 lg:!h-[80vh] lg:!min-h-[80vh] lg:!max-h-[80vh]">
              <div className="mb-6 w-full lg:hidden"><ScenePreview /></div>
              <p className="text-xs font-semibold uppercase tracking-[.15em] text-[var(--ring)]">{scene.eyebrow}</p><h3 className="mt-3 max-w-lg text-2xl font-semibold leading-tight tracking-[-.035em] sm:text-3xl">{scene.title}</h3><p className="mt-3 max-w-lg text-sm leading-7 text-[var(--muted)]">{scene.body}</p>
              <ul className="mt-4 space-y-2">{scene.points.map((point) => <li key={point} className="flex items-center gap-2.5 text-xs text-[var(--ink)]"><Check className="size-4 shrink-0 text-[var(--ring)]" />{point}</li>)}</ul>
            </article>;
          })}</div>
          <div className="hidden lg:sticky lg:top-4 lg:flex lg:h-[72vh] lg:self-start lg:items-center"><div className="max-h-[72vh] w-full overflow-y-auto"><Preview /></div></div>
        </div>
        <div className="mt-8 flex items-center gap-2 lg:hidden" aria-label={`Step ${active + 1} of ${scenes.length}`}>{scenes.map((scene, index) => <span key={scene.eyebrow} className={`h-1.5 rounded-full transition-all ${active === index ? "w-8 bg-[var(--primary)]" : "w-1.5 bg-[var(--line)]"}`} />)}</div>
      </div>
    </section>
  </>;
}
