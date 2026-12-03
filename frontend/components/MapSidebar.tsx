"use client";

import { useState } from "react";
import type { Map as LeafletMap } from "leaflet";
import { PROVINCES } from "@/lib/api";

type Tab = "Province" | "Place" | "Coordinates";

export default function MapSidebar({ map, onGo }: { map: LeafletMap | null; onGo?: () => void }) {
  const [tab, setTab] = useState<Tab>("Province");
  const [q, setQ] = useState("");
  const [lat, setLat] = useState("");
  const [lng, setLng] = useState("");
  const [msg, setMsg] = useState<string | null>(null);

  const fly = (la: number, lo: number, z: number) => { onGo?.(); setTimeout(() => { map?.invalidateSize(); map?.flyTo([la, lo], z, { duration: 2 }); }, 60); };

  const search = async () => {
    setMsg(null);
    if (!q.trim()) return;
    try {
      const url = `https://nominatim.openstreetmap.org/search?format=json&limit=1&q=${encodeURIComponent(q + ", Zambia")}`;
      const r = await fetch(url, { headers: { "Accept-Language": "en-GB" } });
      const j = await r.json();
      if (!j.length) return setMsg("No match found.");
      fly(parseFloat(j[0].lat), parseFloat(j[0].lon), 15);
      setMsg(j[0].display_name);
    } catch { setMsg("Search failed (no internet?)."); }
  };

  const goGps = () => {
    const la = parseFloat(lat), lo = parseFloat(lng);
    if (Number.isNaN(la) || Number.isNaN(lo) || Math.abs(la) > 90 || Math.abs(lo) > 180) return setMsg("Invalid coordinates.");
    setMsg(null);
    fly(la, lo, 17);
  };

  const input = "w-full rounded-md border border-rule bg-white px-2.5 py-1.5 text-sm outline-none focus:border-rust focus:ring-2 focus:ring-orange-100";

  return (
    <div>
      <div className="flex rounded-lg bg-parchment p-0.5 text-xs font-medium">
        {(["Province", "Place", "Coordinates"] as Tab[]).map((t) => (
          <button key={t} onClick={() => { setTab(t); setMsg(null); }}
            className={`flex-1 rounded-md py-1.5 transition ${tab === t ? "bg-white text-ink shadow-card" : "text-muted hover:text-ink"}`}>{t}</button>
        ))}
      </div>
      <div className="mt-2.5">
        {tab === "Province" && (
          <select className={input} defaultValue="" onChange={(e) => {
            const p = PROVINCES[e.target.value]; if (p) fly(p.lat, p.lng, p.zoom);
          }}>
            <option value="" disabled>Zoom to a province…</option>
            {Object.entries(PROVINCES).map(([name, p]) => <option key={name} value={name}>{name} ({p.capital})</option>)}
          </select>
        )}
        {tab === "Place" && (
          <div className="flex gap-2">
            <input value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => e.key === "Enter" && search()}
              placeholder="e.g. Great East Road, Lusaka" className={input} />
            <button onClick={search} className="rounded-md bg-ink px-3 text-sm text-white hover:bg-slate-700">Go</button>
          </div>
        )}
        {tab === "Coordinates" && (
          <div className="flex gap-2">
            <input value={lat} onChange={(e) => setLat(e.target.value)} placeholder="Lat −15.3954" className={`${input} min-w-0`} />
            <input value={lng} onChange={(e) => setLng(e.target.value)} placeholder="Lon 28.3473" className={`${input} min-w-0`} />
            <button onClick={goGps} className="rounded-md bg-ink px-3 text-sm text-white hover:bg-slate-700">Go</button>
          </div>
        )}
        {msg && <div className="mt-1.5 truncate text-xs text-muted" title={msg}>{msg}</div>}
      </div>
    </div>
  );
}
