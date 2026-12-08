"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { Area } from "@/components/AreaFilter";

type Mp = { constituency_2026: string; mp: string; party: string; source_url: string };
type Cllr = { council: string; councillor: string; head_title: string; head: string; source_url: string; collected: string };
type Data = { source: string; collected: string; constituencies: Record<string, Mp>; unmatched: Record<string, string>; wards?: Record<string, Cllr> };

let cache: Promise<Data> | null = null;

/** MP for the chosen constituency (2026, matched to 2016–2021 boundaries only where unambiguous). Neutral by design. */
export default function Representatives({ area }: { area: Area }) {
  const [data, setData] = useState<Data | null>(null);
  useEffect(() => {
    if (!area.constituency) return;
    cache ??= api.get<Data>("/api/representatives").then((r) => r.data);
    cache.then(setData).catch(() => { cache = null; });
  }, [area.constituency]);
  if (!area.constituency || !data) return null;
  const mp = data.constituencies[area.constituency];
  const why = data.unmatched[area.constituency];
  const cl = area.ward && area.district ? data.wards?.[`${area.district}|${area.ward}`] : undefined;
  return (
    <div className="mt-3 rounded-lg border border-rule bg-white px-3 py-2.5 text-sm shadow-card">
      <div className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-muted">Representatives</div>
      <div className="text-[11px] text-muted">Member of Parliament, {mp ? mp.constituency_2026 : area.constituency}</div>
      {mp ? <div className="font-medium">{mp.mp} <span className="font-normal text-muted">({mp.party || "party not listed"})</span></div>
          : <div className="text-xs text-muted">Not shown: {why ?? "no 2026 match"}.</div>}
      {area.ward && (
        <>
          <div className="mt-2 text-[11px] text-muted">Ward councillor, {area.ward}</div>
          {cl ? (
            <>
              <div className="font-medium">{cl.councillor}</div>
              {cl.head && (
                <>
                  <div className="mt-2 text-[11px] text-muted">{cl.head_title}, {cl.council}</div>
                  <div className="font-medium">{cl.head}</div>
                </>
              )}
              <div className="mt-1 text-[11px] text-muted">Source: <a className="underline" href={cl.source_url} target="_blank" rel="noreferrer">{cl.council} website</a>, collected {new Date(cl.collected + "T12:00:00").toLocaleDateString("en-US", { month: "long", day: "numeric", year: "numeric" })}.</div>
            </>
          ) : <div className="text-xs text-muted">Not shown: ECZ has not yet published 2026 councillor results, and this ward is not yet matched from a council website.</div>}
        </>
      )}
      <p className="mt-2 text-[11px] leading-snug text-muted">
        Source: <a className="underline" href={mp?.source_url ?? "https://www.parliament.gov.zm/members/constituencies"} target="_blank" rel="noreferrer">National Assembly of Zambia</a> (2026 elections; ECZ had not published National Assembly results), collected December 4, 2026 and re-checked December 6, 2026.
        Shown only where a 2026 constituency clearly matches the 2016–2021 boundary used on this map.
      </p>
    </div>
  );
}
