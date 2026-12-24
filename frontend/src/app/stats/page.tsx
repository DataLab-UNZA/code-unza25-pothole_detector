"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { api, detectionsCsvUrl, hiddenTotal, recorderOf, type Job, type StatsSummary, type Surveys } from "@/lib/api";
import { trackEvent } from "@/lib/analytics";
import { CompareNote, PeriodSelect } from "@/components/ComparePanel";
import { adjusted, inStretchArea, kmOf, saveCsv, stretchCsv } from "@/lib/surveys";

// Certainty levels are ordered, so one indigo ramp, dark = most certain (the map keeps its red/orange/yellow dots)
const LEVELS = [
  { key: "high", label: "High (70%+)", colour: "#2A2D85", test: (c: number) => c >= 0.7 },
  { key: "med", label: "Medium (50–69%)", colour: "#6366D1", test: (c: number) => c >= 0.5 && c < 0.7 },
  { key: "low", label: "Low (under 50%)", colour: "#B4B7EE", test: (c: number) => c < 0.5 },
] as const;
type Level = "province" | "district" | "constituency" | "ward";
const NEXT: Record<Level, Level | null> = { province: "district", district: "constituency", constituency: "ward", ward: null };
const NAMES: Record<Level, string> = { province: "Province", district: "District", constituency: "Constituency", ward: "Ward" };
type Path = { province?: string; district?: string; constituency?: string };
type Row = { name: string; total: number; high: number; med: number; low: number };

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
/** Dashcam clip names start with YYYYMMDDHHMMSS; returns e.g. "July 2, 2023, 13:21", or the name if it does not. */
function clipStart(name: string): string {
  const m = /(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})\d{2}/.exec(name.split("/").pop() ?? name);
  return m ? `${MONTHS[+m[2] - 1]} ${+m[3]}, ${m[1]}, ${m[4]}:${m[5]}` : name;
}
/** Clips that could not be read from the drive (batch_process.py stats.clips_failed), per trip. */
function gapsOf(jobs: Job[]): { trip: string; starts: string[] }[] {
  return jobs.flatMap((j) => {
    const f = (j.stats as Record<string, unknown> | null | undefined)?.clips_failed;
    return Array.isArray(f) && f.length ? [{ trip: j.filename, starts: f.map((c) => clipStart(String(c))) }] : [];
  });
}

/** Footage read per trip, from batch_process.py stats: clips, hours (frames ÷ fps) and keyframes geolocated (read + interpolated). */
type Footage = { id: string; trip: string; clips: number; hours: number; geo: number; failed: number };
function footageOf(jobs: Job[]): Footage[] {
  return jobs.map((j) => {
    const s = (j.stats ?? {}) as Record<string, unknown>;
    const n = (k: string) => (typeof s[k] === "number" ? (s[k] as number) : 0);
    const kf = n("keyframes_processed");
    return { id: j.id, trip: j.filename, clips: n("clips"), hours: n("fps") ? n("total_frames") / n("fps") / 3600 : 0,
      geo: kf ? (n("keyframes_with_gps") + n("keyframes_interpolated")) / kf : 0,
      failed: Array.isArray(s.clips_failed) ? s.clips_failed.length : 0 };
  });
}
const hrs = (h: number) => (h >= 10 ? h.toFixed(0) : h.toFixed(1));

/** Pothole counts for one run in one ward (or area), by certainty band, as sent by /api/stats. */
type Cell = { jobId: string; province?: string; district?: string; constituency?: string; ward?: string; low: number; med: number; high: number };

function cellsOf(s: StatsSummary): Cell[] {
  return s.counts.map(([ji, ai, low, med, high]) => {
    const [province, district, constituency, ward] = s.areas[ai].map((v) => v ?? undefined);
    return { jobId: s.jobs[ji].id, province, district, constituency, ward, low, med, high };
  });
}

