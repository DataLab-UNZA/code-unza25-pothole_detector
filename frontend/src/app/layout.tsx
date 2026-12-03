import type { Metadata } from "next";
import Link from "next/link";
import "leaflet/dist/leaflet.css";
import "./globals.css";

export const metadata: Metadata = {
  title: "Pothole Detector · DataLab UNZA",
  description: "Dashcam video to geolocated pothole map",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en-GB">
      <body className="bg-paper text-ink font-sans min-h-screen flex flex-col">
        <nav className="h-14 shrink-0 bg-ink text-white px-5 flex items-center gap-3 shadow-sm z-10">
          <Link href="/" className="flex items-center gap-2.5">
            <span className="grid place-items-center w-8 h-8 rounded-lg bg-rust text-white font-bold text-sm">PD</span>
            <span className="font-semibold tracking-tight">Pothole Detector</span>
          </Link>
          <span className="hidden sm:inline text-slate-400 text-sm border-l border-slate-700 pl-3 ml-1">
            DataLab · University of Zambia
          </span>
          <div className="ml-auto flex gap-1 text-sm">
            <Link href="/upload" className="px-3 py-1.5 rounded-md text-slate-300 hover:text-white hover:bg-slate-800">Upload video</Link>
            <Link href="/results" className="px-3 py-1.5 rounded-md text-slate-300 hover:text-white hover:bg-slate-800">Results map</Link>
          </div>
        </nav>
        <main className="flex-1 flex flex-col min-h-0">{children}</main>
      </body>
    </html>
  );
}
