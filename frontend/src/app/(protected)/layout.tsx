import { redirect } from "next/navigation";
import { auth, signOut } from "@/auth";
import { Activity, LogOut } from "lucide-react";
import { Button } from "@/components/ui/button";

export default async function ProtectedLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  const session = await auth();
  if (!session?.user) redirect("/login");

  return (
    <div className="min-h-screen bg-[#f7f8f6] text-[#172522]">
      <header className="border-b border-[#e7ebe7] bg-white">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-5 sm:px-8">
          <a href="/dashboard" className="flex items-center gap-2.5 font-semibold tracking-tight"><span className="grid size-8 place-items-center rounded-lg bg-[#102d2a] text-[#d6f36a]"><Activity className="size-4" /></span>sitewatch</a>
          <div className="flex items-center gap-4">
            <span className="hidden text-sm text-[#697570] sm:block">{session.user.email}</span>
            <form action={async () => { "use server"; await signOut({ redirectTo: "/login" }); }}>
              <Button type="submit" variant="ghost" size="icon" aria-label="Sign out" className="text-[#697570]"><LogOut className="size-4" /></Button>
            </form>
          </div>
        </div>
      </header>
      <main>{children}</main>
    </div>
  );
}
