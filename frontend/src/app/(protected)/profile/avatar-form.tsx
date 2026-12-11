"use client";

import { useActionState, useEffect, useTransition } from "react";
import { useRouter } from "next/navigation";
import { Camera } from "lucide-react";
import { UserAvatar } from "@/components/user-avatar";
import { removeAvatarAction, saveAvatarAction, type ProfileActionState } from "./actions";

export function AvatarForm({ hasAvatar, src, initial }: { hasAvatar: boolean; src: string | null; initial: string }) {
  const [state, formAction, pending] = useActionState<ProfileActionState, FormData>(saveAvatarAction, null);
  const [removing, startRemove] = useTransition();
  const router = useRouter();

  useEffect(() => {
    if (state?.success) router.refresh();
  }, [router, state?.success]);

  function removeAvatar() {
    startRemove(async () => {
      const result = await removeAvatarAction();
      if (result?.success) router.refresh();
    });
  }

  return <div className="flex flex-col items-center gap-2">
    <form action={formAction} className="flex flex-col items-center gap-2">
      <div className="relative">
        <UserAvatar src={src} initial={initial} className="size-14 text-xl" />
        <label title="Choose a profile photo" className="absolute -bottom-1 -right-1 grid size-7 cursor-pointer place-items-center rounded-full border-2 border-[var(--surface)] bg-[var(--primary)] text-[var(--primary-foreground)] shadow-sm transition hover:opacity-85">
          <Camera className="size-3.5" />
          <input name="avatar" type="file" accept="image/png,image/jpeg,image/gif,image/webp" className="sr-only" required />
        </label>
      </div>
      <button type="submit" disabled={pending} className="text-xs font-medium text-[var(--primary)] hover:underline disabled:opacity-60">{pending ? "Uploading…" : "Upload photo"}</button>
    </form>
    {hasAvatar && <button type="button" disabled={removing} onClick={removeAvatar} className="text-xs text-[var(--muted)] hover:text-[var(--ink)] disabled:opacity-60">{removing ? "Removing…" : "Remove photo"}</button>}
    {state?.error && <p role="alert" className="max-w-48 text-center text-xs text-[var(--danger-ink)]">{state.error}</p>}
    {state?.success && <p role="status" className="max-w-48 text-center text-xs text-[var(--ring)]">{state.success}</p>}
  </div>;
}
