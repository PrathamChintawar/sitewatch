"use client";

import { useEffect, useState } from "react";

export function UserAvatar({ src, initial, className = "" }: { src: string | null; initial: string; className?: string }) {
  const [failed, setFailed] = useState(false);

  useEffect(() => setFailed(false), [src]);

  return <span className={`grid shrink-0 place-items-center overflow-hidden rounded-full bg-[var(--avatar-bg)] font-semibold uppercase text-[var(--avatar-ink)] ${className}`}>
    {src && !failed ? <>
      {/* eslint-disable-next-line @next/next/no-img-element -- Same-origin avatar endpoint requires the signed-in session. */}
      <img src={src} alt="" className="size-full object-cover" onError={() => setFailed(true)} />
    </> : <span aria-hidden="true">{initial}</span>}
  </span>;
}
