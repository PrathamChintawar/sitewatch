"use client";

import { useState } from "react";
import { Images } from "lucide-react";

export function VisualComparison({ monitorId, checkId }: { monitorId: string; checkId: string }) {
  const [opened, setOpened] = useState(false);
  const [previousUnavailable, setPreviousUnavailable] = useState(false);
  const [currentUnavailable, setCurrentUnavailable] = useState(false);
  const base = `/api/monitors/${encodeURIComponent(monitorId)}/checks/${encodeURIComponent(checkId)}/screenshot`;

  return (
    <details className="mt-5 border-t border-[#edf0ed] pt-4" onToggle={(event) => setOpened(event.currentTarget.open)}>
      <summary className="flex w-fit cursor-pointer list-none items-center gap-2 rounded-lg px-2 py-1.5 text-sm font-medium text-[#42644f] hover:bg-[#f4f7f3] [&::-webkit-details-marker]:hidden">
        <Images className="size-4" />Show visual differences
      </summary>
      {opened && (
        <div className="mt-3">
          <p className="mb-3 text-xs text-[#78837c]">Compare the screenshots from this check and the previous successful check.</p>
          {previousUnavailable ? (
            <p className="rounded-lg border border-dashed border-[#dce3dd] bg-[#f8faf8] px-4 py-5 text-sm text-[#78837c]">A previous screenshot is not available for this change. Screenshots are kept from successful browser checks.</p>
          ) : (
            <div className="grid gap-3 md:grid-cols-2">
              {(["previous", "current"] as const).map((version) => {
                const unavailable = version === "current" ? currentUnavailable : false;
                return <figure key={version} className="overflow-hidden rounded-xl border border-[#e4e9e4] bg-[#f7f9f7]">
                  <figcaption className="border-b border-[#e4e9e4] px-3.5 py-2 text-xs font-semibold uppercase tracking-wide text-[#69766e]">{version === "previous" ? "Previous check" : "This check"}</figcaption>
                  {unavailable ? <p className="px-3.5 py-5 text-sm text-[#78837c]">Screenshot unavailable for this check.</p> : <img
                    src={`${base}?version=${version}`}
                    alt={`${version === "previous" ? "Previous" : "Current"} page screenshot`}
                    loading="lazy"
                    className="max-h-[560px] w-full bg-white object-contain object-top"
                    onError={() => version === "previous" ? setPreviousUnavailable(true) : setCurrentUnavailable(true)}
                  />}
                </figure>;
              })}
            </div>
          )}
        </div>
      )}
    </details>
  );
}
