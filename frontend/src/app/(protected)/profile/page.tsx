import { redirect } from "next/navigation";
import { auth } from "@/auth";
import { DeleteAccount } from "@/app/(protected)/settings/delete-account";
import { SettingsForm } from "@/app/(protected)/settings/settings-form";
import { getNotificationPreferences, getUserProfile, SitewatchApiError } from "@/lib/api/client";
import { getSitewatchAccessToken } from "@/lib/api/token";
import { ProfileForm } from "./profile-form";
import Link from "next/link";
import { DisplayPreferences } from "./display-preferences";
import { AvatarForm } from "./avatar-form";

export default async function ProfilePage() {
  const session = await auth();
  if (!session?.user) redirect("/login");
  const token = await getSitewatchAccessToken();
  if (!token) redirect("/login");

  let profile: Awaited<ReturnType<typeof getUserProfile>> | null = null;
  let preferences: Awaited<ReturnType<typeof getNotificationPreferences>> | null = null;
  let error: string | null = null;
  try {
    [profile, preferences] = await Promise.all([
      getUserProfile(token),
      getNotificationPreferences(token),
    ]);
  } catch (cause) {
    error = cause instanceof SitewatchApiError ? cause.message : "Could not load your profile.";
  }

  const name = profile?.name ?? "";
  const initial = (name || profile?.email || session.user.email || "S").slice(0, 1).toUpperCase();
  const joined = profile?.created_at
    ? new Intl.DateTimeFormat("en", { dateStyle: "long" }).format(new Date(profile.created_at))
    : null;

  return <div className="mx-auto max-w-5xl px-5 py-8 sm:px-8 sm:py-10">
    <header className="border-b border-[var(--line)] pb-5"><h1 className="text-xl font-semibold tracking-[-.02em]">Profile</h1></header>
    {error && <p role="alert" className="mb-5 rounded-xl border border-[#efd9d4] bg-[#fff8f6] px-4 py-3 text-sm text-[#9d4c3b]">{error}</p>}
    <section className="flex items-center gap-4 border-b border-[var(--line)] py-6 sm:py-7">
      <AvatarForm hasAvatar={Boolean(profile?.avatar_url)} src={profile?.avatar_url ?? null} initial={initial} />
      <div className="min-w-0"><h2 className="truncate text-lg font-semibold">{name || "Add your name"}</h2><p className="mt-1 truncate text-sm text-[var(--muted)]">{profile?.email ?? session.user.email}</p>{joined && <p className="mt-1 text-xs text-[var(--muted)]">Member since {joined}</p>}</div>
    </section>
    <section className="border-b border-[var(--line)] py-6 sm:py-7">
        <h2 className="font-semibold">User details</h2>
        <ProfileForm name={name} />
        <div className="mt-4 grid max-w-3xl gap-4 sm:grid-cols-2"><div><p className="text-xs text-[var(--muted)]">Email address</p><div className="mt-2 flex min-h-10 items-center rounded-md border border-[var(--line)] bg-[var(--page)] px-3 text-sm">{profile?.email ?? session.user.email}</div></div></div>
    </section>
    <section className="flex flex-col gap-4 border-b border-[var(--line)] py-6 sm:flex-row sm:items-center sm:justify-between sm:py-7"><div><h2 className="font-semibold">Password</h2><p className="mt-1 text-sm text-[var(--muted)]">Set a password or change the one you use to sign in.</p></div><Link href="/profile/reset-password" className="inline-flex h-10 items-center justify-center rounded-lg border border-[var(--line)] bg-[var(--surface)] px-4 text-sm font-medium text-[var(--ink)] transition hover:bg-[var(--page)]">Reset password</Link></section>
    <section className="border-b border-[var(--line)] py-6 sm:py-7"><h2 className="font-semibold">Display</h2><p className="mt-1 text-sm text-[var(--muted)]">Theme is saved to your account. Compact mode is saved in this browser.</p><DisplayPreferences savedTheme={profile?.theme_preference ?? "system"} /></section>
    <section className="border-b border-[var(--line)] py-6 sm:py-7"><h2 className="font-semibold">Email preferences</h2><p className="mt-1 text-sm text-[var(--muted)]">Choose which monitor alerts you receive and how often change emails are grouped.</p>{preferences && <SettingsForm cadence={preferences.digest_cadence} changeAlertsEnabled={preferences.change_alerts_enabled} statusAlertsEnabled={preferences.status_alerts_enabled} />}</section>
    <section className="flex flex-col gap-4 py-6 sm:flex-row sm:items-center sm:justify-between sm:py-7"><div><h2 className="font-semibold text-[var(--danger-ink)]">Delete account</h2><p className="mt-1 max-w-xl text-sm leading-6 text-[var(--muted)]">Permanently remove your account, monitors, history, masks, and screenshots.</p></div><DeleteAccount /></section>
  </div>;
}
