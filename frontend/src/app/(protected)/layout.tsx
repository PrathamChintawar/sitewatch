import { redirect } from "next/navigation";
import { auth, signOut } from "@/auth";
import { WorkspaceSidebar } from "@/components/workspace-sidebar";

async function signOutAction() {
  "use server";
  await signOut({ redirectTo: "/login" });
}

export default async function ProtectedLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  const session = await auth();
  if (!session?.user) redirect("/login");
  return <WorkspaceSidebar email={session.user.email ?? "Account"} signOutAction={signOutAction}>{children}</WorkspaceSidebar>;
}
