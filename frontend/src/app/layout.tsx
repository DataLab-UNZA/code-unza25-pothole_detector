import type { Metadata } from "next";
import Link from "next/link";
import "leaflet/dist/leaflet.css";
import "leaflet.markercluster/dist/MarkerCluster.css";
import "leaflet.markercluster/dist/MarkerCluster.Default.css";
import NavMenu from "@/components/NavMenu";
import Analytics from "@/components/Analytics";
import { LIVE_URL, STATIC_MODE } from "@/lib/api";
import "./globals.css";

export const metadata: Metadata = {
  title: "Road Condition Monitor · DataLab Research Group",
  description: "Road defects (starting with potholes) detected automatically in dashcam footage of Zambian roads",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en-GB">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="" />
        <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Montserrat:wght@500;600;700&family=Roboto:wght@400;500;700&display=swap" />
      </head>
      <body className="bg-paper text-ink font-sans min-h-screen flex flex-col">
        <nav className="sticky top-0 h-14 shrink-0 border-b border-rule bg-white px-4 sm:px-5 flex items-center gap-3 z-[1000]">
          <Link href="/" className="flex items-center gap-2.5">
            {/* road with a pothole */}
            <svg width="32" height="32" viewBox="0 0 32 32" aria-hidden="true">
              <rect width="32" height="32" rx="8" fill="#3B3FB0" />
              <path d="M12 6 8 26M20 6l4 20" stroke="#fff" strokeWidth="2" strokeLinecap="round" />
              <path d="M16 7v3M16 13v3" stroke="#A5A9F5" strokeWidth="2" strokeLinecap="round" />
              <ellipse cx="16" cy="22" rx="4.2" ry="2.2" fill="#F59E0B" />
            </svg>
            <span className="leading-tight">
              <span className="block font-display text-[15px] font-semibold tracking-tight">Road Condition Monitor</span>
              <span className="block text-[11px] text-muted">DataLab Research Group</span>
            </span>
          </Link>
          {STATIC_MODE && (
            <a href={LIVE_URL} className="hidden sm:inline rounded-full bg-parchment px-2.5 py-1 text-[11px] font-medium text-accent">
              Offline copy · open the live app
            </a>
          )}
          <NavMenu />
        </nav>
        <main className="flex-1 flex flex-col min-h-0">{children}</main>
        <Analytics />
      </body>
    </html>
  );
}