/** Keeps only the bands at or above the chosen certainty (the choices sit on the band edges). */
const atLeast = (c: Cell, min: number): Cell => ({ ...c, low: min > 0 ? 0 : c.low, med: min > 0.5 ? 0 : c.med });
const sizeOf = (c: Cell) => c.low + c.med + c.high;

function group(cs: Cell[], key: (c: Cell) => string): Row[] {
  const m = new Map<string, Row>();
  for (const c of cs) {
    const k = key(c);
    const r = m.get(k) ?? { name: k, total: 0, high: 0, med: 0, low: 0 };
    r.total += sizeOf(c); r.high += c.high; r.med += c.med; r.low += c.low; m.set(k, r);
  }
  return [...m.values()].sort((a, b) => b.total - a.total || a.name.localeCompare(b.name));
}

function Tile({ value, label }: { value: React.ReactNode; label: string }) {
  return (
    <div className="rounded-lg border border-rule bg-white px-4 py-3 shadow-card">
      <div className="font-display text-2xl font-semibold tabular-nums">{value}</div>
      <div className="mt-0.5 text-xs text-muted">{label}</div>
    </div>
  );
}

/** Horizontal bars, stacked by certainty level; a bar can be clicked to look inside that area. */
function Bars({ rows, onPick, stacked = true, max = 15, wide }: { rows: Row[]; onPick?: (name: string) => void; stacked?: boolean; max?: number; wide?: boolean }) {
  const [tip, setTip] = useState<{ r: Row; x: number; y: number } | null>(null);
  const shown = rows.slice(0, max);
  const top = Math.max(1, ...shown.map((r) => r.total));
  return (
    <div className="relative" onMouseLeave={() => setTip(null)}>
      <ul className="space-y-1.5">
        {shown.map((r) => (
          <li key={r.name}>
            <button disabled={!onPick} onClick={() => onPick?.(r.name)}
              onMouseMove={(e) => { const b = (e.currentTarget.closest("div.relative") as HTMLElement).getBoundingClientRect(); setTip({ r, x: e.clientX - b.left, y: e.clientY - b.top }); }}
              className={`grid w-full ${wide ? "grid-cols-[minmax(0,14rem)_1fr_3rem]" : "grid-cols-[minmax(0,9.5rem)_1fr_3rem]"} items-center gap-2 rounded px-1 py-1 text-left text-sm ${onPick ? "hover:bg-parchment" : "cursor-default"}`}>
              <span className="truncate">{r.name}</span>
              <span className="flex h-3.5 gap-[2px]" style={{ width: `${(100 * r.total) / top}%` }}>
                {stacked ? LEVELS.map((l) => r[l.key] > 0 && (
                  <span key={l.key} className="h-full first:rounded-l-[4px] last:rounded-r-[4px]" style={{ flex: r[l.key], background: l.colour }} />
                )) : <span className="h-full flex-1 rounded-r-[4px]" style={{ background: "#3B3FB0" }} />}
              </span>
              <b className="text-right tabular-nums">{r.total}</b>
            </button>
          </li>
        ))}
      </ul>
      {rows.length > max && <p className="mt-1 px-1 text-xs text-muted">and {rows.length - max} more (see the table)</p>}
      {tip && (
        <div className="pointer-events-none absolute z-10 w-48 rounded-md border border-rule bg-white px-3 py-2 text-xs shadow-card"
          style={{ left: Math.min(tip.x + 12, 9999), top: tip.y + 12 }}>
          <div className="mb-1 font-semibold">{tip.r.name}: {tip.r.total}</div>
          {stacked && LEVELS.map((l) => (
            <div key={l.key} className="flex items-center gap-1.5 text-muted">
              <span className="inline-block h-2 w-2 rounded-sm" style={{ background: l.colour }} />{l.label}
              <b className="ml-auto text-ink tabular-nums">{tip.r[l.key]}</b>
            </div>
          ))}
          {onPick && <div className="mt-1 text-[11px] text-accent">Click to look inside</div>}
        </div>
      )}
    </div>
  );
}

