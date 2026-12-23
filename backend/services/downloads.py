"""Downloads that keep every detection, also those hidden on the map, with the rule that hides them (HOWTO §36)."""
import csv
import io

from .surveys import RULES, hidden_rules

COLUMNS = ["id", "trip", "timestamp", "latitude", "longitude", "certainty", "province", "district", "constituency", "ward",
           "speed_kmh", "seen_in_frames", "position_estimated", "box_left", "box_top", "box_right", "box_bottom", "hidden_rule"]


def rule_text(rules):
    return "; ".join(RULES[r] for r in rules or ())


def detections_csv(rows_by_job):
    """rows_by_job: (job id, stored detections with bbox) pairs. One row per detection; hidden_rule is empty if shown."""
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(COLUMNS)
    for job, ds in rows_by_job:
        off = hidden_rules(ds)
        for d in ds:
            w.writerow([d["id"], job, d["timestamp"], d["latitude"], d["longitude"], d["confidence"],
                        *(d.get(k) for k in ("province", "district", "constituency", "ward", "speed_kmh")), d.get("seen") or 1,
                        "yes" if d.get("gps_interpolated") else "no", *(d.get("bbox") or [""] * 4), rule_text(off.get(d["id"]))])
    return out.getvalue()


def tag_geojson(gj):
    """Adds hidden_rule to every feature of one run's detections.geojson."""
    off = hidden_rules([f["properties"] for f in gj["features"]])
    for f in gj["features"]:
        f["properties"]["hidden_rule"] = rule_text(off.get(f["properties"]["id"])) or None
    return gj
