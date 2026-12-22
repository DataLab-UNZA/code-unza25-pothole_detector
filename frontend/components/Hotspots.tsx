"use client";

import { useMemo, useState } from "react";
import type { PotholeDetection } from "@/lib/api";
import type { Area } from "@/components/AreaFilter";

/** Where the potholes are: provinces ranked by count, each opening to its districts. A row zooms the map there. */
export default function Hotspots({ detections, area, onPick }: {
  detections: PotholeDetection[]; area: Area; onPick: (a: Area) => void;
}) {
  const [open, setOpen] = useState<string | null>(area.province ?? null);
  const ranked = useMemo(() => {
    const prov = new Map<string, Map<string, number>>();
    for (const d of detections) {
      const p = d.province ?? "Outside mapped areas", ds = d.district ?? "Unknown district";
      const m = prov.get(p) ?? new Map<string, number>(); m.set(ds, (m.get(ds) ?? 0) + 1); prov.set(p, m);
    }
    return [...prov.entries()].map(([p, m]) => ({
      province: p, total: [...m.values()].reduce((a, b) => a + b, 0),
      districts: [...m.entries()].sort((a, b) => b[1] - a[1]),
    })).sort((a, b) => b.total - a.total);
  }, [detections]);
  const max = ranked[0]?.total ?? 1;
  if (!ranked.length) return <p className="text-xs text-muted">No detections at this confidence.</p>;
  return (
    <ol className="space-y-1">
      {ranked.map((r, i) => {
        const isOpen = open === r.province;
        const dmax = r.districts[0]?.[1] ?? 1;
        return (
          <li key={r.province}>
            <div className={`flex items-center gap-2 rounded-md px-1.5 py-1 ${area.province === r.province && !area.district ? "bg-parchment" : ""}`}>
              <button onClick={() => setOpen(isOpen ? null : r.province)} aria-expanded={isOpen}
                className="grid h-5 w-5 shrink-0 place-items-center rounded text-muted hover:bg-parchment" aria-label={`Districts in ${r.province}`}>
                <svg width="10" height="10" viewBox="0 0 10 10" className={isOpen ? "rotate-90" : ""}><path d="M3 1l4 4-4 4" fill="none" stroke="currentColor" strokeWidth="1.6" /></svg>
              </button>
              <button className="min-w-0 flex-1 text-left" onClick={() => { setOpen(r.province); onPick({ province: r.province }); }}
                disabled={!detections.some((d) => d.province === r.province)}>
                <div className="flex items-baseline text-sm">
                  <span className="mr-1.5 text-[11px] tabular-nums text-muted">{i + 1}</span>
                  <span className="truncate font-medium">{r.province}</span>
                  <b className="ml-auto pl-2 tabular-nums">{r.total}</b>
                </div>
                <div className="mt-1 h-1.5 rounded-full bg-parchment">
                  <div className="h-1.5 rounded-full bg-accent" style={{ width: `${(100 * r.total) / max}%` }} />
                </div>
              </button>
            </div>
            {isOpen && (
              <ul className="mb-1 ml-8 mt-0.5 space-y-0.5 border-l border-rule pl-2">
                {r.districts.map(([d, n]) => (
                  <li key={d}>
                    <button onClick={() => onPick({ province: r.province, district: d })}
                      className={`flex w-full items-center gap-2 rounded px-1.5 py-0.5 text-left text-xs hover:bg-parchment ${area.district === d ? "bg-parchment font-semibold" : ""}`}>
                      <span className="truncate">{d}</span>
                      <span className="ml-auto h-1 w-12 shrink-0 rounded-full bg-parchment">
                        <span className="block h-1 rounded-full bg-accent/70" style={{ width: `${(100 * n) / dmax}%` }} />
                      </span>
                      <b className="w-8 text-right tabular-nums">{n}</b>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </li>
        );
      })}
    </ol>
  );
}
