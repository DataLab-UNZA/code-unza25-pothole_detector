"use client";

import Link from "next/link";
import { Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import dynamic from "next/dynamic";
import { useRouter, useSearchParams } from "next/navigation";
import type { Map as LeafletMap } from "leaflet";
import { BASE_PATH, PUBLIC_MODE, STATIC_MODE, api, assetUrl, confColour, dateOf, detectionsCsvUrl, hiddenTotal, recorderOf, type AllResults, type Job, type PotholeDetection, type Results, type Stretch, type Surveys } from "@/lib/api";
import Hotspots from "@/components/Hotspots";
import MapSidebar from "@/components/MapSidebar";
import AreaFilter, { inArea, type Area } from "@/components/AreaFilter";
import ResultsTable from "@/components/ResultsTable";
import Representatives from "@/components/Representatives";
import ComparePanel, { PeriodSelect } from "@/components/ComparePanel";
import { trackEvent } from "@/lib/analytics";
import { PERIOD_COLOURS, VERDICTS, flagged, inStretchArea, midOf } from "@/lib/surveys";

const PotholeMap = dynamic(() => import("@/components/PotholeMap"), {
  ssr: false, loading: () => <MapLoading />,
});

function MapLoading({ label = "Loading map…" }: { label?: string }) {
  return (
    <div className="grid h-full place-items-center bg-[#eef0f4]">
      <div className="flex flex-col items-center gap-3 text-sm text-muted"><div className="rcm-spinner" />{label}</div>
    </div>
  );
}

function Section({ title, children, right, collapsible, defaultOpen = true }: {
  title: string; children: React.ReactNode; right?: React.ReactNode; collapsible?: boolean; defaultOpen?: boolean;
}) {
  const [open, setOpen] = useState(defaultOpen);
  const head = <h2 className="text-[11px] font-semibold uppercase tracking-wider text-muted">{title}</h2>;
  return (
    <section className="border-b border-rule px-4 py-3.5">
      <div className={`flex items-center ${open ? "mb-2.5" : ""}`}>
        {collapsible ? (
          <button onClick={() => setOpen(!open)} aria-expanded={open} className="flex items-center gap-1.5">
            <svg width="10" height="10" viewBox="0 0 10 10" className={`text-muted transition-transform ${open ? "rotate-90" : ""}`}>
              <path d="M3 1l4 4-4 4" fill="none" stroke="currentColor" strokeWidth="1.6" /></svg>
            {head}
          </button>
        ) : head}
        <div className="ml-auto">{right}</div>
      </div>
      {open && children}
    </section>
  );
}

function Kpi({ value, label, accent, onClick, active }: {
  value: React.ReactNode; label: React.ReactNode; accent?: boolean; onClick?: () => void; active?: boolean;
}) {
  const body = (
    <>
      <div className={`font-display text-2xl font-semibold tabular-nums leading-tight ${accent ? "text-accent" : "text-ink"}`}>{value}</div>
      <div className="mt-0.5 text-[11px] text-muted">{label}</div>
    </>
  );
  const cls = "rounded-lg border bg-white px-3 py-2.5 text-left shadow-card";
  return onClick
    ? <button onClick={onClick} aria-expanded={active}
        className={`${cls} transition hover:border-accent ${active ? "border-accent ring-2 ring-accent/15" : "border-rule"}`}>{body}</button>
    : <div className={`${cls} border-rule`}>{body}</div>;
}

function Skeleton() {
  return (
    <div className="space-y-3 px-4 py-4" aria-label="Loading">
      <div className="grid grid-cols-2 gap-2">{[0, 1, 2, 3].map((i) => <div key={i} className="rcm-skel h-[62px]" />)}</div>
      <div className="rcm-skel h-4 w-2/3" /><div className="rcm-skel h-3" /><div className="rcm-skel h-3 w-5/6" />
    </div>
  );
}

const ALL = "all";

interface View {
  detections: PotholeDetection[];
  tracks: [number, number][][];
  jobs: Job[]; // runs included
  geojsonUrl?: string;
  hidden: number; // detections left out because the box is almost never a pothole
}

/** Trips in footage order (date in the job id, e.g. lusaka-20260620), newest first, so the
 *  several Lusaka city runs from different months read clearly in the list. */
const footageDate = (id: string) => id.match(/(20\d{6})/)?.[1] ?? "";
const byFootageDate = (jobs: Job[]) => [...jobs].sort((a, b) => footageDate(b.id).localeCompare(footageDate(a.id)));

function RunSelect({ jobs, jobId, onChange, className = "" }: { jobs: Job[]; jobId: string; onChange: (id: string) => void; className?: string }) {
  return (
    <select className={`w-full rounded-md border border-rule bg-white px-2.5 py-1.5 text-sm font-medium outline-none focus:border-rust ${className}`}
      value={jobId} onChange={(e) => onChange(e.target.value)} aria-label="Trip">
      {!jobs.length && <option value="">No processed videos yet</option>}
      {jobs.length > 0 && <option value={ALL}>All trips ({jobs.length})</option>}
      {byFootageDate(jobs).map((j) => <option key={j.id} value={j.id}>{j.filename}</option>)}
    </select>
  );
}

/** Time for the map to get its size back after the List tab on phones. */
const FLY_AFTER = 260;

type Mode = "latest" | "all" | "compare";
const MODES: [Mode, string][] = [["latest", "Latest survey"], ["all", "All surveys"], ["compare", "Compare periods"]];
const modeFrom = (v: string | null): Mode => (v === "all" || v === "compare" ? v : "latest");

function ModeSwitch({ mode, onChange }: { mode: Mode; onChange: (m: Mode) => void }) {
  return (
    <div role="group" aria-label="Which surveys to show" className="flex rounded-lg bg-parchment p-0.5 text-xs font-semibold">
      {MODES.map(([m, l]) => (
        <button key={m} onClick={() => onChange(m)} aria-pressed={mode === m}
          className={`flex-1 whitespace-nowrap rounded-md px-1.5 py-1.5 ${mode === m ? "bg-white text-ink shadow-card" : "text-muted"}`}>{l}</button>
      ))}
    </div>
  );
}

function CompareLegend({ pair }: { pair: [string, string] }) {
  return (
    <div className="pointer-events-none absolute bottom-6 left-2 z-[400] rounded-lg border border-rule bg-white/95 px-2.5 py-1.5 text-[11px] shadow-card md:left-3 md:px-3 md:py-2 md:text-xs">
      {(["fewer", "more", "similar", "dark", "few"] as const).map((v) => (
        <div key={v} className="flex items-center gap-2"><span className="inline-block h-1.5 w-4 rounded" style={{ background: VERDICTS[v].colour }} />{VERDICTS[v].label}</div>
      ))}
      <div className="flex items-center gap-2"><span className="inline-block h-0.5 w-4 bg-slate-300" />Not driven in both</div>
      <div className="mt-0.5 hidden items-center gap-2 md:flex">
        {pair.map((p, i) => <span key={p} className="flex items-center gap-1"><span className="inline-block h-2.5 w-2.5 rounded-full" style={{ background: i ? PERIOD_COLOURS.b : PERIOD_COLOURS.a }} />{p}</span>)}
        <span className="text-muted">(chosen stretch)</span></div>
    </div>
  );
}

function Legend({ compact }: { compact?: boolean }) {
  const items: [string, number][] = [["High (≥70%)", 0.8], ["Medium (50–69%)", 0.6], ["Low (<50%)", 0.4]];
  if (compact) return (
    <div className="pointer-events-none absolute bottom-6 left-2 z-[400] flex gap-2 rounded-md border border-rule bg-white/95 px-2 py-1 text-[10px] shadow-card md:hidden">
      {items.map(([l, c]) => <span key={l} className="flex items-center gap-1"><span className="inline-block h-2.5 w-2.5 rounded-full" style={{ background: confColour(c) }} />{l.split(" ")[0]}</span>)}
    </div>
  );
  return (
    <div className="pointer-events-none absolute bottom-6 left-3 z-[400] hidden rounded-lg border border-rule bg-white/95 px-3 py-2 text-xs shadow-card md:block">
      <div className="mb-1 font-display font-semibold">How sure the model is</div>
      {items.map(([l, c]) => (
        <div key={l} className="flex items-center gap-2">
          <span className="inline-block h-3 w-3 rounded-full ring-2 ring-white" style={{ background: confColour(c) }} />{l}
        </div>
      ))}
      <div className="mt-1 flex items-center gap-2"><span className="inline-block h-1 w-4 rounded bg-brand opacity-70" />Dashcam route</div>
      <div className="mt-1 flex items-center gap-2"><span className="inline-block h-3 w-3 rounded-full bg-accent ring-2 ring-accent/25" />Group (number = detections)</div>
    </div>
  );
}

function ResultsView() {
  const params = useSearchParams();
  const router = useRouter();
  const [jobs, setJobs] = useState<Job[]>([]);
  const [jobId, setJobId] = useState<string>(params.get("job") || ALL);
  const [data, setData] = useState<View | null>(null);
  const [map, setMap] = useState<LeafletMap | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [minConf, setMinConf] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<"map" | "list">("map");
  const [area, setArea] = useState<Area>({});
  const [outline, setOutline] = useState<GeoJSON.FeatureCollection | null>(null);
  const [refit, setRefit] = useState(0);
  const [hot, setHot] = useState(false);
  const [mode, setMode] = useState<Mode>(modeFrom(params.get("view")));
  const [surveys, setSurveys] = useState<Surveys | null>(null);
  const [pair, setPair] = useState<[string, string] | null>(null);
  const [stretch, setStretch] = useState<Stretch | null>(null);
  const changeArea = (a: Area) => { setArea(a); setRefit((n) => n + 1); };
  // Area from the address (links from the Statistics page), applied once when the first data arrives
  const urlArea = useRef<Area | null>(null);

  useEffect(() => {
    api.get<Job[]>("/api/jobs").then(({ data }) => setJobs(data.filter((j) => j.status === "done")))
      .catch(() => setError("Cannot reach the backend. Please try again later."));
  }, []);

  useEffect(() => {
    if (urlArea.current === null) {
      const q = new URLSearchParams(window.location.search); const a: Area = {};
      for (const k of ["province", "district", "constituency", "ward"] as const) { const v = q.get(k); if (v) a[k] = v; }
      urlArea.current = a;
    } else urlArea.current = {};
    setData(null); setSelected(null); setArea(urlArea.current); setRefit((n) => n + 1);
    // Start at 50% (hides the noisiest detections); the slider can still go down to the run's threshold.
    const DEFAULT_MIN = 0.5;
    const floor = (js: Job[]) => Math.max(DEFAULT_MIN, Math.min(...js.map((j) => Number(j.stats?.conf_threshold ?? 0))));
    if (jobId === ALL) {
      // Without the survey file (not built yet) the map still works, showing every survey
      Promise.all([api.get<AllResults>("/api/results-all"), api.get<Surveys>("/api/surveys").catch(() => null)]).then(([{ data: r }, sv]) => {
        const survey = sv?.data ?? null, old = survey?.superseded ?? {};
        setSurveys(survey);
        if (survey && survey.periods.length > 1) {
          const q = new URLSearchParams(window.location.search), a = q.get("from"), b = q.get("to");
          setPair((p) => p ?? (a && b && survey.pairs[`${a}-${b}`] ? [a, b] : survey.periods.slice(-2) as [string, string]));
        }
        const byId = Object.fromEntries(r.jobs.map((j) => [j.id, j]));
        setData({ jobs: r.jobs, hidden: hiddenTotal(r.hidden), tracks: Object.values(r.tracks).flat(1),
          detections: r.detections.map((d) => ({ ...d, drivenAgain: survey ? (d.id in old ? survey.runs[old[d.id]].end : null) : undefined, jobTitle: d.jobId ? byId[d.jobId]?.filename : undefined,
            recordedBy: recorderOf(d.jobId ? byId[d.jobId] : undefined) })) });
        setMinConf(r.jobs.length ? floor(r.jobs) : 0);
      }).catch(() => setError("Could not load results."));
    } else {
      api.get<Results>(`/api/results/${jobId}`).then(({ data: r }) => {
        setData({ jobs: [r.job], hidden: hiddenTotal(r.hidden), tracks: r.tracks, geojsonUrl: r.geojsonUrl,
          detections: r.detections.map((d) => ({ ...d, recordedBy: recorderOf(r.job) })) });
        setMinConf(floor([r.job]));
      }).catch(() => setError("Could not load results."));
    }
  }, [jobId]);

  const address = (m: Mode, p: [string, string] | null) => (m === "latest" ? "/" : m === "all" ? "/?view=all" : `/?view=compare${p ? `&from=${p[0]}&to=${p[1]}` : ""}`);
  const changeRun = (id: string) => { setJobId(id); setStretch(null); router.replace(id === ALL ? address(mode, pair) : `/?job=${id}`); };
  const changeMode = (m: Mode) => {
    map?.closePopup(); setMode(m); setStretch(null); setSelected(null); trackEvent("Map", "Survey view", m);
    window.history.replaceState(null, "", `${BASE_PATH}${address(m, pair)}`);
  };
  const changePair = (p: [string, string]) => {
    map?.closePopup(); setPair(p); setStretch(null); trackEvent("Map", "Compare periods", p.join("-"));
    window.history.replaceState(null, "", `${BASE_PATH}${address("compare", p)}`);
  };
  // On phones the map reframes itself when it reappears; not when it reappears to show a chosen place
  const holdFit = useRef(false);
  const onMapReady = useCallback((m: LeafletMap) => setMap(m), []);
  useEffect(() => { if (tab === "map") setTimeout(() => map?.invalidateSize({ pan: false }), 50); }, [tab, map]);
  const select = (d: PotholeDetection) => {
    setSelected(d.id);
    holdFit.current = tab === "list";
    setTab("map");
    setTimeout(() => { map?.invalidateSize(); map?.flyTo([d.latitude, d.longitude], 18, { duration: 1.5 }); }, FLY_AFTER);
  };

  const all = jobId === ALL;
  const single = !all ? data?.jobs[0] : undefined;
  const s = single?.stats as Record<string, string | number> | undefined;
  const threshold = data?.jobs.length ? Math.min(...data.jobs.map((j) => Number(j.stats?.conf_threshold ?? 0))) : 0;
  const view: Mode = !all || !surveys ? "all" : mode === "compare" && !pair ? "latest" : mode;
  const comparing = view === "compare" && !!surveys && !!pair;
  const byId = useMemo(() => new Map((data?.detections ?? []).map((d) => [d.id, d])), [data]);
  const pairStretches = useMemo(() => (comparing ? surveys!.pairs[pair!.join("-")] ?? [] : []), [comparing, surveys, pair]);
  const stretches = useMemo(() => pairStretches.filter((x) => inStretchArea(x, area)), [pairStretches, area]);
  // In the compare view the area lists count the compared detections, whatever their certainty
  const confOk = useMemo(() => comparing
    ? pairStretches.flatMap((x) => [...x.a, ...x.b]).map((id) => byId.get(id)).filter((d): d is PotholeDetection => !!d)
    : (data?.detections ?? []).filter((d) => d.confidence >= minConf && (view !== "latest" || !d.drivenAgain)),
  [data, minConf, view, comparing, pairStretches, byId]);
  const shown = useMemo(() => confOk.filter((d) => inArea(d, area)), [confOk, area]);
  const allCount = useMemo(() => (view === "latest" ? (data?.detections ?? []).filter((d) => d.confidence >= minConf && inArea(d, area)).length : 0), [data, minConf, view, area]);
  const pickStretch = (x: Stretch) => {
    holdFit.current = tab === "list";
    setStretch(x); setTab("map");
    setTimeout(() => { map?.invalidateSize(); map?.flyTo(midOf(x), 16, { duration: 1.5 }); }, FLY_AFTER);
  };
  useEffect(() => {  // from a countrywide view, move to where the changes are; keep a closer view as it is
    if (!map || !comparing || !pairStretches.length || map.getZoom() >= 11) return;
    const to = flagged(pairStretches);
    const t = setTimeout(() => map.getContainer().clientWidth && map.fitBounds((to.length ? to : pairStretches).map(midOf), { padding: [50, 50], maxZoom: 15 }), FLY_AFTER);
    return () => clearTimeout(t);
  }, [map, comparing, pairStretches]);
  const none = useMemo<PotholeDetection[]>(() => [], []);
  useEffect(() => {  // outline of the deepest area chosen (a province is too large to draw)
    const level = (["ward", "constituency", "district"] as const).find((k) => area[k]);
    if (!level) { setOutline(null); return; }
    let stale = false;  // quick successive choices: ignore a slower, older reply (e.g. the district's)
    api.get<GeoJSON.FeatureCollection>("/api/area", { params: { level, name: area[level], district: area.district } })
      .then(({ data }) => { if (!stale) setOutline(data); }).catch(() => { if (!stale) setOutline(null); });
    return () => { stale = true; };
  }, [area]);
  const sum = (k: string) => (data?.jobs ?? []).reduce((a, j) => a + Number(j.stats?.[k] ?? 0), 0);
  const gpsPct = Math.round((sum("keyframes_with_gps") / Math.max(1, sum("keyframes_processed"))) * 100);
  const meanConf = shown.length ? shown.reduce((a, d) => a + d.confidence, 0) / shown.length : 0;
  const counts = {
    high: shown.filter((d) => d.confidence >= 0.7).length,
    med: shown.filter((d) => d.confidence >= 0.5 && d.confidence < 0.7).length,
    low: shown.filter((d) => d.confidence < 0.5).length,
  };
  const recDate = shown[0] ? dateOf(shown[0].timestamp) : "";

  return (
    <div className="fixed inset-x-0 bottom-0 top-14 flex flex-col overflow-hidden lg:grid lg:grid-cols-[380px_1fr] lg:grid-rows-[minmax(0,1fr)]">
      {/* Mobile: run selector and Map | List switch */}
      <div className="shrink-0 space-y-2 border-b border-rule bg-white px-3 py-2 lg:hidden">
       <div className="flex items-center gap-2">
        <RunSelect jobs={jobs} jobId={jobId} onChange={changeRun} className="min-w-0 flex-1" />
        <div className="flex shrink-0 rounded-lg bg-parchment p-0.5 text-xs font-semibold">
          {(["map", "list"] as const).map((t) => (
            <button key={t} onClick={() => setTab(t)}
              className={`rounded-md px-3 py-1.5 ${tab === t ? "bg-white text-ink shadow-card" : "text-muted"}`}>
              {t === "map" ? "Map" : comparing ? "Changes" : `List · ${shown.length}`}
            </button>
          ))}
        </div>
       </div>
       {all && surveys && <ModeSwitch mode={view} onChange={changeMode} />}
       {comparing && <PeriodSelect periods={surveys!.periods} pair={pair!} onChange={changePair} />}
      </div>

      <aside className={`${tab === "list" ? "flex" : "hidden"} min-h-0 flex-1 flex-col border-r border-rule bg-paper lg:flex`}>
        <div className="hidden border-b border-rule bg-white px-4 py-3 lg:block">
          <label className="text-[11px] font-semibold uppercase tracking-wider text-muted">Trip (dashcam journey)</label>
          <RunSelect jobs={jobs} jobId={jobId} onChange={changeRun} className="mt-1" />
          {all && surveys && <div className="mt-2"><ModeSwitch mode={view} onChange={changeMode} /></div>}
          {comparing && <div className="mt-2"><PeriodSelect periods={surveys!.periods} pair={pair!} onChange={changePair} /></div>}
          {s && (
            <div className="mt-2 flex flex-wrap gap-1.5 text-[11px]">
              {recDate && <span className="rounded bg-parchment px-1.5 py-0.5 text-muted">Recorded {recDate}</span>}
              <span className="rounded bg-parchment px-1.5 py-0.5 text-muted">Footage by {recorderOf(single).name}</span>
              <span className="rounded bg-parchment px-1.5 py-0.5 text-muted">Model {String(s.model)}</span>
              <span className="rounded bg-parchment px-1.5 py-0.5 text-muted">Every {String(s.frame_interval)}th frame</span>
              {Array.isArray((s as Record<string, unknown>).clips_failed) && ((s as Record<string, unknown>).clips_failed as unknown[]).length > 0 && (
                <Link href="/stats" className="rounded bg-amber-50 px-1.5 py-0.5 text-amber-800 underline-offset-2 hover:underline"
                  title="Some footage could not be read from the drive, so part of this trip has no detections. Details on the Statistics page.">
                  {((s as Record<string, unknown>).clips_failed as unknown[]).length} clip(s) missing</Link>
              )}
            </div>
          )}
        </div>
        {error && <div className="mx-4 mt-2 rounded-md bg-red-50 px-2 py-1.5 text-xs text-red-700">{error}</div>}

        <div className="scroll-thin min-h-0 flex-1 overflow-y-auto">
          {data && !comparing && (
            <Section title="Summary">
              <div className="grid grid-cols-2 gap-2">
                <Kpi value={shown.length} label={<>Detections{view === "latest" && ` of ${allCount.toLocaleString()} in all surveys`} · <span className="font-medium text-accent">{hot ? "hide" : "where?"}</span></>}
                  accent onClick={() => setHot(!hot)} active={hot} />
                {all ? <Kpi value={data.jobs.length} label="Trips recorded" />
                     : <Kpi value={new Set(shown.map((d) => d.frameIndex)).size} label="Frames with potholes" />}
                <Kpi value={`${gpsPct}%`} label={`Frames with a GPS position (${sum("keyframes_with_gps")} of ${sum("keyframes_processed")})`} />
                <Kpi value={`${(meanConf * 100).toFixed(0)}%`} label="Average certainty" />
              </div>
              {all && surveys && <p className="mt-2 text-[11px] leading-snug text-muted">{view === "latest"
                ? "Each road shows its most recent trip. An older detection is hidden once a later trip drove the same road in the same direction, even if that trip detected nothing there."
                : "Every trip is shown, so a road driven several times has several sets of markers."}</p>}
              {data.hidden > 0 && <p className="mt-2 text-[11px] leading-snug text-muted"><b className="text-ink">{data.hidden.toLocaleString()}</b> {data.hidden === 1 ? "detection" : "detections"} from {all ? "all trips" : "this trip"} {data.hidden === 1 ? "is" : "are"} hidden,
                because they show no road damage: for example a kerb, a vehicle or scenery. About 4 in 10 of the markers shown are real road damage. <Link className="text-accent underline" href="/about#how-many-are-real">How we know</Link>{" · "}<a
                className="text-accent underline" href={detectionsCsvUrl} onClick={() => trackEvent("Map", "Detections CSV")}>Download every detection (CSV)</a></p>}
              {hot && (
                <div className="mt-3 rounded-lg border border-rule bg-white p-2.5 shadow-card">
                  <div className="mb-1.5 flex items-center text-[11px] font-semibold uppercase tracking-wider text-muted">
                    Where the detections are
                    {Object.keys(area).length > 0 && <button onClick={() => changeArea({})} className="ml-auto normal-case tracking-normal text-accent">Show all</button>}
                  </div>
                  <Hotspots detections={confOk} area={area} onPick={(a) => { changeArea(a); setTab("map"); }} />
                </div>
              )}
              {all && <p className="mt-2 text-[11px] text-muted">Footage by {[...new Map(data.jobs.map((j) => recorderOf(j)).map((c) => [c.name, c])).values()]
                .map((c, i) => <span key={c.name}>{i > 0 && ", "}{c.url ? <a className="text-accent underline" href={c.url} target="_blank" rel="noreferrer">{c.name}</a> : c.name}</span>)}.</p>}
            </Section>
          )}

          {data && !comparing && (
            <Section title="How sure the model is" right={<span className="text-xs font-semibold tabular-nums">showing {(minConf * 100).toFixed(0)}% and above</span>}>
              <input type="range" min={threshold} max={0.9} step={0.05} value={minConf}
                onChange={(e) => setMinConf(+e.target.value)} className="w-full" aria-label="Minimum certainty" />
              <p className="mt-1 text-[11px] leading-snug text-muted">Every detection has a score for how sure the detection model is that it is a pothole. Move the slider right to hide the less certain ones.</p>
              <div className="mt-2 flex flex-wrap gap-x-3 gap-y-1 text-xs text-muted">
                {[["High ≥70%", counts.high, 0.8], ["Medium 50–69%", counts.med, 0.6], ["Low <50%", counts.low, 0.4]].map(([l, n, c]) => (
                  <span key={l as string} className="flex items-center gap-1.5">
                    <span className="inline-block h-2.5 w-2.5 rounded-full" style={{ background: confColour(c as number) }} />
                    {l as string} <b className="text-ink">{n as number}</b>
                  </span>
                ))}
              </div>
            </Section>
          )}

          {data && (
            <Section key={comparing ? "area-compare" : "area"} title="Area" collapsible defaultOpen={!comparing} right={Object.keys(area).length > 0 &&
              <button onClick={() => changeArea({})} className="text-xs font-semibold text-rust">Clear</button>}>
              <AreaFilter detections={confOk} area={area} onChange={changeArea} />
              <p className="mt-2 text-[11px] text-muted">2016–2021 electoral boundaries.{STATIC_MODE && " Area outlines are drawn in the live app only."}</p>
              <Representatives area={area} />
            </Section>
          )}

          <Section title="Navigate" collapsible defaultOpen={false}>
            <MapSidebar map={map} onGo={() => setTab("map")} />
          </Section>

          {comparing && data ? <ComparePanel stretches={stretches} pair={pair!} selected={stretch} onSelect={pickStretch} /> : <>
          <div className="sticky top-0 z-[1] flex items-center border-b border-rule bg-paper/95 px-4 py-2.5 backdrop-blur">
            <h2 className="text-[11px] font-semibold uppercase tracking-wider text-muted">Detections</h2>
            <span className="ml-2 rounded-full bg-ink px-2 py-0.5 text-[11px] font-semibold text-white">{shown.length}</span>
            <span className="ml-auto text-[11px] text-muted">tap one to see it on the map</span>
          </div>
          {data ? <ResultsTable detections={shown} onSelect={select} selectedId={selected} />
                : !error && <Skeleton />}
          </>}
        </div>

        {data?.geojsonUrl && !STATIC_MODE && (
          <div className="flex gap-2 border-t border-rule bg-white px-4 py-2.5">
            <a className="flex-1 rounded-md border border-rule px-2 py-1.5 text-center text-xs font-medium hover:bg-parchment"
              href={assetUrl(data.geojsonUrl)} target="_blank" rel="noreferrer">Download GeoJSON</a>
            {!PUBLIC_MODE && single && <a className="flex-1 rounded-md border border-rule px-2 py-1.5 text-center text-xs font-medium hover:bg-parchment"
              href={assetUrl(`/data/${single.id}/map.html`)} target="_blank" rel="noreferrer">Standalone map</a>}
          </div>
        )}
      </aside>

      <section className={`${tab === "map" ? "block" : "hidden"} relative min-h-0 flex-1 lg:block`}>
        <PotholeMap detections={comparing ? none : shown}
          compare={comparing ? { stretches, pair: pair!, byId, selected: stretch, onSelect: setStretch } : null} tracks={data?.tracks ?? []} outline={outline} refit={tab === "map" ? refit : -1} hold={holdFit} onMapReady={onMapReady} selectedId={selected}
          onPickArea={(a) => { map?.closePopup(); trackEvent("Map", "Popup area link", (["ward", "constituency", "district", "province"] as const).find((k) => a[k]) ?? ""); changeArea(a); }} focus={Object.keys(area).length > 0} />
        {data && (
          <button onClick={() => { map?.closePopup(); setRefit((r) => r + 1); }} title="Reset the map to show all the detections in view"
            className="absolute left-[10px] top-[84px] z-[450] grid h-[34px] w-[34px] place-items-center rounded-[4px] border-2 border-black/20 bg-white bg-clip-padding text-ink hover:bg-parchment"
            aria-label="Reset map view">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5" /><circle cx="12" cy="12" r="2.5" fill="currentColor" stroke="none" /></svg>
          </button>
        )}
        {data ? (comparing ? <CompareLegend pair={pair!} /> : <><Legend /><Legend compact /></>)
              : !error && <div className="absolute inset-0 z-[450]"><MapLoading label="Loading detections…" /></div>}
      </section>
    </div>
  );
}

export default function ResultsPage() {
  return <Suspense fallback={<div className="p-6">Loading…</div>}><ResultsView /></Suspense>;
}
