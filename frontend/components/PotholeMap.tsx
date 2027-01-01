"use client";

import { useEffect, useRef, useState } from "react";
import { CircleMarker, GeoJSON, LayerGroup, LayersControl, MapContainer, Polyline, Popup, TileLayer, Tooltip, useMap } from "react-leaflet";
import L, { type Map as LeafletMap, type LatLngTuple } from "leaflet";
import MarkerClusterGroup from "react-leaflet-cluster";
import { assetUrl, confColour, confLabel, mapsLink, type PotholeDetection, type Stretch } from "@/lib/api";
import { loadReps, type Reps } from "@/lib/reps";
import type { Area } from "@/components/AreaFilter";
import { trackEvent } from "@/lib/analytics";
import { PERIOD_COLOURS, VERDICTS, dateRange, flagged, longDate, midOf } from "@/lib/surveys";

const clusterIcon = (c: { getChildCount: () => number }) => {
  const n = c.getChildCount();
  const [size, cls] = n < 10 ? [30, "s"] : n < 100 ? [38, "m"] : [46, "l"];
  return L.divIcon({ html: `<div class="rcm-cluster ${cls}" style="width:${size}px;height:${size}px">${n}</div>`,
    className: "", iconSize: L.point(size, size) });
};

interface Props {
  detections: PotholeDetection[];
  tracks: [number, number][][];
  onMapReady: (m: LeafletMap) => void;
  selectedId?: string | null;
  outline?: GeoJSON.FeatureCollection | null;
  refit?: unknown; // changes when the map becomes visible again (phone layout), so it reframes
  onPickArea?: (a: Area) => void; // a ward/constituency/district/province link in a popup applies that filter
  hold?: React.MutableRefObject<boolean>; // set to skip one reframing
  compare?: Compare | null; // compare view: road stretches instead of markers
  focus?: boolean; // an area is chosen: frame its potholes, not every route
}

export interface Compare {
  stretches: Stretch[]; pair: [string, string]; byId: Map<string, PotholeDetection>;
  selected: Stretch | null; onSelect: (s: Stretch) => void;
}

const NOTE = { fewer: "Fewer detected is a reason to look, not proof of a repair.", more: "More detected is a reason to look; light, speed and lane also differ between trips.",
  similar: "The difference is no larger than between trips made weeks apart.", few: "Fewer than 6 detections in the two periods together (at the same frame rate), too few to compare.",
  dark: "At least half of the detections in one of the periods were filmed in the dark, when kerbs and shadows are often mistaken for potholes." } as const;

/** One stretch in the compare view: both counts, when it was driven, and the clearest photos of each period. */
function StretchPopup({ s, c }: { s: Stretch; c: Compare }) {
  const side = (k: "a" | "b") => {
    const ds = s[k].map((id) => c.byId.get(id)).filter((d): d is PotholeDetection => !!d).sort((x, y) => y.confidence - x.confidence);
    return (
      <div style={{ flex: 1, minWidth: 0 }}>
        <div style={{ borderTop: `3px solid ${PERIOD_COLOURS[k]}`, paddingTop: 4 }}><b style={{ fontSize: 18 }}>{s[k].length}</b> in {c.pair[k === "a" ? 0 : 1]}</div>
        <div style={{ fontSize: 11, color: "#5A5F78" }}>{dateRange(k === "a" ? s.dateA : s.dateB)}</div>
        {(k === "a" ? s.adjA : s.adjB) !== s[k].length && <div style={{ fontSize: 11, color: "#5A5F78" }}>about {Math.round(k === "a" ? s.adjA : s.adjB)} at the same frame rate</div>}
        {ds.slice(0, 2).map((d) => (
          <a key={d.id} href={assetUrl(d.cropImage ?? d.frameImage)} target="_blank" rel="noreferrer">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={assetUrl(d.cropImage ?? d.frameImage)} alt={`Detection on ${longDate(d.timestamp)}`} style={{ marginTop: 4, height: 70, width: "100%", objectFit: "cover" }} />
          </a>
        ))}
        {!ds.length && <div style={{ marginTop: 6, fontSize: 11, color: "#5A5F78" }}>Nothing detected</div>}
      </div>
    );
  };
  const [lat, lon] = midOf(s);
  return (
    <div style={{ minWidth: 230 }}>
      <b style={{ fontSize: 14, color: VERDICTS[s.verdict].colour }}>{VERDICTS[s.verdict].label}</b>
      <div style={{ fontSize: 12, color: "#5A5F78" }}>{s.m} m of road{s.area?.ward ? `, ${s.area.ward} ward, ${s.area.district}` : ""}</div>
      <div style={{ display: "flex", gap: 10, marginTop: 8, fontSize: 12 }}>{side("a")}{side("b")}</div>
      <p style={{ margin: "8px 0 4px", fontSize: 11, color: "#5A5F78" }}>{NOTE[s.verdict]}</p>
      <a className="rcm-link" href={mapsLink(lat, lon)} target="_blank" rel="noreferrer" onClick={() => trackEvent("Map", "Google Maps link")}>Open in Google Maps ↗</a>
    </div>
  );
}

