"use client";
import { useEffect } from "react";
import { usePathname } from "next/navigation";
import { MATOMO_SITE_ID, MATOMO_URL, trackPage } from "@/lib/analytics";

// Loads Matomo once and records a page view on every in-app navigation.
export default function Analytics() {
  const pathname = usePathname();
  useEffect(() => {
    const w = window as unknown as { _paq?: unknown[][]; __rcmMatomo?: boolean };
    if (w.__rcmMatomo) return;
    w.__rcmMatomo = true;
    const q = (w._paq ??= []);
    q.unshift(["disableCookies"], ["setDoNotTrack", true], ["enableLinkTracking"],
      ["setTrackerUrl", MATOMO_URL + "matomo.php"], ["setSiteId", MATOMO_SITE_ID]);
    const s = document.createElement("script");
    s.async = true; s.src = MATOMO_URL + "matomo.js";
    document.head.appendChild(s);
  }, []);
  useEffect(() => { trackPage(window.location.href, document.title); }, [pathname]);
  return null;
}
