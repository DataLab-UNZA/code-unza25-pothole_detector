"use client";

import { useEffect, useState } from "react";
import { assetUrl, confColour, confLabel, timeOf, type PotholeDetection } from "@/lib/api";

export default function ResultsTable({ detections, onSelect, selectedId }: {
  detections: PotholeDetection[]; onSelect: (d: PotholeDetection) => void; selectedId?: string | null;
}) {
  const PAGE = 25;
  const [shown, setShown] = useState(PAGE);
  useEffect(() => setShown(PAGE), [detections]);
  useEffect(() => {  // a detection picked on the map may be further down: show enough rows to include it
    const i = detections.findIndex((d) => d.id === selectedId);
    if (i >= shown) setShown(Math.ceil((i + 1) / PAGE) * PAGE);
  }, [selectedId, detections, shown]);
  if (!detections.length) return <div className="p-6 text-center text-sm text-muted">No detections at this confidence.</div>;
  return (
    <>
    <ul className="divide-y divide-rule">
      {detections.slice(0, shown).map((d, i) => {
        const sel = d.id === selectedId;
        return (
          <li key={d.id}>
            <button onClick={() => onSelect(d)}
              className={`group flex w-full items-center gap-3 px-4 py-2.5 text-left transition ${
                sel ? "bg-orange-50 shadow-[inset_3px_0_0_#ea580c]" : "hover:bg-parchment"}`}>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={assetUrl(d.cropImage ?? d.frameImage)} alt="" loading="lazy"
                className="h-[54px] w-24 shrink-0 rounded-md object-cover ring-1 ring-rule" />
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2">
                  <span className="text-sm font-semibold">#{i + 1}</span>
                  <span className="text-sm tabular-nums text-ink">{timeOf(d.timestamp)}</span>
                  <span className="ml-auto inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-semibold text-white"
                    style={{ background: confColour(d.confidence) }} title={`${confLabel(d.confidence)} confidence`}>
                    {(d.confidence * 100).toFixed(0)}%
                  </span>
                </div>
                {d.ward && <div className="mt-0.5 truncate text-xs text-ink">{d.ward} ward · {d.constituency}</div>}
                <div className="mt-0.5 truncate text-xs tabular-nums text-muted">
                  {Math.abs(d.latitude).toFixed(5)}°S, {d.longitude.toFixed(5)}°E
                  {d.speedKmh != null && <> · {d.speedKmh} km/h</>}
                </div>
                {(d.jobTitle || (d.seen ?? 0) > 1) && <div className="truncate text-[11px] text-muted">
                  {d.jobTitle}{d.jobTitle && (d.seen ?? 0) > 1 && " · "}{(d.seen ?? 0) > 1 && `seen in ${d.seen} frames`}
                </div>}
              </div>
            </button>
          </li>
        );
      })}
    </ul>
    <div className="flex flex-col items-center gap-2 px-4 py-4 text-xs text-muted">
      <span>Showing {Math.min(shown, detections.length)} of {detections.length}</span>
      {shown < detections.length && (
        <button onClick={() => setShown(shown + PAGE)}
          className="rounded-lg border border-rule bg-white px-4 py-2 text-sm font-medium text-ink shadow-card hover:bg-parchment">
          Load {Math.min(PAGE, detections.length - shown)} more
        </button>)}
    </div>
    </>
  );
}
