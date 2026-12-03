"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";

const LINKS = [["/results", "Map"], ["/about", "About"], ["/upload", "Staff upload"]] as const;

export default function NavMenu() {
  const [open, setOpen] = useState(false);
  const path = usePathname();
  useEffect(() => setOpen(false), [path]);
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);
  const cls = (href: string) => `rounded-md px-3 py-1.5 ${path?.startsWith(href) ? "bg-slate-800 text-white" : "text-slate-300 hover:bg-slate-800 hover:text-white"}`;
  return (
    <>
      <div className="ml-auto hidden gap-1 text-sm md:flex">
        {LINKS.map(([h, l]) => <Link key={h} href={h} className={cls(h)}>{l}</Link>)}
      </div>
      <button aria-label="Menu" aria-expanded={open} onClick={() => setOpen(!open)}
        className="ml-auto grid h-9 w-9 place-items-center rounded-md text-slate-200 hover:bg-slate-800 md:hidden">
        <svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
          {open ? <path d="M5 5l10 10M15 5L5 15" /> : <path d="M3 5h14M3 10h14M3 15h14" />}
        </svg>
      </button>
      {open && (
        <div className="absolute inset-x-0 top-14 z-[1000] flex flex-col gap-1 border-t border-slate-700 bg-ink p-3 text-base shadow-lg md:hidden">
          <Link href="/" className={cls("/#")}>Home</Link>
          {LINKS.map(([h, l]) => <Link key={h} href={h} className={cls(h)}>{l}</Link>)}
          <span className="px-3 pt-2 text-xs text-slate-400">DataLab Research Group</span>
        </div>
      )}
    </>
  );
}