function CompareLayer({ c }: { c: Compare }) {
  const rank = { few: 0, dark: 0, similar: 1, more: 2, fewer: 2 };  // flagged stretches drawn last, on top
  const st = [...c.stretches].sort((x, y) => rank[x.verdict] - rank[y.verdict]);
  const popup = (s: Stretch) => <Popup maxWidth={290} autoPanPadding={[20, 20]}><StretchPopup s={s} c={c} /></Popup>;
  return (
    <>
      {st.map((s, i) => {
        const v = VERDICTS[s.verdict], big = s.verdict === "fewer" || s.verdict === "more";
        const on = { click: () => c.onSelect(s) };
        return (
          <LayerGroup key={`${c.pair.join()}-${s.line[0]}-${s.m}-${i}`}>
            <Polyline positions={s.line.map(([lon, lat]) => [lat, lon] as LatLngTuple)} eventHandlers={on}
              pathOptions={{ color: v.colour, weight: v.weight + (s === c.selected ? 4 : 0), opacity: big ? 0.95 : 0.8, lineCap: "round" }}>{popup(s)}</Polyline>
            {big && <CircleMarker center={midOf(s)} radius={8} eventHandlers={on}
              pathOptions={{ color: "#fff", weight: 2, fillColor: v.colour, fillOpacity: 1 }}>{popup(s)}</CircleMarker>}
          </LayerGroup>
        );
      })}
      {c.selected && (["a", "b"] as const).flatMap((k) => c.selected![k].map((id) => {
        const d = c.byId.get(id);
        return d && <CircleMarker key={id} center={[d.latitude, d.longitude]} radius={5} interactive={false}
          pathOptions={{ color: "#fff", weight: 1.5, fillColor: PERIOD_COLOURS[k], fillOpacity: 0.95 }} />;
      }))}
    </>
  );
}

const V = { textAlign: "right", color: "#1A1D2E" } as const;
/** Area name in a popup: a link that filters the map to that area. */
function AreaLink({ name, area, onPick }: { name: string; area: Area; onPick?: (a: Area) => void }) {
  if (!onPick) return <>{name}</>;
  return <a href="#" className="rcm-link" title={`Show only detections in ${name}`}
    onClick={(e) => { e.preventDefault(); onPick(area); }}>{name}</a>;
}

function FitBounds({ detections, tracks, outline, refit, focus, hold, changes }: {
  changes?: LatLngTuple[]; // compare view: the middles of the flagged stretches, framed instead of every route
  hold?: React.MutableRefObject<boolean>;
  detections: PotholeDetection[]; tracks: [number, number][][]; outline?: GeoJSON.FeatureCollection | null; refit?: unknown; focus?: boolean;
}) {
  const map = useMap();
  // Moving the certainty slider or switching view must not move the map, so detections are read, not watched
  const dets = useRef(detections);
  dets.current = detections;
  const spots = useRef(changes);
  spots.current = changes;
  useEffect(() => {
    // Phone layout: the map is hidden (0 px) while the List tab is shown. Fitting then gives a wrong
    // view, and fitting at the moment it reappears is cut short by the resize that follows, so wait
    // until the container has its size, resize first, then fit.
    const fit = () => {
      if (!map.getContainer().clientWidth) return;
      map.invalidateSize({ pan: false });
      if (hold?.current) { hold.current = false; return; }
      if (outline?.features.length) {  // an area is chosen: frame its outline
        const b = L.geoJSON(outline).getBounds();
        if (b.isValid()) { map.fitBounds(b, { padding: [30, 30], maxZoom: 17, animate: true, duration: 2 }); return; }
      }
      if (spots.current?.length) { map.fitBounds(spots.current, { padding: [50, 50], maxZoom: 15 }); return; }
      const pts: LatLngTuple[] = [
        ...(focus && dets.current.length ? [] : tracks.flat().map(([lon, lat]) => [lat, lon] as LatLngTuple)),
        ...dets.current.map((d) => [d.latitude, d.longitude] as LatLngTuple),
      ];
      if (pts.length) map.fitBounds(pts, { padding: [40, 40], maxZoom: 17, animate: true, duration: 2 });
    };
    const t = setTimeout(fit, 120);
    return () => clearTimeout(t);
  }, [tracks, outline, refit, focus, hold, map]);
  return null;
}

