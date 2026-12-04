"""Name the province, district, constituency and ward a point falls in.

Boundaries: 2016–2021 electoral wards (1,317) and constituencies (156) from the DataLab
Zambia Electoral Geospatial Dataset (https://doi.org/10.34740/kaggle/dsv/18483094, CC BY 4.0),
simplified to about 50 m for size. Pure Python (no GIS libraries) so it runs on the server as is.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

BOUNDARIES = Path(__file__).resolve().parents[1] / "boundaries"
FIELDS = ("province", "district", "constituency", "ward")


def _rings(geom):
    polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
    return polys  # list of polygons; each is [outer, hole, hole, ...]


def _bbox(polys):
    xs = [x for p in polys for x, _ in p[0]]
    ys = [y for p in polys for _, y in p[0]]
    return min(xs), min(ys), max(xs), max(ys)


def _in_ring(x, y, ring):
    inside, j = False, len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i]
        xj, yj = ring[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def _contains(polys, x, y):
    return any(_in_ring(x, y, p[0]) and not any(_in_ring(x, y, h) for h in p[1:]) for p in polys)


@lru_cache(maxsize=None)
def _layer(name):
    feats = json.loads((BOUNDARIES / name).read_text())["features"]
    out = []
    for f in feats:
        polys = _rings(f["geometry"])
        out.append((_bbox(polys), polys, f["properties"]))
    return out


def _find(name, lon, lat):
    for (x0, y0, x1, y1), polys, props in _layer(name):
        if x0 <= lon <= x1 and y0 <= lat <= y1 and _contains(polys, lon, lat):
            return props
    return None


def lookup(lat: float, lon: float) -> dict:
    """{'province','district','constituency','ward'}; values are None outside the boundaries."""
    w = _find("wards_2016_2021.geojson", lon, lat) or {}
    c = _find("constituencies_2016_2021.geojson", lon, lat) or {}
    return {"province": w.get("province") or c.get("province"), "district": w.get("district") or c.get("district"),
            "constituency": c.get("constituency"), "ward": w.get("ward")}


def annotate(dets: list[dict]) -> list[dict]:
    """Add the four area names to each detection dict (keys as in FIELDS)."""
    for d in dets:
        d.update(lookup(d["latitude"], d["longitude"]))
    return dets


def outline(level: str, name: str, district: str | None = None):
    """GeoJSON FeatureCollection of a ward or constituency (or all wards of a district/province)."""
    if level in ("constituency", "district"):
        # districts from constituencies: some ward records carry the wrong district (e.g. wards near
        # Chama labelled "Chipata" in the 2016-2021 ward layer), so their union would be misleading
        feats = [(p, polys) for _, polys, p in _layer("constituencies_2016_2021.geojson") if p[level] == name]
    elif level in ("ward", "province"):
        feats = [(p, polys) for _, polys, p in _layer("wards_2016_2021.geojson")
                 if p[level] == name and (level != "ward" or not district or p["district"] == district)]
    else:
        feats = []
    return {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": p, "geometry": {"type": "MultiPolygon", "coordinates": polys}}
        for p, polys in feats]}
