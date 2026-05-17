PLOT_STYLE_PALETTE = [
    {"color": "purple", "linestyle": "-", "marker": "*", "linewidth": 2.8, "markersize": 11, "zorder": 10},
    {"color": "deeppink", "linestyle": "--", "marker": "p", "linewidth": 2.2, "markersize": 8},
    {"color": "blue", "linestyle": ":", "marker": "x", "linewidth": 2.2, "markersize": 8},
    {"color": "green", "linestyle": "-.", "marker": "s", "linewidth": 2.2, "markersize": 8},
    {"color": "red", "linestyle": "-", "marker": "o", "linewidth": 2.0, "markersize": 7},
    {"color": "darkorange", "linestyle": "--", "marker": "^", "linewidth": 2.0, "markersize": 7},
    {"color": "brown", "linestyle": "-", "marker": "d", "linewidth": 2.0, "markersize": 7},
    {"color": "cyan", "linestyle": ":", "marker": "+", "linewidth": 2.0, "markersize": 7},
    {"color": "olive", "linestyle": "-.", "marker": "v", "linewidth": 2.0, "markersize": 7},
    {"color": "gray", "linestyle": "--", "marker": ".", "linewidth": 2.0, "markersize": 7},
]

ALGORITHM_STYLES = {
    "DC-CQT-Safe": PLOT_STYLE_PALETTE[0],
    "CA-QT": PLOT_STYLE_PALETTE[1],
    "Graph-Coloring TDMA": PLOT_STYLE_PALETTE[2],
    "Single-Reader CQT": PLOT_STYLE_PALETTE[3],
    "Oracle-TDMA": PLOT_STYLE_PALETTE[4],
}


def style_for_algorithm(name: str) -> dict:
    if name in ALGORITHM_STYLES:
        return dict(ALGORITHM_STYLES[name])
    index = abs(sum(ord(ch) for ch in name)) % len(PLOT_STYLE_PALETTE)
    return dict(PLOT_STYLE_PALETTE[index])
