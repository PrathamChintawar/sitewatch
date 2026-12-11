import { redirect } from "next/navigation";
import { auth, signOut } from "@/auth";
import { WorkspaceSidebar } from "@/components/workspace-sidebar";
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
  let displayName = session.user.name?.trim() ?? "";
  const token = await getSitewatchAccessToken();
  if (token) {
    try {
      const profile = await getUserProfile(token);
      avatarUrl = profile.avatar_url;
      displayName = profile.name?.trim() || displayName;
    } catch {
      avatarUrl = null;
    }
  }
  return <WorkspaceSidebar email={session.user.email ?? "Account"} name={displayName} avatarUrl={avatarUrl} signOutAction={signOutAction}>{children}</WorkspaceSidebar>;
}
