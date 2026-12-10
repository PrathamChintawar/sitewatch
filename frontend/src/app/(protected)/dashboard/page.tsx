import { ArrowUpRight, Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";

export default function DashboardPlaceholder() {
  return (
    <div className="mx-auto max-w-7xl px-5 py-12 sm:px-8 sm:py-16">
      <p className="text-sm font-medium text-[#708078]">Your workspace</p>
      <div className="mt-2 flex flex-wrap items-end justify-between gap-5">
        <div><h1 className="text-3xl font-semibold tracking-[-0.04em]">Welcome to Sitewatch</h1><p className="mt-2 text-[#748079]">Your monitored pages will live here.</p></div>
        <Button disabled className="bg-[#102d2a] text-[#d6f36a]"><Plus className="size-4" />Add a monitor</Button>
      </div>
      <Card className="mt-10 border-dashed border-[#dce3dd] bg-white/70 shadow-none">
        <CardContent className="flex min-h-72 flex-col items-center justify-center px-6 text-center">
          <span className="grid size-12 place-items-center rounded-2xl bg-[#eef3ed] text-[#385950]"><ArrowUpRight className="size-5" /></span>
          <h2 className="mt-5 text-lg font-semibold">Your watchlist is taking shape</h2>
          <p className="mt-2 max-w-sm text-sm leading-6 text-[#78837c]">Once you add a page, Sitewatch will check it on a schedule and let you know when something changes.</p>
          <p className="mt-5 rounded-full bg-[#f1f4f0] px-3 py-1.5 text-xs font-medium text-[#68766e]">Monitor setup is coming next</p>
        </CardContent>
      </Card>
    </div>
  );
}
