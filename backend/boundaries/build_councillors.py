"""Build councillors_2026_matched.json from leaders_2026_councillors.csv (2026 ward councillors and
mayors or council chairpersons, collected from each council's own gov.zm site, e.g. its "Civic Leaders"
page, because ECZ had not published 2026 ward results). A ward is matched to the 2016-2021 ward layer
only if exactly one ward of that name lies in the given 2016-2021 district. Run: python boundaries/build_councillors.py"""
import csv, json, re
from collections import Counter
from pathlib import Path

HERE = Path(__file__).parent
# 2026 spellings that differ from the 2016–2021 layer (same ward). Pemba District wards sit under Choma in that layer
ALIASES = {("Livingstone", "Mosi-o-Tunya"): "Musi-o-tunya", ("Livingstone", "Simoonga"): "Simonga",
           ("Mufulira", "Murundu"): "Mulundu",
           ("Choma", "Habankululu"): "Habunkululu", ("Choma", "Hamaunda"): "Hamaundu"}
norm = lambda s: re.sub(r"[^a-z]", "", s.lower().replace("’", "'"))


def main():
    rows = list(csv.DictReader(open(HERE / "leaders_2026_councillors.csv")))
    feats = json.loads((HERE / "wards_2016_2021.geojson").read_text())["features"]
    layer = Counter((norm(f["properties"]["district"] or ""), norm(f["properties"]["ward"] or "")) for f in feats)
    # key on the layer's own spelling, which is what the app looks up
    names = {(norm(f["properties"]["district"] or ""), norm(f["properties"]["ward"] or "")):
             f'{f["properties"]["district"]}|{f["properties"]["ward"]}' for f in feats}
    wards, unmatched = {}, {}
    for r in rows:
        key = f'{r["district_2016"]}|{r["ward"]}'
        nk = (norm(r["district_2016"]), norm(ALIASES.get((r["district_2016"], r["ward"]), r["ward"])))
        n = layer[nk]
        if n == 1:
            wards[names[nk]] = {k: r[k] for k in ("council", "councillor", "head_title", "head", "source_url", "collected")}
        else:
            unmatched[key] = "no 2016-2021 ward with this name in the district" if n == 0 else "ward name not unique"
    (HERE / "councillors_2026_matched.json").write_text(json.dumps(
        {"source": "Council websites (gov.zm), e.g. https://www.chipatacouncil.gov.zm/?page_id=1818",
         "councils": sorted({r["council"] for r in rows}), "wards": wards, "unmatched": unmatched},
        indent=1, ensure_ascii=False))
    print(f"{len(rows)} councillors, {len(wards)} matched; unmatched: {', '.join(unmatched) or 'none'}")


if __name__ == "__main__":
    main()
