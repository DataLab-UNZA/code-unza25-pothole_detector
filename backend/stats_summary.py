"""Compact payload for the Statistics page: pothole counts per run, area and certainty band, instead of
every detection. Used by GET /api/stats and by export_static.py (data/stats.json)."""


def summarise(jobs, detections_by_job, hidden=None):
    """jobs: list of job dicts; detections_by_job: {job id: [dicts with confidence, province, district,
    constituency, ward]}. Returns {"jobs", "areas": [[province, district, constituency, ward]],
    "counts": [[job index, area index, low (<50%), medium (50-69%), high (70%+)]], "hidden": {job id: [low, medium,
    high]}}. Pass only the detections to show, and the counts of the hidden ones (surveys.split)."""
    areas, area_index, cells = [], {}, {}
    for ji, j in enumerate(jobs):
        for d in detections_by_job.get(j["id"], []):
            a = tuple(d.get(k) for k in ("province", "district", "constituency", "ward"))
            if a not in area_index:
                area_index[a] = len(areas)
                areas.append(list(a))
            c = d["confidence"]
            cells.setdefault((ji, area_index[a]), [0, 0, 0])[2 if c >= 0.7 else 1 if c >= 0.5 else 0] += 1
    return {"jobs": jobs, "areas": areas, "counts": [[ji, ai, *v] for (ji, ai), v in sorted(cells.items())],
            "hidden": hidden or {}}
