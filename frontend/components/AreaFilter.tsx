"use client";

import type { PotholeDetection } from "@/lib/api";

export type Area = { province?: string; district?: string; constituency?: string; ward?: string };
const LEVELS = ["province", "district", "constituency", "ward"] as const;
const LABEL = { province: "Province", district: "District", constituency: "Constituency", ward: "Ward" };

export const inArea = (d: PotholeDetection, a: Area) => LEVELS.every((k) => !a[k] || d[k] === a[k]);

/** Province → district → constituency → ward, listing only areas with potholes (with counts). */
export default function AreaFilter({ detections, area, onChange }: {
  detections: PotholeDetection[]; area: Area; onChange: (a: Area) => void;
}) {
  const input = "w-full rounded-md border border-rule bg-white px-2 py-1.5 text-sm";
  return (
    <div className="grid grid-cols-2 gap-2">
      {LEVELS.map((k, i) => {
        const parent: Area = Object.fromEntries(LEVELS.slice(0, i).map((p) => [p, area[p]]));
        const disabled = i > 0 && !area[LEVELS[i - 1]];
        const n = new Map<string, number>();
        for (const d of detections) if (d[k] && inArea(d, parent)) n.set(d[k]!, (n.get(d[k]!) ?? 0) + 1);
        return (
          <label key={k} className="text-[11px] text-muted">
            {LABEL[k]}
            <select className={`${input} mt-0.5`} disabled={disabled} value={area[k] ?? ""}
              onChange={(e) => onChange({ ...parent, [k]: e.target.value || undefined })}>
              <option value="">{disabled ? "—" : `All (${[...n.values()].reduce((a, b) => a + b, 0)})`}</option>
              {[...n.entries()].sort().map(([v, c]) => <option key={v} value={v}>{v} ({c})</option>)}
            </select>
          </label>
        );
      })}
      <p className="col-span-2 text-[11px] leading-snug text-muted">
        Areas follow the 2016–2021 electoral boundary layer, so some district names differ from today’s (e.g. stretches now in Rufunsa or Sinda appear under the older districts).
      </p>
    </div>
  );
}