/** Latest survey beside all surveys, and what changed between two periods, for the areas inside the chosen one. */
function RepeatSurveys({ surveys, rows, path, level, minConf }: { surveys: Surveys; rows: Row[]; path: Path; level: Level; minConf: number }) {
  const ps = surveys.periods;
  const [pair, setPair] = useState<[string, string]>([ps[ps.length - 2], ps[ps.length - 1]]);
  const latest = useMemo(() => {
    const m = new Map<string, number>();
    for (const [province, district, constituency, ward, low, med, high] of surveys.latestAreas) {
      if ((path.province && province !== path.province) || (path.district && district !== path.district) || (path.constituency && constituency !== path.constituency)) continue;
      const n = (minConf > 0 ? 0 : low) + (minConf > 0.5 ? 0 : med) + high;
      const k = { province, district, constituency, ward }[level] ?? "Outside mapped areas";
      m.set(k, (m.get(k) ?? 0) + n);
    }
    return m;
  }, [surveys, path, level, minConf]);
  const st = useMemo(() => (surveys.pairs[pair.join("-")] ?? []).filter((x) => inStretchArea(x, path)), [surveys, pair, path]);
  const change = useMemo(() => {
    const names = [...new Set(st.map((x) => x.area?.[level] ?? "Outside mapped areas"))];
    return names.map((name) => {
      const xs = st.filter((x) => (x.area?.[level] ?? "Outside mapped areas") === name), [ja, jb] = adjusted(xs);
      return { name, km: kmOf(xs), a: xs.reduce((n, x) => n + x.a.length, 0), b: xs.reduce((n, x) => n + x.b.length, 0), ja, jb,
        fewer: xs.filter((x) => x.verdict === "fewer").length, more: xs.filter((x) => x.verdict === "more").length };
    }).sort((x, y) => y.km - x.km);
  }, [st, level]);
  const total = rows.reduce((n, r) => n + r.total, 0), now = [...latest.values()].reduce((a, b) => a + b, 0);
  const num = "px-2 py-2 text-right tabular-nums sm:px-3", th = "px-2 py-2 text-right font-medium sm:px-3";
  const btn = "rounded-md border border-rule px-2.5 py-1 text-xs font-medium hover:bg-parchment";
  return (
    <>
      <section className="mt-5 rounded-lg border border-rule bg-white shadow-card">
        <div className="flex flex-wrap items-center gap-2 border-b border-rule px-4 py-3">
          <div className="min-w-0 flex-1 basis-60">
            <h2 className="font-display text-base font-semibold">Latest survey of each road</h2>
            <p className="mt-0.5 text-xs text-muted">{now.toLocaleString()} of {total.toLocaleString()} detections come from the most recent trip on their road. The others are on
              roads driven again later in the same direction, so the same pothole may be counted in several trips.</p>
          </div>
          <button className={btn} onClick={() => { saveCsv(`road-condition-monitor-latest-survey-by-${level}.csv`, [[NAMES[level], "All surveys", "Latest survey"], ...rows.map((r) => [r.name, r.total, latest.get(r.name) ?? 0])]); trackEvent("Statistics", "CSV download", "latest survey"); }}>Download CSV</button>
        </div>
        <table className="w-full text-sm">
          <thead className="bg-parchment/60 text-xs text-muted"><tr><th className="px-4 py-2 text-left font-medium">{NAMES[level]}</th><th className={th}>All surveys</th><th className={th}>Latest survey</th></tr></thead>
          <tbody>{rows.map((r) => <tr key={r.name} className="border-t border-rule"><td className="px-4 py-2">{r.name}</td><td className={num}>{r.total.toLocaleString()}</td><td className={`${num} font-semibold`}>{(latest.get(r.name) ?? 0).toLocaleString()}</td></tr>)}</tbody>
        </table>
      </section>
      <section className="mt-5 rounded-lg border border-rule bg-white shadow-card">
        <div className="flex flex-wrap items-center gap-2 border-b border-rule px-4 py-3">
          <div className="min-w-0 flex-1 basis-60">
            <h2 className="font-display text-base font-semibold">Change between two periods</h2>
            <p className="mt-0.5 text-xs text-muted">Only road driven in both periods in the same direction, at any certainty. Fewer detections do not prove a repair:
              the model misses most potholes, and light, speed and lane differ between trips. Footage read at more frames per second finds more, so
              the count at the same frame rate is given in brackets where it differs, and the stretches allow for it. Detections that show no
              road damage are not counted, and stretches filmed mostly in the dark are not judged.</p>
          </div>
          <PeriodSelect periods={ps} pair={pair} onChange={(p) => { setPair(p); trackEvent("Statistics", "Compare periods", p.join("-")); }} />
          <Link className={btn} href={{ pathname: "/", query: { view: "compare", from: pair[0], to: pair[1], ...Object.fromEntries(Object.entries(path).filter(([, v]) => v)) } }}>View on map</Link>
          <button className={btn} disabled={!st.length} onClick={() => { stretchCsv(st, ...pair); trackEvent("Statistics", "CSV download", "comparison"); }}>Download CSV</button>
        </div>
        <CompareNote className="mx-4 my-3" />
        {change.length ? (
          <div className="overflow-x-auto"><table className="w-full text-sm">
            <thead className="bg-parchment/60 text-xs text-muted"><tr><th className="px-4 py-2 text-left font-medium">{NAMES[level]}</th><th className={th}>Road (km)</th>
              <th className={th}>{pair[0]}</th><th className={th}>{pair[1]}</th><th className={th}>Stretches with fewer</th><th className={th}>Stretches with more</th></tr></thead>
            <tbody>{change.map((r) => <tr key={r.name} className="border-t border-rule"><td className="px-4 py-2">{r.name}</td><td className={num}>{r.km.toFixed(1)}</td>
              <td className={num}>{r.a}{r.ja !== r.a && ` (${r.ja})`}</td><td className={num}>{r.b}{r.jb !== r.b && ` (${r.jb})`}</td><td className={num}>{r.fewer}</td><td className={num}>{r.more}</td></tr>)}</tbody>
          </table></div>
        ) : <p className="px-4 py-3 text-sm text-muted">No road here was driven in both periods.</p>}
      </section>
    </>
  );
}

