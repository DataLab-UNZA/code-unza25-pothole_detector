"""Build leaders_2026_mps.csv (raw, as collected) and leaders_2026_matched.json (2016-2021 constituency
-> 2026 MP, only where the match is unambiguous). Run: python boundaries/build_leaders.py <raw.txt>

Source: National Assembly of Zambia, Members of Parliament by constituency
(https://www.parliament.gov.zm/members/constituencies), collected December 4, 2026. ECZ had not
published 2026 National Assembly or councillor results on elections.org.zm at that date.
A member counts as elected in 2026 only if their page's Parliamentary History lists
"<constituency> - 2026 - <party>"."""
import csv, json, re, sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).parent
PROV = {"Cral": "Central", "Celt": "Copperbelt", "Eern": "Eastern", "Lula": "Luapula", "Laka": "Lusaka",
        "Mnga": "Muchinga", "Nern": "Northern", "NWst": "North-Western", "Sern": "Southern", "Wern": "Western"}
BASE = "https://www.parliament.gov.zm/node/"
norm = lambda s: re.sub(r"[^a-z]", "", s.lower().replace("’", "'"))


def main(raw):
    rows = []
    for line in Path(raw).read_text().splitlines():
        name, p, mp, party, cn, mn = line.split("|")
        rows.append({"constituency_2026": name, "province": PROV[p], "mp": mp, "party": party,
                     "verified_2026": "yes" if party else "no",
                     "source_url": BASE + cn, "mp_url": BASE + mn if mn else ""})
    with open(HERE / "leaders_2026_mps.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)

    old = [f["properties"] for f in json.loads((HERE / "constituencies_2016_2021.geojson").read_text())["features"]]
    old_names = {norm(p["constituency"]) for p in old}
    new_by_prov = defaultdict(list)
    for r in rows:
        new_by_prov[r["province"]].append(r)
    matched, unmatched = {}, []
    for p in sorted(old, key=lambda p: (p["province"], p["constituency"])):
        c, cands = p["constituency"], new_by_prov[p["province"]]
        same = [r for r in cands if norm(r["constituency_2026"]) == norm(c)]
        first = norm(c.split()[0])
        # a new 2026 constituency sharing the first word (e.g. Kasama North beside Kasama Central)
        # suggests the 2016-2021 area was split, so the same name may no longer cover the same ground
        split = [r["constituency_2026"] for r in cands if r not in same
                 and norm(r["constituency_2026"].split()[0]) == first and norm(r["constituency_2026"]) not in old_names]
        if len(same) == 1 and not split and same[0]["verified_2026"] == "yes":
            r = same[0]
            matched[c] = {k: r[k] for k in ("constituency_2026", "mp", "party", "source_url")}
        else:
            why = ("no 2026 constituency with this name" if not same else
                   f"possibly split (2026 also has {', '.join(split)})" if split else
                   "2026 member not confirmed on the National Assembly site")
            unmatched.append((p["province"], c, why))
    (HERE / "leaders_2026_matched.json").write_text(json.dumps(
        {"source": "National Assembly of Zambia, https://www.parliament.gov.zm/members/constituencies",
         "collected": "2026-12-04", "constituencies": matched,
         "unmatched": {c: why for _, c, why in unmatched}}, indent=1, ensure_ascii=False))
    print(f"{len(rows)} 2026 constituencies, {sum(r['verified_2026'] == 'yes' for r in rows)} with a confirmed 2026 member;"
          f" {len(matched)}/{len(old)} 2016-2021 constituencies matched")
    for u in unmatched:
        print(" | ".join(u))


if __name__ == "__main__":
    main(sys.argv[1])
