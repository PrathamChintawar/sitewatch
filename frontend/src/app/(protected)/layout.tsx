import { redirect } from "next/navigation";
import { auth, signOut } from "@/auth";
import { WorkspaceSidebar } from "@/components/workspace-sidebar";
import { SessionActivity } from "@/components/session-activity";
import { getSitewatchAccessToken } from "@/lib/api/token";
import { getUserProfile } from "@/lib/api/client";

async function signOutAction() {
  "use server";
  await signOut({ redirectTo: "/login" });
}

export default async function ProtectedLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  const session = await auth();
  if (!session?.user) redirect("/login");
  let avatarUrl: string | null = null;
  let themePreference: "light" | "dark" | "system" = "system";
  let displayName = session.user.name?.trim() ?? "";
  const token = await getSitewatchAccessToken();
  if (token) {
    try {
      const profile = await getUserProfile(token);
      avatarUrl = profile.avatar_url;
      themePreference = profile.theme_preference;
      displayName = profile.name?.trim() || displayName;
    } catch {
      avatarUrl = null;
    }
  }
  return <><SessionActivity /><WorkspaceSidebar email={session.user.email ?? "Account"} name={displayName} avatarUrl={avatarUrl} themePreference={themePreference} signOutAction={signOutAction}>{children}</WorkspaceSidebar></>;
}
