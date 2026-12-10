import { Card, CardContent } from "@/components/ui/card";

export default function DashboardLoading() {
  return (
    <div aria-label="Loading monitors" className="mx-auto max-w-7xl px-5 py-9 sm:px-8 sm:py-12">
      <div className="flex items-end justify-between gap-5"><div className="space-y-3"><div className="h-4 w-28 animate-pulse rounded bg-[#e8ede8]" /><div className="h-9 w-52 animate-pulse rounded bg-[#e8ede8]" /><div className="h-4 w-72 animate-pulse rounded bg-[#edf0ed]" /></div><div className="h-10 w-36 animate-pulse rounded-lg bg-[#e2e9e2]" /></div>
      <div className="mt-10 space-y-3">{Array.from({ length: 4 }, (_, index) => <Card key={index} className="border-[#e7ebe7] bg-white shadow-none"><CardContent className="flex items-center gap-4 p-5"><span className="size-10 animate-pulse rounded-xl bg-[#edf1ec]" /><div className="flex-1 space-y-2"><div className="h-4 w-40 animate-pulse rounded bg-[#e8ede8]" /><div className="h-3 w-64 animate-pulse rounded bg-[#edf0ed]" /></div><span className="h-7 w-24 animate-pulse rounded-full bg-[#edf1ec]" /></CardContent></Card>)}</div>
    </div>
  );
}
