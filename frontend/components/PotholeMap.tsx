"use client";

import { useEffect, useState } from "react";
import { CircleMarker, GeoJSON, LayerGroup, LayersControl, MapContainer, Polyline, Popup, TileLayer, Tooltip, useMap } from "react-leaflet";
import L, { type Map as LeafletMap, type LatLngTuple } from "leaflet";
import MarkerClusterGroup from "react-leaflet-cluster";
import { assetUrl, confColour, confLabel, mapsLink, type PotholeDetection } from "@/lib/api";
import { loadReps, type Reps } from "@/lib/reps";
import type { Area } from "@/components/AreaFilter";
import { trackEvent } from "@/lib/analytics";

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
  focus?: boolean; // an area is chosen: frame its potholes, not every route
}

const V = { textAlign: "right", color: "#1A1D2E" } as const;
/** Area name in a popup: a link that filters the map to that area. */
function AreaLink({ name, area, onPick }: { name: string; area: Area; onPick?: (a: Area) => void }) {
  if (!onPick) return <>{name}</>;
  return <a href="#" className="rcm-link" title={`Show only potholes in ${name}`}
    onClick={(e) => { e.preventDefault(); onPick(area); }}>{name}</a>;
}

function FitBounds({ detections, tracks, outline, refit, focus }: {
  detections: PotholeDetection[]; tracks: [number, number][][]; outline?: GeoJSON.FeatureCollection | null; refit?: unknown; focus?: boolean;
}) {
  const map = useMap();
  useEffect(() => {
    // Phone layout: the map is hidden (0 px) while the List tab is shown. Fitting then gives a wrong
    // view, and fitting at the moment it reappears is cut short by the resize that follows, so wait
    // until the container has its size, resize first, then fit.
    const fit = () => {
      if (!map.getContainer().clientWidth) return;
      map.invalidateSize({ pan: false });
      if (outline?.features.length) {  // an area is chosen: frame its outline
        const b = L.geoJSON(outline).getBounds();
        if (b.isValid()) { map.fitBounds(b, { padding: [30, 30], maxZoom: 17, animate: true, duration: 2 }); return; }
      }
      const pts: LatLngTuple[] = [
        ...(focus && detections.length ? [] : tracks.flat().map(([lon, lat]) => [lat, lon] as LatLngTuple)),
        ...detections.map((d) => [d.latitude, d.longitude] as LatLngTuple),
      ];
      if (pts.length) map.fitBounds(pts, { padding: [40, 40], maxZoom: 17, animate: true, duration: 2 });
    };
    const t = setTimeout(fit, 120);
    return () => clearTimeout(t);
  }, [detections, tracks, outline, refit, focus, map]);
  return null;
}

export default function PotholeMap({ detections, tracks, onMapReady, selectedId, outline, refit, onPickArea, focus }: Props) {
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
          pathOptions={{ color: "#0f766e", weight: 4, opacity: 0.75, lineCap: "round" }}>
          <Tooltip>Dashcam route</Tooltip>
        </Polyline>
      ))}
      <MarkerClusterGroup chunkedLoading iconCreateFunction={clusterIcon} maxClusterRadius={45} disableClusteringAtZoom={17} showCoverageOnHover={false}>
      {detections.map((d) => {
        const sel = d.id === selectedId;
        return (
          <CircleMarker key={d.id} center={[d.latitude, d.longitude]} radius={sel ? 11 : 7 + 6 * d.confidence}
            pathOptions={{ color: sel ? "#1A1D2E" : "#ffffff", weight: sel ? 3 : 2, fillColor: confColour(d.confidence), fillOpacity: 0.95 }}>
            <Popup maxWidth={360}>
              <a href={assetUrl(d.frameImage)} target="_blank" rel="noreferrer">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={assetUrl(d.cropImage ?? d.frameImage)} alt="Frame with detected pothole" />
              </a>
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
                  <tr><td>Position</td><td style={{ textAlign: "right" }}>
                    <a className="rcm-link" href={mapsLink(d.latitude, d.longitude)} target="_blank" rel="noreferrer" title="Open in Google Maps"
                      onClick={() => trackEvent("Map", "Google Maps link")}>
                      {Math.abs(d.latitude).toFixed(6)}°{d.latitude < 0 ? "S" : "N"}, {d.longitude.toFixed(6)}°E ↗</a></td></tr>
                  {d.seen != null && d.seen > 1 && <tr><td>Seen in</td><td style={{ textAlign: "right", color: "#1A1D2E" }}>{d.seen} frames</td></tr>}
                  {d.jobTitle && <tr><td>Trip</td><td style={V}>{d.jobTitle}</td></tr>}
                  {d.recordedBy && <tr><td>Footage by</td><td style={V}>{d.recordedBy.url
                    ? <a className="rcm-link" href={d.recordedBy.url} target="_blank" rel="noreferrer">{d.recordedBy.name}</a>
                    : d.recordedBy.name}</td></tr>}
                  {d.gpsInterpolated && <tr><td colSpan={2} style={{ color: "#64748b" }}>Position estimated from nearby GPS readings</td></tr>}
                  {d.speedKmh != null && <tr><td>Vehicle speed</td><td style={{ textAlign: "right", color: "#1A1D2E" }}>{d.speedKmh} km/h</td></tr>}
                </tbody>
              </table>
            </Popup>
          </CircleMarker>
        );
      })}
      </MarkerClusterGroup>
      <FitBounds detections={detections} tracks={tracks} outline={outline} refit={refit} focus={focus} />
      {outline && <GeoJSON key={JSON.stringify(outline.features.map((f) => f.properties))} data={outline}
        style={{ color: "#3B3FB0", weight: 2, fillColor: "#3B3FB0", fillOpacity: 0.06, dashArray: "6 4" }} interactive={false} />}
    </MapContainer>
  );
}
