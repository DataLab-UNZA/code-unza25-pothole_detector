"""Shared figure style for the paper's data figures (imported by the scripts-potholepaper26-fig_*.py scripts).

Vector PDF, Computer Modern text (matplotlib's bundled cmr10 and cm mathtext, no LaTeX needed) to match elsarticle,
and a fixed detector order with colour, marker and line style so that every series stays distinguishable in
greyscale print.
"""
import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402

# Fixed categorical order (never cycled): colour slot, marker and display name per detector.
DETECTORS = [
    ('samdutse', 'Default (samdutse)', '#257de0', 'o'),
    ('keremberke', 'keremberke', '#f47230', 's'),
    ('rdd2022', 'RDD2022', '#00b894', '^'),
    ('potholepaper26-yolo11n-public', 'YOLO11n (public)', '#f2a600', 'D'),
    ('potholepaper26-yolo11s-public', 'YOLO11s (public)', '#ee7fac', 'v'),
    ('potholepaper26-yolo11n-public_tune', 'YOLO11n (public + local)', '#7b4fb8', 'P'),
    ('potholepaper26-yolo11s-public_tune', 'YOLO11s (public + local)', '#8a5a2b', 'X'),
]
TEXT = '#1f1f1f'
MUTED = '#6b6b6b'
GRID = '#dddddd'
TEXT_WIDTH_IN = 6.3  # elsarticle preprint text width, about 160 mm


def setup():
    plt.rcParams.update({
        'text.usetex': False,
        'font.family': 'serif',
        'font.serif': ['cmr10', 'DejaVu Serif'],
        'mathtext.fontset': 'cm',
        'axes.formatter.use_mathtext': True,
        'font.size': 9, 'axes.labelsize': 9, 'xtick.labelsize': 8, 'ytick.labelsize': 8, 'legend.fontsize': 7.5,
        'axes.edgecolor': MUTED, 'axes.labelcolor': TEXT, 'xtick.color': MUTED, 'ytick.color': MUTED,
        'axes.spines.top': False, 'axes.spines.right': False,
        'axes.grid': True, 'grid.color': GRID, 'grid.linewidth': 0.5,
        'lines.linewidth': 1.2, 'legend.frameon': False,
        'pdf.fonttype': 42, 'savefig.bbox': 'tight', 'savefig.pad_inches': 0.02,
    })
