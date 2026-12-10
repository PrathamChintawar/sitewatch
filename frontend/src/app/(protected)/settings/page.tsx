import { redirect } from "next/navigation";
import { auth } from "@/auth";
import { getNotificationPreferences, SitewatchApiError } from "@/lib/api/client";
import { getSitewatchAccessToken } from "@/lib/api/token";
import { SettingsForm } from "./settings-form";
import { DeleteAccount } from "./delete-account";

export default async function SettingsPage() {
  const session = await auth();
  if (!session?.user) redirect("/login");
  const token = await getSitewatchAccessToken();
  if (!token) redirect("/login");
  let preferences: Awaited<ReturnType<typeof getNotificationPreferences>> | null = null;
  let error: string | null = null;
  try { preferences = await getNotificationPreferences(token); } catch (cause) { error = cause instanceof SitewatchApiError ? cause.message : "Could not load notification settings."; }
  return <div className="mx-auto max-w-4xl px-5 py-10 sm:px-8 sm:py-12">
    <header className="mb-8"><p className="text-sm font-medium text-[var(--muted)]">Your account</p><h1 className="mt-1 text-3xl font-semibold tracking-[-.04em]">Profile settings</h1><p className="mt-2 text-sm text-[var(--muted)]">Manage your account details and email preferences.</p></header>
    <div className="space-y-5">
      <section className="rounded-2xl border border-[var(--line)] bg-[var(--surface)] p-6 sm:p-8"><h2 className="font-semibold">Account</h2><p className="mt-1 text-sm text-[var(--muted)]">Email address used for your Sitewatch account.</p><div className="mt-5 flex min-h-11 items-center rounded-lg border border-[var(--line)] bg-[var(--page)] px-4 py-2.5 text-sm text-[var(--ink)]">{session.user.email}</div></section>
      <section className="rounded-2xl border border-[var(--line)] bg-[var(--surface)] p-6 sm:p-8"><h2 className="font-semibold">Notifications</h2><p className="mt-1 text-sm text-[var(--muted)]">Choose whether to receive email alerts and how often they’re grouped.</p>{error ? <p role="alert" className="mt-5 text-sm text-red-600">{error}</p> : preferences && <SettingsForm cadence={preferences.digest_cadence} enabled={preferences.email_notifications_enabled} />}</section>
      <section className="flex flex-col gap-4 rounded-2xl border border-[#ead8d5] bg-[var(--surface)] p-6 sm:flex-row sm:items-center sm:justify-between sm:p-8"><div><h2 className="font-semibold text-[#a44e3c]">Delete account</h2><p className="mt-1 max-w-xl text-sm leading-6 text-[var(--muted)]">Permanently remove your account and all monitors, history, masks, and screenshots.</p></div><DeleteAccount /></section>
    </div>
  </div>;
}
