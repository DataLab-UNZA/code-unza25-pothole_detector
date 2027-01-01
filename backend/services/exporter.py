"""Write detections.geojson, track.geojson and a standalone map.html (plain Leaflet, no build step)."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

STATIC = Path(__file__).resolve().parents[1] / "static"

PROVINCES = {  # provincial capitals; zoom levels from the original presentation notes
    "Lusaka": [-15.4167, 28.2833, 12], "Copperbelt": [-12.9587, 28.6366, 11],
    "Central": [-14.4469, 28.4464, 10], "Southern": [-16.8065, 26.9875, 10],
    "Luapula": [-11.1999, 28.8943, 10], "Eastern": [-13.6333, 32.6500, 9],
    "Northern": [-10.2129, 31.1808, 9], "Muchinga": [-10.5414, 32.0816, 9],
    "North-Western": [-12.1688, 26.3894, 9], "Western": [-15.2484, 23.1274, 9],
}


def to_geojson(detections):
    return {"type": "FeatureCollection", "features": [
        {"type": "Feature",
         "geometry": {"type": "Point", "coordinates": [d["longitude"], d["latitude"]]},
         "properties": {k: d.get(k) for k in ("id", "confidence", "timestamp", "frame_image_path", "crop_image_path",
                                              "frame_index", "video_time", "speed_kmh", "label", "bbox",
                                              "latitude", "longitude", "clip", "seen", "gps_interpolated")}}
        for d in detections]}


def despike(coords, km=1.0):
    """Drop single route points that jump >km away and straight back (a misread GPS digit)."""
    d = lambda a, b: ((a[0] - b[0]) * 108) ** 2 + ((a[1] - b[1]) * 111) ** 2  # km², fine at Zambian latitudes
    out = list(coords[:1])
    for i in range(1, len(coords) - 1):
        if d(out[-1], coords[i]) > km * km and d(coords[i], coords[i + 1]) > km * km and d(out[-1], coords[i + 1]) <= km * km:
            continue
        out.append(coords[i])
    return out + list(coords[-1:]) if len(coords) > 1 else out


def split_jumps(coords, km=1.0, min_pts=5):
    """Split a route at jumps over km (runs of misread GPS digits) and drop the short stray pieces."""
    d = lambda a, b: ((a[0] - b[0]) * 108) ** 2 + ((a[1] - b[1]) * 111) ** 2
    pieces, cur = [], list(coords[:1])
    for a, b in zip(coords, coords[1:]):
        if d(a, b) > km * km:
            pieces.append(cur)
            cur = []
        cur.append(b)
    pieces.append(cur)
    keep = [p for p in pieces if len(p) >= min_pts]
    return keep or [max(pieces, key=len)] if coords else []


def drop_detours(coords, metres=25.0, longest=150, gap=300.0):
    """Drop runs of route points that jump away and later jump back by the same distance (a misread GPS digit).

    The points have no time, so only the shape is used: a misread digit moves every point that has it by the same
    amount, so the jump out and the jump back are equal and opposite. A car that turns round moves in small steps, and
    a dashcam whose text stood still jumps forwards only; neither is touched. A run is kept when dropping it would
    leave a hole of more than `gap` metres in the line."""
    v = lambda a, b: ((b[0] - a[0]) * 107300, (b[1] - a[1]) * 110600)
    size = lambda p: (p[0] ** 2 + p[1] ** 2) ** 0.5
    steps = [v(a, b) for a, b in zip(coords, coords[1:])]
    jumps = [i for i, s in enumerate(steps) if size(s) > metres]
    drop, done = set(), -1
    for n, i in enumerate(jumps):
        if i <= done:
            continue
        for j in jumps[n + 1:]:
            if j - i > longest:
                break
            small = min(size(steps[i]), size(steps[j]))
            left = size((steps[i][0] + steps[j][0], steps[i][1] + steps[j][1]))
            # one or two points may be only a little away; a longer run must be a clear jump
            # a single point that turns back sharply is never a car
            if (left < (0.6 if j - i == 1 and small > 60 else 0.3) * small + (0 if small < 60 else 25)) and (j - i <= 2 or small > 60) \
                    and size(v(coords[i], coords[j + 1])) < gap:
                drop.update(range(i + 1, j + 1))
                done = j
                break
    return [c for k, c in enumerate(coords) if k not in drop]


def trim_ends(coords, metres=60.0, points=5):
    """Drop a few points at either end that lie a jump away from the rest (no jump back to recognise them by)."""
    far = lambda a, b: (((b[0] - a[0]) * 107300) ** 2 + ((b[1] - a[1]) * 110600) ** 2) ** 0.5 > metres
    for _ in range(2):  # once for each end
        cut = [i for i in range(1, min(points, len(coords) - 1) + 1) if far(coords[i - 1], coords[i])]
        coords = coords[cut[-1]:][::-1] if cut else coords[::-1]
    return coords


def clean_lines(coords):
    """Route line(s) for drawing: spikes and misread runs removed, split at remaining big jumps."""
    return [p for q in split_jumps(drop_detours(drop_detours(despike(coords)))) for p in [trim_ends(q)] if len(p) > 1]


def clean_track(gj):
    feats = []
    for f in gj.get("features", []):
        if f["geometry"]["type"] == "LineString":
            feats += [{"type": "Feature", "properties": f.get("properties", {}),
                       "geometry": {"type": "LineString", "coordinates": c}} for c in clean_lines(f["geometry"]["coordinates"])]
        else:
            feats.append(f)
    gj["features"] = feats
    return gj


def write_outputs(job_dir: Path, detections, track, stats, title="Pothole detections"):
    job_dir = Path(job_dir)
    gj = to_geojson(detections)
    (job_dir / "detections.geojson").write_text(json.dumps(gj, indent=1))
    track_gj = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "geometry": {"type": "LineString", "coordinates": despike(track)}, "properties": {}}]
        if len(track) > 1 else []}
    (job_dir / "track.geojson").write_text(json.dumps(track_gj))
    (job_dir / "stats.json").write_text(json.dumps(stats, indent=2))
    dst = job_dir / "leaflet"
    if not dst.exists():
        shutil.copytree(STATIC / "leaflet", dst)
    html = (TEMPLATE.replace("__TITLE__", title)
            .replace("__DATA__", json.dumps(gj))
            .replace("__TRACK__", json.dumps(track))
            .replace("__STATS__", json.dumps(stats))
            .replace("__PROVINCES__", json.dumps(PROVINCES)))
    (job_dir / "map.html").write_text(html, encoding="utf-8")


TEMPLATE = r"""<!doctype html>
<html lang="en-GB"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Pothole map – __TITLE__</title>
<link rel="stylesheet" href="leaflet/leaflet.css">
<script src="leaflet/leaflet.js"></script>
<style>
 :root{--ink:#1f2a2e;--paper:#f4efe4;--accent:#b8352b;--muted:#6b6457;--line:#d8cfbd}
 *{box-sizing:border-box} html,body{margin:0;height:100%;font-family:Georgia,'Times New Roman',serif;color:var(--ink);background:var(--paper)}
 #app{display:grid;grid-template-columns:340px 1fr;height:100%}
 aside{border-right:2px solid var(--ink);display:flex;flex-direction:column;min-height:0;background:var(--paper)}
 header{padding:14px 16px;border-bottom:2px solid var(--ink)}
 h1{font-size:18px;margin:0 0 4px;letter-spacing:.02em} .sub{font-size:12px;color:var(--muted)}
 .stats{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;padding:10px 16px;border-bottom:1px solid var(--line)}
 .stat b{display:block;font-size:20px;color:var(--accent)} .stat span{font-size:11px;color:var(--muted);text-transform:uppercase;letter-spacing:.06em}
 .ctrl{padding:10px 16px;border-bottom:1px solid var(--line);font-size:13px}
 select,input{font:inherit;padding:4px 6px;border:1px solid var(--ink);background:#fffdf7;width:100%;margin-top:4px}
 ul{list-style:none;margin:0;padding:0;overflow:auto;flex:1}
 li{padding:8px 16px;border-bottom:1px solid var(--line);cursor:pointer;font-size:13px;display:flex;gap:10px;align-items:center}
 li:hover{background:#ebe3d2} li img{width:64px;height:36px;object-fit:cover;border:1px solid var(--ink)}
 .conf{font-weight:bold;color:var(--accent)}
 #map{height:100%}
 .leaflet-popup-content{font-family:Georgia,serif;font-size:13px;width:320px!important}
 .leaflet-popup-content img{width:100%;border:1px solid #333;cursor:zoom-in}
 @media (max-width:700px){#app{grid-template-columns:1fr;grid-template-rows:45% 55%}aside{border-right:0;border-bottom:2px solid var(--ink)}}
</style></head><body>
<div id="app">
 <aside>
  <header><h1>Pothole detections</h1><div class="sub" id="sub"></div></header>
  <div class="stats" id="stats"></div>
  <div class="ctrl">Zoom to province<select id="prov"><option value="">— all detections —</option></select></div>
  <ul id="list"></ul>
 </aside>
 <div id="map"></div>
</div>
<script>
const DATA=__DATA__, TRACK=__TRACK__, STATS=__STATS__, PROV=__PROVINCES__;
const map=L.map('map',{zoomControl:true}).setView([-13.5,28],6);
// OpenStreetMap's own tile servers refuse pages opened from disk (file://) and CARTO now needs an API key,
// so Esri's keyless street and satellite layers are used, with OSM kept as an option.
const base={
 'Streets (Esri)':L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}',{maxZoom:19,attribution:'Tiles &copy; Esri, HERE, Garmin, OpenStreetMap contributors'}),
 'Satellite (Esri)':L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',{maxZoom:19,attribution:'Imagery &copy; Esri, Maxar, Earthstar Geographics'}),
 'OpenStreetMap':L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,attribution:'&copy; OpenStreetMap contributors'})};
base['Streets (Esri)'].addTo(map);L.control.layers(base,null,{collapsed:false}).addTo(map);
document.getElementById('sub').textContent=`${STATS.video} · model ${STATS.model} · conf ≥ ${STATS.conf_threshold}`;
document.getElementById('stats').innerHTML=[['Potholes',STATS.detections],['Frames hit',STATS.frames_with_potholes],['Keyframes',STATS.keyframes_with_gps+'/'+STATS.keyframes_processed]]
 .map(([k,v])=>`<div class="stat"><b>${v}</b><span>${k}</span></div>`).join('');
let bounds=[];
if(TRACK.length>1){const ll=TRACK.map(c=>[c[1],c[0]]);L.polyline(ll,{color:'#1f2a2e',weight:4,opacity:.55,dashArray:'6 6'}).addTo(map).bindTooltip('Dashcam route');bounds=bounds.concat(ll);}
const markers={};
DATA.features.forEach((f,i)=>{const p=f.properties,ll=[p.latitude,p.longitude];bounds.push(ll);
 const m=L.circleMarker(ll,{radius:6+10*p.confidence,color:'#5a1410',weight:2,fillColor:'#b8352b',fillOpacity:.8}).addTo(map);
 m.bindPopup(`<img src="${p.crop_image_path||p.frame_image_path}" alt="Detected pothole">
  <div><b>Pothole</b> · confidence <span class="conf">${(p.confidence*100).toFixed(1)}%</span></div>
  <div>${p.timestamp}${p.speed_kmh!=null?' · '+p.speed_kmh+' km/h':''}</div>
  <div>${Math.abs(p.latitude).toFixed(6)}°${p.latitude<0?'S':'N'}, ${p.longitude.toFixed(6)}°E · video ${p.video_time||''}</div>`,{maxWidth:340});
 markers[p.id]=m;
 const li=document.createElement('li');li.innerHTML=`<img src="${p.crop_image_path||p.frame_image_path}" alt=""><div><span class="conf">${(p.confidence*100).toFixed(0)}%</span> ${p.timestamp}<br><small>${p.latitude.toFixed(5)}, ${p.longitude.toFixed(5)}</small></div>`;
 li.onclick=()=>{map.flyTo(ll,17,{duration:2});setTimeout(()=>m.openPopup(),2000)};document.getElementById('list').appendChild(li);});
function fitAll(){ if(bounds.length) map.fitBounds(bounds,{padding:[40,40],maxZoom:17}); }
fitAll();
const sel=document.getElementById('prov');Object.keys(PROV).forEach(k=>{const o=document.createElement('option');o.value=k;o.textContent=k;sel.appendChild(o)});
sel.onchange=()=>{const v=PROV[sel.value];v?map.flyTo([v[0],v[1]],v[2],{duration:2}):fitAll()};
if(!DATA.features.length){document.getElementById('list').innerHTML='<li>No detections above the threshold.</li>'}
</script></body></html>
"""


def thin_line(line, min_m=20.0):
    """Route line for the overview map: 5 decimals (about 1 m) and points at least min_m apart."""
    out = [[round(line[0][0], 5), round(line[0][1], 5)]]
    for x, y in line[1:]:
        px, py = out[-1]
        if ((x - px) * 107000) ** 2 + ((y - py) * 110600) ** 2 >= min_m * min_m:
            out.append([round(x, 5), round(y, 5)])
    last = [round(line[-1][0], 5), round(line[-1][1], 5)]
    if out[-1] != last:
        out.append(last)
    return out
