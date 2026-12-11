import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Sitewatch — Keep an eye on what changes",
  description: "Monitor the pages that matter to you.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en" suppressHydrationWarning><head><script src="/theme-init.js" /></head><body>{children}</body></html>;
}
