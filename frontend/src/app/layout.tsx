import type { Metadata } from "next";
import Link from "next/link";
import "leaflet/dist/leaflet.css";
import "leaflet.markercluster/dist/MarkerCluster.css";
import "leaflet.markercluster/dist/MarkerCluster.Default.css";
import NavMenu from "@/components/NavMenu";
import "./globals.css";

export const metadata: Metadata = {
  title: "Road Condition Monitor · DataLab Research Group",
  description: "Road defects (starting with potholes) detected automatically in dashcam footage of Zambian roads",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en-GB">
      <body className="bg-paper text-ink font-sans min-h-screen flex flex-col">
        <nav className="sticky top-0 h-14 shrink-0 bg-ink text-white px-4 sm:px-5 flex items-center gap-3 shadow-sm z-[1000]">
          <Link href="/" className="flex items-center gap-2.5">
            <span className="grid place-items-center w-8 h-8 rounded-lg bg-rust text-white font-bold text-sm">RC</span>
            <span className="font-semibold tracking-tight">Road Condition Monitor</span>
          </Link>
          <span className="hidden lg:inline text-slate-400 text-sm border-l border-slate-700 pl-3 ml-1">
            DataLab Research Group
          </span>
          <NavMenu />
        </nav>
        <main className="flex-1 flex flex-col min-h-0">{children}</main>
      </body>
    </html>
  );
}
