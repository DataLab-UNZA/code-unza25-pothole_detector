"use client";

import { assetUrl, confColour, confLabel, timeOf, type PotholeDetection } from "@/lib/api";

export default function ResultsTable({ detections, onSelect, selectedId }: {
  detections: PotholeDetection[]; onSelect: (d: PotholeDetection) => void; selectedId?: string | null;
}) {
  if (!detections.length) return <div className="p-6 text-center text-sm text-muted">No detections at this confidence.</div>;
  return (
    <ul className="divide-y divide-rule">
      {detections.map((d, i) => {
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
  );
}
