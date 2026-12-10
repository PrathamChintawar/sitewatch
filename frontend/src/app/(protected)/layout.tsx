import { redirect } from "next/navigation";
import { auth, signOut } from "@/auth";
import { Activity, LogOut } from "lucide-react";
import { Button } from "@/components/ui/button";
import Link from "next/link";
import { ThemeToggle } from "@/components/theme-toggle";

export default async function ProtectedLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  const session = await auth();
  if (!session?.user) redirect("/login");

  return (
    <div className="min-h-screen bg-[#f7f8f6] text-[#172522]">
      <header className="border-b border-[#e7ebe7] bg-white">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-5 sm:px-8">
          <Link href="/dashboard" className="flex items-center gap-2.5 font-semibold tracking-tight"><span className="grid size-8 place-items-center rounded-lg bg-[#102d2a] text-[#d6f36a]"><Activity className="size-4" /></span>sitewatch</Link>
          <nav aria-label="Workspace menu" className="hidden items-center gap-6 text-sm text-[#697570] md:flex"><Link href="/dashboard" className="hover:text-[#172522]">Dashboard</Link><Link href="/monitors/new" className="hover:text-[#172522]">Add monitor</Link></nav>
          <div className="flex items-center gap-3">
            <ThemeToggle />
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
