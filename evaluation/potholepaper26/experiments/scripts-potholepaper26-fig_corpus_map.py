"""Figure: where the raw dashcam corpus was recorded, with the evaluation (test) frames by test region and the
fine-tuning pool frames, on Zambia's province boundaries (dissolved from the 2016-2021 constituency boundaries used
for area attribution in the Road Condition Monitor).

Track positions are the overlay readings of the position probe (one keyframe per minute of footage); readings outside
Zambia's bounding box, or implying a jump of more than 5 km from the previous reading of the same clip, are dropped as
misreadings. Consecutive readings of a trip are joined when they are at most three minutes and 5 km apart. Each
evaluation frame is placed at the probe reading of its clip nearest in time; frames from the YouTube recordings
(2023 to 2024, Lusaka) and the 35 raw test frames whose clips were not probed have no position and are not shown.
Run from the paper repository root:  python3 experiments/scripts-potholepaper26-fig_corpus_map.py
Output: figures/fig-potholepaper26-corpus_map.pdf
"""
import collections, csv, importlib.util, json, math, os
from datetime import datetime

from shapely.geometry import shape
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('fig_style', os.path.join(HERE, 'scripts-potholepaper26-fig_style.py'))
st = importlib.util.module_from_spec(spec)
spec.loader.exec_module(st)
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

PROBE = 'datasets/db-potholepaper26-footage_position_probe.jsonl'
SPLIT = 'datasets/evalset/db-potholepaper26-evalset-split.csv'
BOUNDS = 'code/pothole_detector/backend/boundaries/constituencies_2016_2021.geojson'
OUT_PDF = 'figures/fig-potholepaper26-corpus_map.pdf'
BBOX = (21.9, 33.8, -18.2, -8.1)  # lon min, lon max, lat min, lat max
REGIONS = [('test_lusaka', 'Test frames, Lusaka', '#257de0', 'o'),
           ('test_muchinga', 'Test frames, Muchinga corridor', '#f47230', '^'),
           ('test_eastern', 'Test frames, Eastern', '#00b894', 's')]


def km(a, b):
    dy = (a[1] - b[1]) * 111.0
    dx = (a[0] - b[0]) * 111.0 * math.cos(math.radians((a[1] + b[1]) / 2))
    return math.hypot(dx, dy)


def when(p):
    """Recording time in seconds: clip start (from the file name) plus offset; robust to unread overlay times."""
    return datetime.strptime(p['start'], '%Y%m%d%H%M%S').timestamp() + p['t_s']


def main():
    st.setup()
    probe = [json.loads(l) for l in open(PROBE)]
    by_clip = collections.defaultdict(list)
    for p in probe:
        if p.get('lat') is None or not (BBOX[0] <= p['lon'] <= BBOX[1] and BBOX[2] <= p['lat'] <= BBOX[3]):
            continue
        by_clip[(p['trip'], os.path.basename(p['path']))].append(p)
    kept = []
    for (trip, clip), ps in by_clip.items():
        ps.sort(key=lambda p: p['t_s'])
        prev = None
        for p in ps:
            if prev is not None and km((p['lon'], p['lat']), (prev['lon'], prev['lat'])) > 5:
                continue
            kept.append(p)
            prev = p
    by_trip = collections.defaultdict(list)
    for p in kept:
        by_trip[p['trip']].append(p)

    fig, ax = plt.subplots(figsize=(st.TEXT_WIDTH_IN * 0.85, st.TEXT_WIDTH_IN * 0.72))
    gj = json.load(open(BOUNDS))
    prov = collections.defaultdict(list)
    for f in gj['features']:
        prov[f['properties']['province']].append(shape(f['geometry']).buffer(0))
    for name, geoms in sorted(prov.items()):
        u = unary_union(geoms)
        for poly in getattr(u, 'geoms', [u]):
            x, y = poly.exterior.xy
            ax.fill(x, y, color='#f4f4f4', zorder=0)
            ax.plot(x, y, color='#9a9a9a', lw=0.5, zorder=1)
        c = u.representative_point()
        ax.text(c.x, c.y, name, fontsize=6.5, color=st.MUTED, ha='center', va='center', style='italic', zorder=2)
    n_seg = 0
    for trip, ps in by_trip.items():
        ps.sort(key=when)
        for a, b in zip(ps, ps[1:]):
            dt = when(b) - when(a)
            if 0 < dt <= 180 and km((a['lon'], a['lat']), (b['lon'], b['lat'])) <= 5:
                ax.plot([a['lon'], b['lon']], [a['lat'], b['lat']], color='#333333', lw=1.0, zorder=6,
                        solid_capstyle='round')
                n_seg += 1
    # Evaluation frames at the nearest probe reading of their clip.
    by_name = collections.defaultdict(list)
    for p in kept:
        by_name[os.path.basename(p['path'])].append(p)
    pts = collections.defaultdict(list)
    for r in csv.DictReader(open(SPLIT)):
        ps = by_name.get(r['clip'])
        if r['source'] != 'raw' or not ps:
            continue
        p = min(ps, key=lambda q: abs(q['t_s'] - float(r['t_s'])))
        pts[r['region']].append((p['lon'], p['lat']))
    tune = pts.get('tune', [])
    ax.plot([x for x, _ in tune], [y for _, y in tune], ls='none', marker='x', ms=2.6, mew=0.5, color='#8a2be2',
            alpha=0.7, zorder=4)
    for key, _, colour, marker in REGIONS:
        xy = pts.get(key, [])
        ax.plot([x for x, _ in xy], [y for _, y in xy], ls='none', marker=marker, ms=3, mfc='none', mec=colour,
                mew=0.7, alpha=0.8, zorder=5)
    handles = [Line2D([], [], color='#4a4a4a', lw=0.9, label='Dashcam tracks (position probe)')]
    handles += [Line2D([], [], ls='none', marker=m, ms=4, mfc='white', mec=c, mew=0.9,
                       label=f'{l} ($n = {len(pts.get(k, []))}$)') for k, l, c, m in REGIONS]
    handles += [Line2D([], [], ls='none', marker='x', ms=3.5, mew=0.7, color='#8a2be2',
                       label=f'Fine-tuning pool frames ($n = {len(tune)}$)')]
    ax.legend(handles=handles, loc='upper center', bbox_to_anchor=(0.5, -0.11), ncol=2, fontsize=7)
    ax.set_aspect(1 / math.cos(math.radians(13.5)))
    ax.set_xlim(21.9, 33.8)
    ax.set_ylim(-18.2, -8.1)
    ax.grid(False)
    ax.set_xlabel('Longitude (°E)'.replace('°', r'$^\circ$'))
    ax.set_ylabel('Latitude (°)'.replace('°', r'$^\circ$'))
    fig.savefig(OUT_PDF)
    print(f'{len(probe)} probe readings, {len(kept)} kept, {len(by_trip)} trips, {n_seg} segments;',
          {k: len(v) for k, v in pts.items()})


if __name__ == '__main__':
    main()
