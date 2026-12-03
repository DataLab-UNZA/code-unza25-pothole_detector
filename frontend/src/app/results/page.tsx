"use client";

import { Suspense, useEffect } from "react";
import { useRouter, useSearchParams } from "next/navigation";

// The map moved to the home page; keep old /results links working.
function Redirect() {
  const router = useRouter();
  const q = useSearchParams().toString();
  useEffect(() => { router.replace(q ? `/?${q}` : "/"); }, [router, q]);
  return <div className="p-6 text-muted">Opening the map…</div>;
}

export default function ResultsRedirect() {
  return <Suspense fallback={null}><Redirect /></Suspense>;
}
