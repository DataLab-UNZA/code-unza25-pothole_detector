"use client";

import { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import dynamic from "next/dynamic";
import { useRouter, useSearchParams } from "next/navigation";
import type { Map as LeafletMap } from "leaflet";
import { PUBLIC_MODE, api, assetUrl, confColour, dateOf, type Job, type PotholeDetection, type Results } from "@/lib/api";
import MapSidebar from "@/components/MapSidebar";
import ResultsTable from "@/components/ResultsTable";

const PotholeMap = dynamic(() => import("@/components/PotholeMap"), {
  ssr: false, loading: () => <div className="grid h-full place-items-center text-muted">Loading map…</div>,
});

function Section({ title, children, right }: { title: string; children: React.ReactNode; right?: React.ReactNode }) {
  return (
    <section className="border-b border-rule px-4 py-3.5">
      <div className="mb-2.5 flex items-center">
        <h2 className="text-[11px] font-semibold uppercase tracking-wider text-muted">{title}</h2>
        <div className="ml-auto">{right}</div>
      </div>
      {children}
    </section>
  );
}

function Kpi({ value, label, accent }: { value: React.ReactNode; label: string; accent?: boolean }) {
  return (
    <div className="rounded-lg border border-rule bg-white px-3 py-2.5 shadow-card">
      <div className={`text-2xl font-semibold tabular-nums leading-tight ${accent ? "text-rust" : "text-ink"}`}>{value}</div>
      <div className="mt-0.5 text-[11px] text-muted">{label}</div>
    </div>
  );
}

function ResultsView() {
  const params = useSearchParams();
  const router = useRouter();
  const [jobs, setJobs] = useState<Job[]>([]);
  const [jobId, setJobId] = useState<string | null>(params.get("job"));
  const [res, setRes] = useState<Results | null>(null);
  const [map, setMap] = useState<LeafletMap | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [minConf, setMinConf] = useState(0);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.get<Job[]>("/api/jobs").then(({ data }) => {
      const done = data.filter((j) => j.status === "done");
      setJobs(done);
      if (!jobId && done[0]) setJobId(done[0].id);
    }).catch(() => setError("Cannot reach the backend on port 8000. Is uvicorn running?"));
  }, [jobId]);

  useEffect(() => {
    if (!jobId) return;
    setRes(null); setSelected(null);
    api.get<Results>(`/api/results/${jobId}`).then(({ data }) => {
      setRes(data);
      setMinConf(Number(data.job.stats?.conf_threshold ?? 0));
    }).catch(() => setError("Could not load results."));
  }, [jobId]);

  const onMapReady = useCallback((m: LeafletMap) => setMap(m), []);
  const select = (d: PotholeDetection) => {
    setSelected(d.id);
    map?.flyTo([d.latitude, d.longitude], 18, { duration: 1.5 });
  };

  const s = res?.job.stats as Record<string, string | number> | undefined;
  const threshold = Number(s?.conf_threshold ?? 0);
  const shown = useMemo(() => (res?.detections ?? []).filter((d) => d.confidence >= minConf), [res, minConf]);
  const frames = new Set(shown.map((d) => d.frameIndex)).size;
  const meanConf = shown.length ? shown.reduce((a, d) => a + d.confidence, 0) / shown.length : 0;
  const gpsPct = s ? Math.round((Number(s.keyframes_with_gps) / Math.max(1, Number(s.keyframes_processed))) * 100) : 0;
  const counts = {
    high: shown.filter((d) => d.confidence >= 0.7).length,
    med: shown.filter((d) => d.confidence >= 0.5 && d.confidence < 0.7).length,
    low: shown.filter((d) => d.confidence < 0.5).length,
  };
  const recDate = shown[0] ? dateOf(shown[0].timestamp) : "";

  return (
    <div className="fixed inset-x-0 bottom-0 top-14 grid overflow-hidden grid-rows-[minmax(0,1fr)] lg:grid-cols-[380px_1fr]">
      <aside className="flex min-h-0 flex-col border-r border-rule bg-paper">
        {/* Run selector */}
        <div className="border-b border-rule bg-white px-4 py-3">
          <label className="text-[11px] font-semibold uppercase tracking-wider text-muted">Survey run</label>
          <select className="mt-1 w-full rounded-md border border-rule bg-white px-2.5 py-1.5 text-sm font-medium outline-none focus:border-rust"
            value={jobId ?? ""}
            onChange={(e) => { setJobId(e.target.value); router.replace(`/results?job=${e.target.value}`); }}>
            {!jobs.length && <option value="">No processed videos yet</option>}
            {jobs.map((j) => <option key={j.id} value={j.id}>{j.filename} — processed {j.created_at.replace("T", " ").slice(0, 16)}</option>)}
          </select>
          {s && (
            <div className="mt-2 flex flex-wrap gap-1.5 text-[11px]">
              {recDate && <span className="rounded bg-parchment px-1.5 py-0.5 text-muted">Recorded {recDate}</span>}
              <span className="rounded bg-parchment px-1.5 py-0.5 text-muted">Model {String(s.model)}</span>
              <span className="rounded bg-parchment px-1.5 py-0.5 text-muted">Every {String(s.frame_interval)}th frame</span>
            </div>
          )}
          {error && <div className="mt-2 rounded-md bg-red-50 px-2 py-1.5 text-xs text-red-700">{error}</div>}
        </div>

        <div className="scroll-thin min-h-0 flex-1 overflow-y-auto">
          {s && (
            <Section title="Summary">
              <div className="grid grid-cols-2 gap-2">
                <Kpi value={shown.length} label="Potholes detected" accent />
                <Kpi value={frames} label="Frames with potholes" />
                <Kpi value={`${gpsPct}%`} label={`GPS read (${s.keyframes_with_gps}/${s.keyframes_processed} keyframes)`} />
                <Kpi value={`${(meanConf * 100).toFixed(0)}%`} label="Mean confidence" />
              </div>
            </Section>
          )}

          {res && (
            <Section title="Confidence filter" right={<span className="text-xs font-semibold tabular-nums">≥ {(minConf * 100).toFixed(0)}%</span>}>
              <input type="range" min={threshold} max={0.9} step={0.05} value={minConf}
                onChange={(e) => setMinConf(+e.target.value)} className="w-full" />
              <div className="mt-2 flex gap-3 text-xs text-muted">
                {[["High ≥70%", counts.high, 0.8], ["Medium 50–69%", counts.med, 0.6], ["Low <50%", counts.low, 0.4]].map(([l, n, c]) => (
                  <span key={l as string} className="flex items-center gap-1.5">
                    <span className="inline-block h-2.5 w-2.5 rounded-full" style={{ background: confColour(c as number) }} />
                    {l as string} <b className="text-ink">{n as number}</b>
                  </span>
                ))}
              </div>
            </Section>
          )}

          <Section title="Navigate">
            <MapSidebar map={map} />
          </Section>

          <div className="sticky top-0 z-[1] flex items-center border-b border-rule bg-paper/95 px-4 py-2.5 backdrop-blur">
            <h2 className="text-[11px] font-semibold uppercase tracking-wider text-muted">Detections</h2>
            <span className="ml-2 rounded-full bg-ink px-2 py-0.5 text-[11px] font-semibold text-white">{shown.length}</span>
            <span className="ml-auto text-[11px] text-muted">click to locate</span>
          </div>
          {res ? <ResultsTable detections={shown} onSelect={select} selectedId={selected} />
               : <div className="p-6 text-center text-sm text-muted">{jobId ? "Loading…" : "Choose a survey run above."}</div>}
        </div>

        {res && (
          <div className="flex gap-2 border-t border-rule bg-white px-4 py-2.5">
            <a className="flex-1 rounded-md border border-rule px-2 py-1.5 text-center text-xs font-medium hover:bg-parchment"
              href={assetUrl(res.geojsonUrl)} target="_blank" rel="noreferrer">Download GeoJSON</a>
            {!PUBLIC_MODE && <a className="flex-1 rounded-md border border-rule px-2 py-1.5 text-center text-xs font-medium hover:bg-parchment"
              href={assetUrl(res.mapUrl)} target="_blank" rel="noreferrer">Standalone map</a>}
          </div>
        )}
      </aside>

      <section className="relative min-h-[60vh]">
        <PotholeMap detections={shown} track={res?.track ?? []} onMapReady={onMapReady} selectedId={selected} />
        {res && (
          <div className="pointer-events-none absolute bottom-6 left-3 z-[400] rounded-lg border border-rule bg-white/95 px-3 py-2 text-xs shadow-card">
            <div className="mb-1 font-semibold">Pothole confidence</div>
            {[["High (≥70%)", 0.8], ["Medium (50–69%)", 0.6], ["Low (<50%)", 0.4]].map(([l, c]) => (
              <div key={l as string} className="flex items-center gap-2">
                <span className="inline-block h-3 w-3 rounded-full ring-2 ring-white" style={{ background: confColour(c as number) }} />{l as string}
              </div>
            ))}
            <div className="mt-1 flex items-center gap-2">
              <span className="inline-block h-1 w-4 rounded bg-brand opacity-70" />Dashcam route
            </div>
          </div>
        )}
      </section>
    </div>
  );
}

export default function ResultsPage() {
  return <Suspense fallback={<div className="p-6">Loading…</div>}><ResultsView /></Suspense>;
}