export default function StatsPage() {
  const [data, setData] = useState<StatsSummary | null>(null);
  const [surveys, setSurveys] = useState<Surveys | null>(null);
  const [error, setError] = useState("");
  const [jobId, setJobId] = useState("all");
  const [minConf, setMinConf] = useState(0.5);
  const [path, setPath] = useState<Path>({});
  useEffect(() => {
    trackEvent("Statistics", "Opened");
    api.get<StatsSummary>("/api/stats").then((r) => setData(r.data)).catch(() => setError("Could not load the statistics."));
    api.get<Surveys>("/api/surveys").then((r) => setSurveys(r.data)).catch(() => {});  // section left out without it
  }, []);

  const level: Level = path.constituency ? "ward" : path.district ? "constituency" : path.province ? "district" : "province";
  const cells = useMemo(() => (data ? cellsOf(data) : []), [data]);
  const inTrip = useMemo(() => cells.filter((c) => jobId === "all" || c.jobId === jobId).map((c) => atLeast(c, minConf)).filter((c) => sizeOf(c) > 0), [cells, jobId, minConf]);
  const inArea = useMemo(() => inTrip.filter((d) => (!path.province || d.province === path.province) && (!path.district || d.district === path.district)
    && (!path.constituency || d.constituency === path.constituency)), [inTrip, path]);
  const rows = useMemo(() => group(inArea, (d) => d[level] ?? "Outside mapped areas"), [inArea, level]);
  const jobs: Job[] = data?.jobs ?? [];
  const byTrip = useMemo(() => {
    const t = Object.fromEntries(jobs.map((j) => [j.id, j.filename]));
    return group(inArea, (d) => t[d.jobId ?? ""] ?? "Unknown trip");
  }, [inArea, jobs]);
  const high = inArea.reduce((n, c) => n + c.high, 0);
  const total = inArea.reduce((n, c) => n + sizeOf(c), 0);

  const drill = (name: string) => {
    if (level === "ward") return;
    setPath({ ...path, [level]: name });
  };
  const crumbs: [string, Path][] = [["Zambia", {}]];
  if (path.province) crumbs.push([path.province, { province: path.province }]);
  if (path.district) crumbs.push([path.district, { province: path.province, district: path.district }]);
  if (path.constituency) crumbs.push([path.constituency, { ...path }]);
  const mapHref = (extra: Record<string, string>) => ({ pathname: "/", query: { ...Object.fromEntries(Object.entries(path).filter(([, v]) => v)), ...extra } });

  const csv = () => {
    const head = [NAMES[level], "Detections", "High (70%+)", "Medium (50-69%)", "Low (under 50%)", "Share (%)"];
    const lines = [head, ...rows.map((r) => [r.name, r.total, r.high, r.med, r.low, ((100 * r.total) / Math.max(1, total)).toFixed(1)])]
      .map((l) => l.map((v) => `"${String(v).replace(/"/g, '""')}"`).join(","));
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([lines.join("\n")], { type: "text/csv" }));
    a.download = `road-condition-monitor-potholes-by-${level}.csv`; a.click();
    trackEvent("Statistics", "CSV download", level);
  };

  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-6 sm:px-6">
      <h1 className="font-display text-2xl font-semibold tracking-tight sm:text-3xl">Statistics</h1>
      <p className="mt-1 text-sm text-muted">Potholes detected in the dashcam footage, by area and by trip. Click a bar or a row to look inside an area.</p>

      <div className="sticky top-14 z-[5] -mx-4 mt-4 flex flex-wrap items-end gap-3 border-b border-rule bg-paper/95 px-4 py-3 backdrop-blur sm:-mx-6 sm:px-6">
        <label className="text-xs text-muted">Trip
          <select value={jobId} onChange={(e) => setJobId(e.target.value)} className="mt-1 block w-60 max-w-full rounded-md border border-rule bg-white px-2 py-1.5 text-sm text-ink">
            <option value="all">All trips ({jobs.length})</option>
            {jobs.map((j) => <option key={j.id} value={j.id}>{j.filename}</option>)}
          </select>
        </label>
        <label className="text-xs text-muted">Model at least this sure
          <select value={minConf} onChange={(e) => setMinConf(+e.target.value)} className="mt-1 block rounded-md border border-rule bg-white px-2 py-1.5 text-sm text-ink">
            <option value={0}>Any certainty</option><option value={0.5}>50% or more (as on the map)</option><option value={0.7}>70% or more</option>
          </select>
        </label>
        <nav className="flex flex-wrap items-center gap-1 pb-1.5 text-sm" aria-label="Area">
          {crumbs.map(([n, p], i) => (
            <span key={n} className="flex items-center gap-1">
              {i > 0 && <span className="text-muted">›</span>}
              {i === crumbs.length - 1 ? <b>{n}</b> : <button className="text-accent hover:underline" onClick={() => setPath(p)}>{n}</button>}
            </span>
          ))}
        </nav>
      </div>

      {error && <p className="mt-6 text-sm text-red-700">{error}</p>}
      {!data && !error && <div className="mt-6 grid grid-cols-2 gap-3 sm:grid-cols-4">{[0, 1, 2, 3].map((i) => <div key={i} className="rcm-skel h-[74px]" />)}</div>}

      {data && (
        <>
          <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
            <Tile value={total} label={jobId === "all" ? "Detections, all surveys" : "Detections"} />
            <Tile value={rows.length} label={`${NAMES[level]}s with detections`} />
            <Tile value={`${total ? Math.round((100 * high) / total) : 0}%`} label="High certainty (70%+)" />
            <Tile value={byTrip.length} label="Trips with detections here" />
          </div>

          <div className="mt-5 grid gap-5 lg:grid-cols-[3fr_2fr]">
            <section className="rounded-lg border border-rule bg-white p-4 shadow-card">
              <div className="mb-3 flex flex-wrap items-center gap-x-4 gap-y-1">
                <h2 className="font-display text-base font-semibold">Detections by {NAMES[level].toLowerCase()}</h2>
                <div className="ml-auto flex flex-wrap gap-3 text-xs text-muted" aria-label="Legend">
                  {LEVELS.map((l) => <span key={l.key} className="flex items-center gap-1.5"><span className="inline-block h-2.5 w-2.5 rounded-sm" style={{ background: l.colour }} />{l.label}</span>)}
                </div>
              </div>
              {rows.length ? <Bars rows={rows} onPick={level === "ward" ? undefined : drill} /> : <p className="text-sm text-muted">No detections for this choice.</p>}
            </section>
            <section className="rounded-lg border border-rule bg-white p-4 shadow-card">
              <h2 className="mb-3 font-display text-base font-semibold">Detections by trip</h2>
              {byTrip.length ? <Bars rows={byTrip} stacked={false} wide /> : <p className="text-sm text-muted">No detections for this choice.</p>}
              <p className="mt-3 text-xs text-muted">Trips differ in length and road type, so counts are not a ranking of roads.
                Footage by {[...new Set(jobs.map((j) => recorderOf(j).name))].join(", ")}.</p>
              {gapsOf(jobId === "all" ? jobs : jobs.filter((j) => j.id === jobId)).map((g) => (
                <p key={g.trip} className="mt-2 text-xs text-muted">
                  <span className="font-semibold">Missing footage, {g.trip}:</span> {g.starts.length === 1 ? "one clip" : `${g.starts.length} clips`} could
                  not be read from the drive (starting {g.starts.join("; ")}), so that stretch of road has no detections.</p>
              ))}
            </section>
          </div>

          <section className="mt-5 rounded-lg border border-rule bg-white shadow-card">
            <div className="flex flex-wrap items-center gap-2 border-b border-rule px-4 py-3">
              <h2 className="font-display text-base font-semibold">Table: detections by {NAMES[level].toLowerCase()}</h2>
              <button onClick={csv} className="ml-auto rounded-md border border-rule px-2.5 py-1 text-xs font-medium hover:bg-parchment">Download CSV</button>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[560px] text-sm">
                <thead className="bg-parchment/60 text-left text-xs text-muted">
                  <tr><th className="px-4 py-2 font-medium">{NAMES[level]}</th><th className="px-3 py-2 text-right font-medium">Detections</th>
                    {LEVELS.map((l) => <th key={l.key} className="px-3 py-2 text-right font-medium">{l.label}</th>)}
                    <th className="px-3 py-2 text-right font-medium">Share</th><th className="px-4 py-2" /></tr>
                </thead>
                <tbody>
                  {rows.map((r) => (
                    <tr key={r.name} className="border-t border-rule">
                      <td className="px-4 py-2">{level === "ward" ? r.name
                        : <button className="text-left text-accent hover:underline" onClick={() => drill(r.name)}>{r.name}</button>}</td>
                      <td className="px-3 py-2 text-right font-semibold tabular-nums">{r.total}</td>
                      <td className="px-3 py-2 text-right tabular-nums">{r.high}</td>
                      <td className="px-3 py-2 text-right tabular-nums">{r.med}</td>
                      <td className="px-3 py-2 text-right tabular-nums">{r.low}</td>
                      <td className="px-3 py-2 text-right tabular-nums text-muted">{((100 * r.total) / Math.max(1, total)).toFixed(1)}%</td>
                      <td className="px-4 py-2 text-right">
                        {r.name !== "Outside mapped areas" && <Link className="text-xs text-accent hover:underline" href={mapHref({ [level]: r.name })}>View on map</Link>}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
          {jobId === "all" && surveys && surveys.periods.length > 1 && <RepeatSurveys surveys={surveys} rows={rows} path={path} level={level} minConf={minConf} />}
          <section className="mt-5 rounded-lg border border-rule bg-white shadow-card">
            {(() => {
              const fs = footageOf(jobId === "all" ? jobs : jobs.filter((j) => j.id === jobId));
              const h = fs.reduce((a, f) => a + f.hours, 0), c = fs.reduce((a, f) => a + f.clips, 0);
              return (<>
                <div className="border-b border-rule px-4 py-3">
                  <h2 className="font-display text-base font-semibold">Footage processed</h2>
                  <p className="mt-0.5 text-xs text-muted">{hrs(h)} hours of dashcam footage in {c.toLocaleString()} clips{fs.length > 1 ? `, ${fs.length} trips` : ""}. Roads not driven on these trips have no detections.</p>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead className="bg-parchment/60 text-left text-xs text-muted">
                      <tr><th className="px-3 py-2 sm:px-4 font-medium">Trip</th><th className="px-2 py-2 text-right sm:px-3 font-medium">Clips</th>
                        <th className="px-2 py-2 text-right sm:px-3 font-medium">Hours</th><th className="px-3 py-2 sm:px-4 text-right font-medium">Located on map</th></tr>
                    </thead>
                    <tbody>
                      {fs.map((f) => (
                        <tr key={f.id} className="border-t border-rule">
                          <td className="px-3 py-2 sm:px-4">{f.trip}{f.failed > 0 && <span className="ml-1 text-xs text-amber-700">({f.failed} missing)</span>}</td>
                          <td className="px-2 py-2 text-right sm:px-3 tabular-nums">{f.clips}</td>
                          <td className="px-2 py-2 text-right sm:px-3 tabular-nums">{f.hours.toFixed(1)}</td>
                          <td className="px-3 py-2 sm:px-4 text-right tabular-nums text-muted">{(100 * f.geo).toFixed(1)}%</td>
                        </tr>
                      ))}
                      {fs.length > 1 && (
                        <tr className="border-t border-rule font-semibold">
                          <td className="px-3 py-2 sm:px-4">All trips</td><td className="px-2 py-2 text-right sm:px-3 tabular-nums">{c.toLocaleString()}</td>
                          <td className="px-2 py-2 text-right sm:px-3 tabular-nums">{h.toFixed(1)}</td><td className="px-3 py-2 sm:px-4" />
                        </tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </>);
            })()}
          </section>
          <p className="mt-3 text-xs text-muted">Areas use the 2016–2021 electoral boundaries. Counts are model detections, not inspected potholes; a pothole passed on several trips is counted once for each, and one detection may cover more than one pothole. In a photo check, about 4 in 10 of the markers shown were real road damage (<Link className="text-accent underline" href="/about#how-many-are-real">how we know</Link>).
            {hiddenTotal(data.hidden) > 0 && <> Not counted on this page: {hiddenTotal(data.hidden).toLocaleString()} detections, in all trips and at any certainty, that show no road damage, such as a kerb, a vehicle or scenery (<Link
              className="text-accent underline" href="/about#hidden">how this works</Link>). The <a className="text-accent underline" href={detectionsCsvUrl} onClick={() => trackEvent("Statistics", "CSV download", "all detections")}>file with
            every detection (CSV)</a> includes them, with the reason.</>}</p>
        </>
      )}
    </div>
  );
}
