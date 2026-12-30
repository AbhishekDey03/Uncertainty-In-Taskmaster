"""Shared plot style for the Taskmaster notebooks.

    import plot_style            # applies the style straight away
    plot_style.RED               # single colours by name
    cmap="tm_red"                # sequential (magnitude), registered with matplotlib
    cmap="tm_diverge"            # diverging (below / above a midpoint), centre it on 0

The theme borrows from the show: Taskmaster red and trophy gold on the cream of a task envelope.
The six series colours are checked for colour-blind safety (protanopia/deuteranopia, Machado 2009)
in this order, so take them in order and don't skip around. Every colour clears 3:1 contrast on PAPER.

Symbols in plot text go in raw strings as LaTeX, e.g. r"Spearman $\\rho$", r"$\\chi^2$", r"$\\rightarrow$".
"""

import matplotlib as mpl
import matplotlib.font_manager as fm
from cycler import cycler
from matplotlib.colors import LinearSegmentedColormap

# Series colours, in the order they should be used
RED = "#b3242f"      # Taskmaster red
GOLD = "#b8860b"     # trophy gold
BLUE = "#3d8fd6"
ORANGE = "#d0692a"
INDIGO = "#4a3aa7"
GREEN = "#3f7d3a"
COLORS = [RED, GOLD, BLUE, ORANGE, INDIGO, GREEN]

# Surface and text
PAPER = "#fbf8f1"    # task-envelope cream
INK = "#1c1a17"      # titles, labels
MUTED = "#5b554c"    # ticks, secondary text
GRID = "#e6e0d4"
NEUTRAL = "#8a8379"  # reference lines, "chance", "other"
LIGHT = "#cfc8bb"    # background fills: null distributions, "not significant"
RED_LIGHT = "#e99a94"  # a quieter red, for the less important of a red pair (low contrast: label it)

# Sequential: one hue, light to dark. Diverging: blue / warm grey / red.
tm_red = LinearSegmentedColormap.from_list(
    "tm_red", ["#f6d5d2", "#e99a94", "#d45a55", RED, "#7d1420", "#4a0b13"])
tm_diverge = LinearSegmentedColormap.from_list(
    "tm_diverge", ["#1f5f9e", BLUE, "#a9cdef", "#e9e5dc", "#e99a94", RED, "#7d1420"])

# First installed font wins; DejaVu Sans (ships with matplotlib) fills in missing glyphs.
# Not "Avenir Next": matplotlib only reads the first face of a .ttc, which for that file is the bold one.
_FONTS = ["Avenir", "Helvetica Neue", "Arial", "DejaVu Sans"]


def use(dpi=150, save_dpi=300):
    """Apply the style. Runs on import; call again to change the DPI."""
    installed = {f.name for f in fm.fontManager.ttflist}
    family = [f for f in _FONTS if f in installed]
    for cmap in (tm_red, tm_diverge, tm_red.reversed(), tm_diverge.reversed()):
        if cmap.name not in mpl.colormaps:
            mpl.colormaps.register(cmap)

    mpl.rcParams.update({
        # resolution
        "figure.dpi": dpi,
        "savefig.dpi": save_dpi,
        "savefig.bbox": "tight",
        # font
        "font.family": family,
        "mathtext.fontset": "stixsans",
        "font.size": 10,
        "axes.titlesize": 13,
        "axes.titlelocation": "left",
        "axes.labelsize": 10,
        "legend.fontsize": 9,
        # colours
        "axes.prop_cycle": cycler(color=COLORS),
        "image.cmap": "tm_red",
        "figure.facecolor": PAPER,
        "axes.facecolor": PAPER,
        "savefig.facecolor": PAPER,
        "text.color": INK,
        "axes.labelcolor": INK,
        "axes.edgecolor": MUTED,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        # quiet axes, light grid behind the data
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "axes.axisbelow": True,
        "grid.color": GRID,
        "grid.linewidth": 0.8,
        "legend.frameon": False,
        # marks
        "lines.linewidth": 2,
        "lines.markersize": 6,
        "patch.edgecolor": PAPER,   # thin gap between neighbouring bars
        "patch.linewidth": 0.8,
        "errorbar.capsize": 3,
    })


use()
