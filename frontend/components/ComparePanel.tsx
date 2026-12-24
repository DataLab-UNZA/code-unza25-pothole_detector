"use client";

import { useState } from "react";
import type { Stretch } from "@/lib/api";
import { VERDICTS, adjusted, dateRange, flagged, kmOf, leftOut, stretchCsv } from "@/lib/surveys";
import { trackEvent } from "@/lib/analytics";

export function PeriodSelect({ periods, pair, onChange }: { periods: string[]; pair: [string, string]; onChange: (p: [string, string]) => void }) {
  const cls = "rounded-md border border-rule bg-white px-2 py-1 text-sm font-medium";
  return (
    <div className="flex items-center gap-2 text-sm">
      <select aria-label="Earlier period" className={cls} value={pair[0]}
        onChange={(e) => { const a = e.target.value; onChange([a, pair[1] > a ? pair[1] : periods[periods.indexOf(a) + 1]]); }}>
        {periods.slice(0, -1).map((p) => <option key={p}>{p}</option>)}
      </select>
      <span className="text-muted">compared with</span>
      <select aria-label="Later period" className={cls} value={pair[1]} onChange={(e) => onChange([pair[0], e.target.value])}>
        {periods.filter((p) => p > pair[0]).map((p) => <option key={p}>{p}</option>)}
      </select>
    </div>
  );
}

/** Always visible wherever two periods are compared (HOWTO §39). */
export function CompareNote({ className = "" }: { className?: string }) {
  return (
    <p className={`rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs leading-relaxed text-amber-950 ${className}`}>
      <b>Early version.</b> Too few confirmed detections to say whether most roads got better or worse. Do not read the totals as repairs or new damage.
    </p>
  );
}

/** What changed between two periods, on road driven in both: counts, how to read them, and the stretches to check. */
export default function ComparePanel({ stretches, pair, selected, onSelect }: {
  stretches: Stretch[]; pair: [string, string]; selected: Stretch | null; onSelect: (s: Stretch) => void;
}) {
  const [all, setAll] = useState(false);
  const list = flagged(stretches);
  const n = (v: Stretch["verdict"]) => stretches.filter((s) => s.verdict === v).length;
  const a = stretches.reduce((t, s) => t + s.a.length, 0), b = stretches.reduce((t, s) => t + s.b.length, 0);
  const [ja, jb] = adjusted(stretches);
  return (
    <>
      <CompareNote className="mx-4 mt-3.5" />
      <section className="border-b border-rule px-4 py-3.5">
        <h2 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-muted">Road driven in both periods</h2>
        <div className="grid grid-cols-3 gap-2 text-center">
          {[[`${kmOf(stretches).toFixed(0)} km`, "compared"], [a, `detected in ${pair[0]}`], [b, `detected in ${pair[1]}`]].map(([v, l]) => (
            <div key={l} className="rounded-lg border border-rule bg-white px-1 py-2 shadow-card">
              <div className="font-display text-lg font-semibold tabular-nums">{v}</div><div className="text-[11px] text-muted">{l}</div>
            </div>
          ))}
        </div>
        {(ja !== a || jb !== b) && <p className="mt-2 text-[11px] leading-snug text-muted">The {ja !== a ? pair[0] : pair[1]} footage was read at more frames
          per second, which finds more. At the same rate the totals would be about <b className="text-ink">{ja}</b> and <b className="text-ink">{jb}</b>; the results below allow for this.</p>}
        {leftOut(stretches) > 0 && <p className="mt-2 text-[11px] leading-snug text-muted">Not counted: <b className="text-ink">{leftOut(stretches)}</b> detections that
          show no road damage: for example the car itself, a kerb, another vehicle or scenery.</p>}
        <ul className="mt-3 space-y-1 text-sm">
          {(["fewer", "more", "similar", "dark", "few"] as const).map((v) => (
            <li key={v} className="flex items-center gap-2">
              <span className="inline-block h-1.5 w-5 rounded" style={{ background: VERDICTS[v].colour }} />{VERDICTS[v].label}
              <b className="ml-auto tabular-nums">{n(v)}</b>
            </li>
          ))}
        </ul>
        <p className="mt-1 text-[11px] text-muted">Number of road stretches, each up to 500 m, in one driving direction.</p>
        <details className="mt-3 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs leading-relaxed text-amber-950">
          <summary className="cursor-pointer font-semibold">Fewer detected does not mean repaired</summary>
          <p className="mt-1.5">The model misses most potholes: in our test it found 8 of 201 at the setting used here. Light, speed, lane and
            camera also differ between trips. When we compared trips made only weeks apart, about 1 in 7 of the judged stretches
            (10 of 72) still showed a change. In December 2026 we looked at the photos of every stretch flagged until then across the three pairs of years:
            none showed a real change in the road. Most boxes were on kerbs, other cars, road markings, spots on the
            windscreen and slots in a wall. Use this list to decide where to look, not as proof of a repair.</p>
        </details>
      </section>
      <div className="sticky top-0 z-[1] flex items-center border-b border-rule bg-paper/95 px-4 py-2.5 backdrop-blur">
        <h2 className="text-[11px] font-semibold uppercase tracking-wider text-muted">Stretches to check</h2>
        <span className="ml-2 rounded-full bg-ink px-2 py-0.5 text-[11px] font-semibold text-white">{list.length}</span>
        <button className="ml-auto text-xs font-semibold text-accent hover:underline" disabled={!stretches.length}
          onClick={() => { stretchCsv(stretches, ...pair); trackEvent("Map", "Comparison CSV", pair.join("-")); }}>Download CSV</button>
      </div>
      {!list.length && <p className="px-4 py-4 text-sm text-muted">{stretches.length ? "No stretch here changed by more than trips weeks apart usually differ."
        : "No road here was driven in both periods."}</p>}
      <ul className="divide-y divide-rule">
        {list.slice(0, all ? undefined : 10).map((s) => (
          <li key={`${s.line[0]}-${s.m}`}>
            <button onClick={() => onSelect(s)} className={`flex w-full items-center gap-3 px-4 py-2.5 text-left hover:bg-parchment ${s === selected ? "bg-parchment" : ""}`}>
              <span className="h-10 w-1.5 shrink-0 rounded" style={{ background: VERDICTS[s.verdict].colour }} />
              <span className="min-w-0 flex-1">
                <span className="block text-sm font-semibold">{VERDICTS[s.verdict].label}: {s.a.length} → {s.b.length}</span>
                <span className="block truncate text-xs text-ink">{s.area?.ward ? `${s.area.ward} ward · ${s.area.constituency}` : s.area?.district ?? "Outside mapped areas"}</span>
                <span className="block text-[11px] text-muted">{s.m} m · last driven {dateRange(s.dateB)}</span>
              </span>
            </button>
          </li>
        ))}
      </ul>
      {list.length > 10 && !all && <button onClick={() => setAll(true)} className="m-4 rounded-lg border border-rule bg-white px-4 py-2 text-sm font-medium shadow-card">Show all {list.length}</button>}
    </>
  );
}
