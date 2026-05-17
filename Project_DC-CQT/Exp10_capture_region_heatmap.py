import os
import sys

import pandas as pd

from experiment_common import parse_args, stable_seed
from models import PhysicalParams, ScenarioConfig
from physical import estimate_capture_probabilities
from protocols import DCCQTSafe, result_to_record, run_protocol
from scenario import generate_tags


def main(argv=None):
    args = parse_args(argv, "results/exp10_capture_region_heatmap")
    d_values = [0.5, 1.1] if args.quick else [0.2, 0.5, 0.8, 1.1, 1.4, 1.7]
    xi_values = [1e-5, 1e-3] if args.quick else [1e-5, 1e-4, 1e-3, 1e-2]
    z0_values = [3.0, 9.0] if args.quick else [0.0, 3.0, 6.0, 9.0, 12.0]
    runs = args.runs or (1 if args.quick else 10)
    trials = 40 if args.quick else 600
    rows = []

    for d_over_r in d_values:
        for xi in xi_values:
            for z0_db in z0_values:
                perf_records = []
                for run_id in range(runs):
                    seed = stable_seed(101, run_id, "capture_region", f"{d_over_r}-{xi}-{z0_db}")
                    config = ScenarioConfig(
                        total_tags=24 if args.quick else 160,
                        binary_length=48,
                        reader_distance_ratio=float(d_over_r),
                        seed=seed,
                    )
                    params = PhysicalParams(
                        reader_distance=float(d_over_r),
                        reader_radius=1.0,
                        r2r_residual_factor=float(xi),
                        capture_threshold_db=float(z0_db),
                        epc_commit_probability=0.98,
                    )
                    tags = generate_tags(config)
                    result = run_protocol(DCCQTSafe, tags, config, params, seed=seed)
                    perf_records.append(result_to_record(result, config, params, run_id))
                tags_for_q = generate_tags(
                    ScenarioConfig(
                        total_tags=24 if args.quick else 160,
                        binary_length=48,
                        reader_distance_ratio=float(d_over_r),
                        seed=stable_seed(101, 0, "q", f"{d_over_r}-{xi}-{z0_db}"),
                    )
                )
                q = estimate_capture_probabilities(tags_for_q, params, trials=trials, seed=17)
                rows.append(
                    {
                        "D_over_R": d_over_r,
                        "xi": xi,
                        "z0_db": z0_db,
                        "q_DC": q["DC"],
                        "q_R": q["R"],
                        "q_SC": q["SC"],
                        "q_NC": q["NC"],
                        "throughput_tags_per_sec": sum(r["throughput_tags_per_sec"] for r in perf_records) / len(perf_records),
                        "total_slots": sum(r["total_slots"] for r in perf_records) / len(perf_records),
                        "false_removed_tags": sum(r["false_removed_tags"] for r in perf_records) / len(perf_records),
                    }
                )

    os.makedirs(args.output_dir, exist_ok=True)
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(args.output_dir, "capture_region_heatmap.csv"), index=False)
    if not args.no_plots:
        _plot_heatmap(df, args.output_dir)


def _plot_heatmap(df: pd.DataFrame, output_dir: str) -> None:
    try:
        import matplotlib.pyplot as plt
    except Exception:
        return
    try:
        plt.style.use("seaborn-v0_8-whitegrid")
    except Exception:
        pass

    z0_value = sorted(df["z0_db"].unique())[0]
    slice_df = df[df["z0_db"] == z0_value]
    metrics = ["q_DC", "q_SC", "q_NC", "throughput_tags_per_sec"]
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    for ax, metric in zip(axes.ravel(), metrics):
        pivot = slice_df.pivot_table(index="xi", columns="D_over_R", values=metric, aggfunc="mean")
        image = ax.imshow(pivot.values, aspect="auto", origin="lower")
        ax.set_title(f"{metric} at z0={z0_value:g} dB", fontsize=14, fontweight="bold")
        ax.set_xlabel("D/R")
        ax.set_ylabel("xi")
        ax.set_xticks(range(len(pivot.columns)))
        ax.set_xticklabels([f"{v:g}" for v in pivot.columns])
        ax.set_yticks(range(len(pivot.index)))
        ax.set_yticklabels([f"{v:g}" for v in pivot.index])
        fig.colorbar(image, ax=ax, fraction=0.046, pad=0.04)
    fig.tight_layout()
    fig.savefig(os.path.join(output_dir, "capture_region_heatmap.png"), dpi=300, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    main(sys.argv[1:])
