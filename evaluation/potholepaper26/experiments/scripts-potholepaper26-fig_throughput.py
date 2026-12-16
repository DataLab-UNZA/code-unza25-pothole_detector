"""Figure: processing time per keyframe against the share of keyframes whose overlay could not be read (skipped),
per clip, for the two overnight network-scale runs on the ThinkPad T14 (detector on one thread). Clean clips are
filled; clips left out because other use of the laptop could not be ruled out are open. The line is an ordinary
least-squares fit on the clean clips of both nights: seconds per keyframe = a + b x share skipped, so b is the extra
time per failed reading.

Inputs: experiments/results/throughput-potholepaper26-night1_per_clip.csv (from
scripts-potholepaper26-throughput_night1_per_clip.py) and throughput-potholepaper26-night2_per_clip.csv.
Run from the paper repository root:  python3 experiments/scripts-potholepaper26-fig_throughput.py
Output: figures/fig-potholepaper26-throughput.pdf
"""
import csv, importlib.util, os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('fig_style', os.path.join(HERE, 'scripts-potholepaper26-fig_style.py'))
st = importlib.util.module_from_spec(spec)
spec.loader.exec_module(st)
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

NIGHTS = [('Night one (December 8, 2026)', 'experiments/results/throughput-potholepaper26-night1_per_clip.csv',
           '#257de0', 'o'),
          ('Night two (December 9, 2026)', 'experiments/results/throughput-potholepaper26-night2_per_clip.csv',
           '#f47230', '^')]
OUT_PDF = 'figures/fig-potholepaper26-throughput.pdf'


def main():
    st.setup()
    fig, ax = plt.subplots(figsize=(st.TEXT_WIDTH_IN * 0.75, 3.0))
    xs, ys = [], []
    for label, path, colour, marker in NIGHTS:
        rows = list(csv.DictReader(open(path)))
        for clean in (False, True):
            sel = [r for r in rows if (r['status'] == 'clean') == clean]
            x = np.array([int(r['skipped']) / int(r['keyframes']) for r in sel])
            y = np.array([float(r['s_per_keyframe']) for r in sel])
            ax.plot(x * 100, y, ls='none', marker=marker, ms=4.5, mec=colour, mew=0.9,
                    mfc=colour if clean else 'white', alpha=0.9 if clean else 0.8, zorder=4 if clean else 3)
            if clean:
                xs += list(x); ys += list(y)
            print(f'{label}: {"clean" if clean else "excluded"} {len(sel)} clips, '
                  f'{sum(float(r["processing_s"]) for r in sel) / max(1, sum(int(r["keyframes"]) for r in sel)):.3f}'
                  ' s per keyframe')
    xs, ys = np.array(xs), np.array(ys)
    b, a = np.polyfit(xs, ys, 1)
    r2 = 1 - ((ys - (a + b * xs)) ** 2).sum() / ((ys - ys.mean()) ** 2).sum()
    gx = np.linspace(0, max(0.6, xs.max()), 50)
    ax.plot(gx * 100, a + b * gx, color=st.TEXT, lw=1.0, zorder=5)
    print(f'fit on {len(xs)} clean clips: {a:.3f} s + {b:.3f} s x share skipped (R^2 {r2:.2f})')
    handles = [Line2D([], [], ls='none', marker=m, mec=c, mfc=c, ms=4.5, label=l) for l, _, c, m in NIGHTS]
    handles += [Line2D([], [], ls='none', marker='o', mec=st.MUTED, mfc=st.MUTED, ms=4.5, label='Clean clip'),
                Line2D([], [], ls='none', marker='o', mec=st.MUTED, mfc='white', ms=4.5,
                       label='Left out (other use possible)'),
                Line2D([], [], color=st.TEXT, lw=1.0,
                       label=f'Fit on clean clips: ${a:.2f}$ s $+$ ${b:.2f}$ s per failed reading')]
    ax.legend(handles=handles, loc='upper center', bbox_to_anchor=(0.5, -0.2), ncol=2, fontsize=7)
    ax.set_xlabel('Keyframes skipped for an unreadable overlay (%)')
    ax.set_ylabel('Processing time per keyframe (s)')
    ax.set_xlim(-1, None)
    ax.set_ylim(0.4, None)
    fig.savefig(OUT_PDF)


if __name__ == '__main__':
    main()
