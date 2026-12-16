"""RQ5: totals of the network-scale run and pothole density by district (session 25, December 14, 2026).
Run from the paper repository root:
  python3 experiments/scripts-potholepaper26-network_totals.py
Reads the app jobs written by scripts-potholepaper26-network_run.py (code/pothole_detector/backend/data/jobs/network-*):
stats.json, track.geojson (one line per clip) and detections.geojson (merged within 15 m, confidence >= 0.4).
Track length: segments between consecutive track points, skipping jumps over 500 m (overlay misreadings or gaps).
District: each segment's midpoint and each detection, located in the 2016-2021 constituency boundaries used by the app.
Output: experiments/results/network-potholepaper26-totals.md
"""
import glob, json, math, os
from collections import defaultdict

from shapely.geometry import Point, shape
from shapely.strtree import STRtree

JOBS = 'code/pothole_detector/backend/data/jobs/network-*'
BOUNDS = 'code/pothole_detector/backend/boundaries/constituencies_2016_2021.geojson'
OUT = 'experiments/results/network-potholepaper26-totals.md'
JUMP_M = 500.0
MIN_KM = 20.0  # districts with less driving are listed but not ranked


def hav(a, b):  # (lon, lat)
    p1, p2 = math.radians(a[1]), math.radians(b[1])
    dp, dl = p2 - p1, math.radians(b[0] - a[0])
    return 2 * 6371000.0 * math.asin(math.sqrt(math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2))


def main():
    feats = json.load(open(BOUNDS))['features']
    geoms = [shape(f['geometry']) for f in feats]
    tree = STRtree(geoms)

    def district(lon, lat):
        p = Point(lon, lat)
        for i in tree.query(p):
            if geoms[i].contains(p):
                return f"{feats[i]['properties']['district']} ({feats[i]['properties']['province']})"
        return 'outside'

    rows, km_d, pot_d = [], defaultdict(float), defaultdict(int)
    for j in sorted(glob.glob(JOBS)):
        s = json.load(open(f'{j}/stats.json'))
        km = 0.0
        for f in json.load(open(f'{j}/track.geojson'))['features']:
            c = f['geometry']['coordinates']
            for a, b in zip(c, c[1:]):
                d = hav(a, b)
                if d <= JUMP_M:
                    km += d / 1000
                    km_d[district((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)] += d / 1000
        dets = json.load(open(f'{j}/detections.geojson'))['features']
        for f in dets:
            p = f['properties']
            pot_d[district(p['longitude'], p['latitude'])] += 1
        hours = s['total_frames'] / s['fps'] / 3600
        rows.append({'trip': os.path.basename(j).replace('network-', ''), 'clips': s['clips'], 'hours': hours,
                     'keyframes': s['keyframes_processed'], 'gps': s['keyframes_with_gps'],
                     'interp': s['keyframes_interpolated'], 'skipped': s['keyframes_skipped'],
                     'raw': s['raw_detections'], 'merged': s['detections'], 'proc_h': s['processing_seconds'] / 3600, 'km': km})
    L = ['# Network-scale run: totals and pothole density by district', '',
         '| Trip | Clips | Hours | km | Keyframes | Positioned | Interp. | Skipped | Detections | Merged | Processing (h) | x real time |',
         '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    tot = defaultdict(float)
    for r in rows:
        L.append(f"| {r['trip']} | {r['clips']} | {r['hours']:.2f} | {r['km']:.0f} | {r['keyframes']:,} | {r['gps']:,} | {r['interp']:,} | "
                 f"{r['skipped']:,} | {r['raw']:,} | {r['merged']:,} | {r['proc_h']:.2f} | {r['proc_h'] / r['hours']:.2f} |")
        for k in r:
            if k != 'trip':
                tot[k] += r[k]
    L.append(f"| Total | {tot['clips']:.0f} | {tot['hours']:.2f} | {tot['km']:.0f} | {tot['keyframes']:,.0f} | {tot['gps']:,.0f} | "
             f"{tot['interp']:,.0f} | {tot['skipped']:,.0f} | {tot['raw']:,.0f} | {tot['merged']:,.0f} | {tot['proc_h']:.2f} | "
             f"{tot['proc_h'] / tot['hours']:.2f} |")
    L += ['', f"Positioned share {tot['gps'] / tot['keyframes']:.4f}; with interpolation {(tot['gps'] + tot['interp']) / tot['keyframes']:.4f}; "
          f"skipped {tot['skipped'] / tot['keyframes']:.4f}; potholes per km {tot['merged'] / tot['km']:.3f}", '',
          '## Density by district (merged potholes per km driven)', '', '| District | km | Potholes | Per km |', '|---|---:|---:|---:|']
    for d in sorted(km_d, key=lambda d: -(pot_d[d] / km_d[d] if km_d[d] >= MIN_KM else -1)):
        L.append(f"| {d} | {km_d[d]:.1f} | {pot_d[d]} | {pot_d[d] / km_d[d]:.2f} |" + ('' if km_d[d] >= MIN_KM else ' (under 20 km)'))
    extra = {d: n for d, n in pot_d.items() if d not in km_d}
    if extra:
        L.append(f'\nPotholes in districts with no track: {extra}')
    open(OUT, 'w').write('\n'.join(L) + '\n')
    print('\n'.join(L))


if __name__ == '__main__':
    main()
