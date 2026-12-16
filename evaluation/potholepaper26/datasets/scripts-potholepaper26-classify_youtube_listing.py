"""Classify the @LightonPhiriVlogs flat listing into corpus strata (session 02, December 4, 2026).
Rules (title-based, applied in order): trailer/teaser/short (<=60 s) -> exclude; Malawi -> exclude;
cycling/walking -> exclude; title year 2026 -> duplicate of raw VIOFO footage (exclude, already in manifest);
place named in the title is Lusaka -> lusaka_driving (not merely 'Lusaka' inside a road name);
otherwise zambia_other_driving. Year = last 20xx in the title. Region is re-checked later from OCR'd GPS."""
import csv, re, sys

def place(t):
    """'<Town>, Zambia | ...' (2022+ style) or '... | Lusaka Zambia' / '#Lusaka #Zambia' (2020-21 style)."""
    m = re.match(r"^\s*(?:\(\d{4}\)\s*)?(?:\[[^\]]+\]\s*)?([A-Za-z' -]+?),?\s+Zambia\b", t)
    if m: return m.group(1).strip().lower()
    m = re.search(r"#?([A-Za-z]+),?\s*#?Zambia\s*$", t.strip())
    return m.group(1).lower() if m else ''

def cls(dur, t):
    tl = t.lower()
    if re.search(r'trailer|teaser|#shorts', tl) or (dur is not None and dur <= 60): return 'exclude_trailer_or_short'
    if re.search(r'malawi|lilongwe|mchinji|blantyre|zomba', tl): return 'exclude_malawi'
    if re.search(r'cycl|bike|bicycle|walk|two wheels|guided tour|laborator|protest|launderette|cafeteria|symposium|vending|uct|cape town|vaccination|drawing water', tl): return 'exclude_not_car_dashcam'
    y = re.findall(r'(20\d\d)', t)
    if y and y[-1] == '2026': return 'exclude_duplicate_of_raw_2026'
    return 'lusaka_driving' if place(t) == 'lusaka' else 'zambia_other_driving'

if __name__ == '__main__':
    src, out = sys.argv[1], sys.argv[2]
    rows = [l.rstrip('\n').split('\t') for l in open(src, encoding='utf-8')]
    with open(out, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['video_id', 'url', 'duration_s', 'title', 'year', 'series', 'place', 'stratum'])
        for vid, dur, title in rows:
            d = float(dur) if dur not in ('NA', 'None', '') else None
            y = re.findall(r'(20\d\d)', title); s = re.match(r'\[([^\]]+)\]', title)
            w.writerow([vid, f'https://www.youtube.com/watch?v={vid}', d, title, y[-1] if y else '',
                        s.group(1) if s else '', place(title), cls(d, title)])
