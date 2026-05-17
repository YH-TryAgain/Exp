import sys

import pandas as pd

from experiment_common import parse_args
from models import PhysicalParams, ScenarioConfig
from physical import estimate_capture_probabilities
from scenario import generate_tags


def main(argv=None):
    args = parse_args(argv, "results/exp1_capture_probability")
    d_values = [0.5, 1.1] if args.quick else [0.2, 0.5, 0.8, 1.1, 1.4, 1.7]
    collision_sizes = [2, 4, 8] if args.quick else [2, 4, 8, 16, 32]
    trials = 40 if args.quick else 1000
    rows = []
    for d_over_r in d_values:
        for collision_size in collision_sizes:
            config = ScenarioConfig(
                total_tags=collision_size,
                binary_length=32,
                reader_distance_ratio=d_over_r,
                seed=1700 + int(d_over_r * 100) + collision_size,
            )
            params = PhysicalParams(reader_distance=d_over_r, reader_radius=1.0, capture_threshold_db=6.0)
            tags = generate_tags(config)
            probs = estimate_capture_probabilities(tags, params, trials=trials, seed=17 + collision_size)
            rows.append(
                {
                    "D_over_R": d_over_r,
                    "collision_size": collision_size,
                    **{f"q_{k}": v for k, v in probs.items()},
                }
            )
    import os

    os.makedirs(args.output_dir, exist_ok=True)
    df = pd.DataFrame(rows)
    df.to_csv(f"{args.output_dir}/capture_probabilities.csv", index=False)
    if not args.no_plots:
        _plot_capture_probabilities(df, args.output_dir)


def _plot_capture_probabilities(df: pd.DataFrame, output_dir: str) -> None:
    try:
        import matplotlib.pyplot as plt
    except Exception:
        return
    try:
        plt.style.use("seaborn-v0_8-whitegrid")
    except Exception:
        pass

    styles = {
        "q_DC": {"marker": "*", "linewidth": 3.0, "markersize": 11},
        "q_R": {"marker": "D", "linewidth": 2.5, "markersize": 8},
        "q_SC": {"marker": "o", "linewidth": 2.5, "markersize": 8},
        "q_NC": {"marker": "s", "linewidth": 2.5, "markersize": 8},
    }
    sizes = sorted(df["collision_size"].unique()) if "collision_size" in df.columns else [None]
    fig, axes = plt.subplots(len(sizes), 1, figsize=(10, 4.5 * len(sizes)), sharex=True)
    axes = axes if isinstance(axes, list) else getattr(axes, "ravel", lambda: [axes])()
    for ax, collision_size in zip(axes, sizes):
        slice_df = df[df["collision_size"] == collision_size] if collision_size is not None else df
        for metric, style in styles.items():
            if metric in slice_df.columns:
                ax.plot(slice_df["D_over_R"], slice_df[metric], label=metric, **style)
        ax.set_title(f"Capture Event Probabilities (collision size k={collision_size})", fontsize=15, fontweight="bold")
        ax.set_ylabel("Probability", fontsize=13)
        ax.set_ylim(0.0, 1.0)
        ax.grid(True, linestyle="--", alpha=0.7)
        ax.legend(fontsize=10, frameon=True, framealpha=0.85)
    axes[-1].set_xlabel("D/R", fontsize=14)
    fig.tight_layout()
    fig.savefig(f"{output_dir}/capture_probabilities.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    main(sys.argv[1:])