export default function PotholeMap({ detections, tracks, onMapReady, selectedId, outline, refit, onPickArea, focus, compare, hold }: Props) {
  const small = typeof window !== "undefined" && window.innerWidth < 768;
  const [reps, setReps] = useState<Reps | null>(null);
  useEffect(() => { loadReps().then(setReps).catch(() => {}); }, []);
  return (
    <MapContainer center={[-13.5, 28]} zoom={6} className="h-full w-full" ref={(m) => { if (m) onMapReady(m); }}>
      <LayersControl position="topright" collapsed={small}>
        <LayersControl.BaseLayer checked name="Topographic">
          {/* Esri topography for the overview; its street detail in Zambia is thin, so OpenStreetMap from zoom 14 */}
          <LayerGroup>
            <TileLayer url="https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}"
              attribution="Tiles &copy; Esri, HERE, Garmin, FAO, NOAA, USGS" maxZoom={13} />
            <TileLayer url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
              attribution="&copy; OpenStreetMap contributors" minZoom={14} maxZoom={19} />
          </LayerGroup>
        </LayersControl.BaseLayer>
        <LayersControl.BaseLayer name="Light grey">
          <LayerGroup>
            <TileLayer url="https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}"
              attribution="Tiles &copy; Esri, HERE, Garmin, OpenStreetMap contributors" maxZoom={19} maxNativeZoom={16} />
            <TileLayer url="https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Reference/MapServer/tile/{z}/{y}/{x}" maxZoom={19} maxNativeZoom={16} />
          </LayerGroup>
        </LayersControl.BaseLayer>
        <LayersControl.BaseLayer name="Satellite">
          <LayerGroup>
            <TileLayer url="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
              attribution="Imagery &copy; Esri, Maxar, Earthstar Geographics" maxZoom={19} />
            <TileLayer url="https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}" maxZoom={19} />
          </LayerGroup>
        </LayersControl.BaseLayer>
        <LayersControl.BaseLayer name="OpenStreetMap">
          <TileLayer url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            attribution="&copy; OpenStreetMap contributors" maxZoom={19} />
        </LayersControl.BaseLayer>
      </LayersControl>
      {tracks.filter((t) => t.length > 1).map((t, i) => (
        <Polyline key={i} positions={t.map(([lon, lat]) => [lat, lon] as LatLngTuple)}
          pathOptions={compare ? { color: "#cbd5e1", weight: 2, opacity: 0.9 } : { color: "#0f766e", weight: 4, opacity: 0.75, lineCap: "round" }}>
          <Tooltip>{compare ? "Not driven in both periods" : "Dashcam route"}</Tooltip>
        </Polyline>
      ))}
      {compare && <CompareLayer c={compare} />}
      <MarkerClusterGroup chunkedLoading iconCreateFunction={clusterIcon} maxClusterRadius={45} disableClusteringAtZoom={17} showCoverageOnHover={false}>
      {detections.map((d) => {
        const sel = d.id === selectedId;
        return (
          <CircleMarker key={d.id} center={[d.latitude, d.longitude]} radius={sel ? 11 : 7 + 6 * d.confidence}
            pathOptions={{ color: sel ? "#1A1D2E" : "#ffffff", weight: sel ? 3 : 2, fillColor: confColour(d.confidence), fillOpacity: 0.95 }}>
            {/* Picture heights are fixed, so that the map makes room for the whole popup before they load */}
            <Popup maxWidth={360} maxHeight={typeof window === "undefined" ? 560 : Math.max(300, Math.min(600, window.innerHeight - (window.innerWidth < 1024 ? 190 : 110)))}>
              <a href={assetUrl(d.originalImage ?? d.frameImage)} target="_blank" rel="noreferrer">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={assetUrl(d.cropImage ?? d.frameImage)} alt="Frame with detected pothole" style={{ width: "100%", height: 170, objectFit: "contain", background: "#1A1D2E", borderRadius: 4 }} />
              </a>
              {d.gpsImage && <figure style={{ margin: "6px 0 0" }}>
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={assetUrl(d.gpsImage)} alt="GPS text in the original image: speed, position, date and time" style={{ width: "100%", aspectRatio: "581 / 132", objectFit: "contain", background: "#1A1D2E", borderRadius: 4 }} />
                <figcaption style={{ marginTop: 2, fontSize: 11, color: "#64748b" }}>GPS text in the original image. Compare it with the position below, which software read from it.</figcaption>
              </figure>}
              {d.originalImage && <p style={{ margin: "6px 0 0", fontSize: 12 }}>
                <a className="rcm-link" href={assetUrl(d.originalImage)} target="_blank" rel="noreferrer">View original image</a>
              </p>}
              <div style={{ display: "flex", alignItems: "center", gap: 8, marginTop: 8 }}>
                <b style={{ fontSize: 14 }}>Pothole detected</b>
                <span style={{ marginLeft: "auto", background: confColour(d.confidence), color: "#fff", borderRadius: 999,
                  padding: "1px 8px", fontSize: 11, fontWeight: 600 }}>
                  {confLabel(d.confidence)} · {(d.confidence * 100).toFixed(1)}%
                </span>
              </div>
              <table style={{ width: "100%", marginTop: 6, fontSize: 12, color: "#5A5F78" }}>
                <tbody>
                  {(() => {
                    const { province, district, constituency, ward } = d;
                    const rows: [string, string | null | undefined, Area][] = [
                      ["Ward", ward, { province: province ?? undefined, district: district ?? undefined, constituency: constituency ?? undefined, ward: ward ?? undefined }],
                      ["Constituency", constituency, { province: province ?? undefined, district: district ?? undefined, constituency: constituency ?? undefined }],
                      ["District", district, { province: province ?? undefined, district: district ?? undefined }],
                      ["Province", province, { province: province ?? undefined }],
                    ];
                    const mp = constituency ? reps?.constituencies[constituency] : undefined;
                    const cl = ward && district ? reps?.wards?.[`${district}|${ward}`] : undefined;
                    return <>
                      {rows.filter(([, v]) => v).map(([k, v, a]) =>
                        <tr key={k}><td>{k}</td><td style={V}><AreaLink name={v as string} area={a} onPick={onPickArea} /></td></tr>)}
                      {mp && <tr><td>MP (2026)</td><td style={V}>
                        <a className="rcm-link" href={mp.source_url} target="_blank" rel="noreferrer">{mp.mp}</a>
                        {mp.party ? ` (${mp.party})` : ", party not listed"}</td></tr>}
                      {cl && <tr><td>Councillor</td><td style={V}>
                        <a className="rcm-link" href={cl.source_url} target="_blank" rel="noreferrer">{cl.councillor}</a></td></tr>}
                      {cl?.head && <tr><td>{cl.head_title}</td><td style={V}>{cl.head}</td></tr>}
                    </>;
                  })()}
                  <tr><td>Time</td><td style={{ textAlign: "right", color: "#1A1D2E" }}>{d.timestamp.replace("T", " ")}</td></tr>
                  <tr><td>{d.gpsInterpolated ? "Position (estimated)" : "Position read"}</td><td style={{ textAlign: "right" }}>
                    <a className="rcm-link" href={mapsLink(d.latitude, d.longitude)} target="_blank" rel="noreferrer" title="Open in Google Maps"
                      onClick={() => trackEvent("Map", "Google Maps link")}>
                      {Math.abs(d.latitude).toFixed(6)}°{d.latitude < 0 ? "S" : "N"}, {d.longitude.toFixed(6)}°E ↗</a></td></tr>
                  {d.drivenAgain !== undefined && <tr><td>Survey</td><td style={V}>{d.drivenAgain
                    ? `Road driven again by ${longDate(d.drivenAgain)}` : "Latest on this road"}</td></tr>}
                  {d.seen != null && d.seen > 1 && <tr><td>Seen in</td><td style={{ textAlign: "right", color: "#1A1D2E" }}>{d.seen} frames</td></tr>}
                  {d.jobTitle && <tr><td>Trip</td><td style={V}>{d.jobTitle}</td></tr>}
                  {d.recordedBy && <tr><td>Footage by</td><td style={V}>{d.recordedBy.url
                    ? <a className="rcm-link" href={d.recordedBy.url} target="_blank" rel="noreferrer">{d.recordedBy.name}</a>
                    : d.recordedBy.name}</td></tr>}
                  {d.gpsInterpolated && <tr><td colSpan={2} style={{ color: "#64748b" }}>Position estimated from nearby GPS readings</td></tr>}
                  {d.speedKmh != null && <tr><td>Vehicle speed</td><td style={{ textAlign: "right", color: "#1A1D2E" }}>{d.speedKmh} km/h</td></tr>}
                </tbody>
              </table>
              <div style={{ marginTop: 6, fontSize: 12, color: "#64748b" }}>This marker may cover more than one pothole.</div>
            </Popup>
          </CircleMarker>
        );
      })}
      </MarkerClusterGroup>
      <FitBounds changes={compare ? flagged(compare.stretches).map(midOf) : undefined} detections={detections} tracks={tracks} outline={outline} refit={refit} focus={focus} hold={hold} />
      {outline && <GeoJSON key={JSON.stringify(outline.features.map((f) => f.properties))} data={outline}
        style={{ color: "#3B3FB0", weight: 2, fillColor: "#3B3FB0", fillOpacity: 0.06, dashArray: "6 4" }} interactive={false} />}
    </MapContainer>
  );
}
