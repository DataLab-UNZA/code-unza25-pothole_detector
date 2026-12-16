"""Figure: attainable recall (confidence floor 0.001) by pothole size at 640-pixel input, full frame against three
overlapping tiles, for the default detector and the two public fine-tuned YOLO11 models.

Reads the table written by scripts-potholepaper26-recall_by_size.py. Run from the paper repository root:
  python3 experiments/scripts-potholepaper26-fig_recall_by_size.py
Output: figures/fig-potholepaper26-recall_by_size.pdf
"""
import importlib.util, os, re

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('fig_style', os.path.join(HERE, 'scripts-potholepaper26-fig_style.py'))
st = importlib.util.module_from_spec(spec)
spec.loader.exec_module(st)
import matplotlib.pyplot as plt  # noqa: E402

TABLE = 'experiments/results/recall_by_size-potholepaper26-final.md'
OUT_PDF = 'figures/fig-potholepaper26-recall_by_size.pdf'
MODELS = ['samdutse', 'potholepaper26-yolo11n-public', 'potholepaper26-yolo11s-public',
          'potholepaper26-yolo11n-public_tune', 'potholepaper26-yolo11s-public_tune']
BINS = ['<16 px', '16-32 px', '>=32 px']
FLOOR = '0.001'
LABELS = [r'$<16$ px', r'$16{-}32$ px', r'$\geq 32$ px']  # mathtext: cmr10 has no < or ≥ glyph


def read_table(path):
    text = open(path).read()
    counts = [int(x) for x in re.search(r'<16 px (\d+), 16-32 px (\d+), >=32 px (\d+)', text).groups()]
    rec = {}
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip('|').split('|')]
        if len(cells) == 6 and cells[1] == FLOOR:
            rec[cells[0]] = [float(c) for c in cells[2:5]]
    return counts, rec


def main():
    st.setup()
    counts, rec = read_table(TABLE)
    names = {k: l for k, l, _, _ in st.DETECTORS}
    colours = {k: c for k, _, c, _ in st.DETECTORS}
    fig, axes = plt.subplots(2, 3, figsize=(st.TEXT_WIDTH_IN, 4.6), sharey=True)
    axes = axes.ravel()
    axes[-1].axis('off')
    x = np.arange(len(BINS))
    w = 0.38
    for ax, m in zip(axes, MODELS):
        full, tiles = rec[m], rec[m + '-tiles3x1']
        b1 = ax.bar(x - w / 2 - 0.01, full, w, color=colours[m], edgecolor=colours[m], label='Full frame')
        b2 = ax.bar(x + w / 2 + 0.01, tiles, w, color='white', edgecolor=colours[m], hatch='////', lw=0.9,
                    label='Three tiles')
        for bars in (b1, b2):
            for b in bars:
                ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.012, f'{b.get_height():.2f}',
                        ha='center', va='bottom', fontsize=6.5, color=st.TEXT)
        ax.set_title(names[m], fontsize=8, color=st.TEXT)
        ax.set_xticks(x, [f'{lab}\n($n = {n}$)' for lab, n in zip(LABELS, counts)])
        ax.grid(axis='x', visible=False)
        ax.set_ylim(0, 0.8)
    axes[0].set_ylabel('Recall at confidence 0.001')
    axes[3].set_ylabel('Recall at confidence 0.001')
    axes[0].legend(loc='upper right', fontsize=7)
    fig.supxlabel('Pothole box side at 640-pixel input', fontsize=9, y=-0.03)
    fig.tight_layout()
    fig.savefig(OUT_PDF)
    for m in MODELS:
        print(m, rec[m], rec[m + '-tiles3x1'])


if __name__ == '__main__':
    main()
