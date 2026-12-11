"use client";

import { useActionState, useEffect, useRef, useState, useTransition } from "react";
import { useRouter } from "next/navigation";
import { Camera, Pencil, Trash2 } from "lucide-react";
import { UserAvatar } from "@/components/user-avatar";
import { removeAvatarAction, saveAvatarAction, type ProfileActionState } from "./actions";

export function AvatarForm({ hasAvatar, src, initial }: { hasAvatar: boolean; src: string | null; initial: string }) {
  const [state, formAction, pending] = useActionState<ProfileActionState, FormData>(saveAvatarAction, null);
  const [removing, startRemove] = useTransition();
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [overlayVisible, setOverlayVisible] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const router = useRouter();
  const hasPhoto = Boolean(previewUrl || src || hasAvatar);

  useEffect(() => {
    if (!state?.success) return;
    setOverlayVisible(false);
    router.refresh();
  }, [router, state]);

  useEffect(() => {
    if (state?.error) {
      setPreviewUrl(null);
    }
    if (state && inputRef.current) inputRef.current.value = "";
  }, [state]);

  useEffect(() => () => {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
  }, [previewUrl]);

  function removeAvatar() {
    startRemove(async () => {
      const result = await removeAvatarAction();
      if (result?.success) {
        setPreviewUrl(null);
        router.refresh();
      }
    });
  }

  return <div className="flex flex-col items-center gap-2">
    <form action={formAction} className="flex flex-col items-center gap-2">
      <div className="relative">
        <label title={hasPhoto ? "Click photo to change it" : "Add a profile photo"} onMouseEnter={() => setOverlayVisible(true)} onMouseLeave={() => setOverlayVisible(false)} className="relative block cursor-pointer rounded-full outline-none">
          <UserAvatar src={previewUrl ?? src} initial={initial} className="size-14 text-xl" />
          <span aria-hidden="true" className={`absolute inset-0 grid place-items-center rounded-full bg-black/35 text-white backdrop-blur-[2px] transition-opacity ${overlayVisible ? "opacity-100" : "opacity-0"}`}>{hasPhoto ? <Pencil className="size-5" /> : <Camera className="size-5" />}</span>
          <input ref={inputRef} name="avatar" type="file" accept="image/png,image/jpeg,image/gif,image/webp" className="sr-only" required disabled={pending} onChange={(event) => {
            const file = event.currentTarget.files?.[0];
            if (!file) return;
            setPreviewUrl(URL.createObjectURL(file));
            event.currentTarget.form?.requestSubmit();
          }} />
        </label>
        {hasPhoto && <button type="button" aria-label="Delete profile photo" title="Delete profile photo" disabled={removing || pending} onClick={removeAvatar} className="absolute -bottom-1 -right-1 grid size-7 place-items-center rounded-full border-2 border-[var(--surface)] bg-[var(--danger)] text-[var(--danger-foreground)] shadow-sm transition hover:opacity-85 disabled:opacity-60"><Trash2 className="size-3.5" /></button>}
      </div>
    </form>
    {state?.error && <p role="alert" className="max-w-48 text-center text-xs text-[var(--danger-ink)]">{state.error}</p>}
  </div>;
}
