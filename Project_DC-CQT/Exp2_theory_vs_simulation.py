import sys
import os

import pandas as pd

from experiment_common import parse_args, run_grid
from models import PhysicalParams, ScenarioConfig
from theory import calibrate_theory_scale, compute_expected_slots


def main(argv=None):
    args = parse_args(argv, "results/exp2_theory_vs_simulation")
    values = [8, 16] if args.quick else [20, 50, 100, 200, 500]
    runs = args.runs or (1 if args.quick else 20)
    summary = run_grid(
        x_axis="TOTAL_TAGS",
        x_values=values,
        algorithms=["DC-CQT-Safe", "TDMA-QT"],
        base_config=ScenarioConfig(total_tags=values[0], binary_length=32, seed=21),
        base_params=PhysicalParams(epc_commit_probability=0.98),
        runs=runs,
        output_dir=args.output_dir,
        make_plots=not args.no_plots,
        config_update=lambda c, v: setattr(c, "total_tags", int(v)),
        plot_name="exp2_theory_vs_simulation",
    )
    theory = compute_expected_slots(max(values), rho_c=0.98)
    observed_by_n = {}
    for n in values:
        observed_by_n[int(n)] = summary[
            (summary["TOTAL_TAGS"] == n)
            & (summary["algorithm"] == "DC-CQT-Safe")
        ]["total_slots_mean"].iloc[0]
    anchor_n = int(values[len(values) // 2])
    calibration_scale = calibrate_theory_scale(theory, observed_by_n, anchor_n=anchor_n)
    rows = []
    for n in values:
        des = observed_by_n[int(n)]
        theory_value = theory[int(n)]
        calibrated_theory_value = theory_value * calibration_scale
        rows.append(
            {
                "TOTAL_TAGS": n,
                "theory_Ln": theory_value,
                "calibrated_theory_Ln": calibrated_theory_value,
                "des_slots_mean": des,
                "relative_error": abs(des - theory_value) / max(theory_value, 1e-12),
                "calibrated_relative_error": abs(des - calibrated_theory_value) / max(calibrated_theory_value, 1e-12),
                "calibration_anchor_n": anchor_n,
                "calibration_scale": calibration_scale,
            }
        )
    pd.DataFrame(rows).to_csv(os.path.join(args.output_dir, "theory_vs_des.csv"), index=False)
    if not args.no_plots:
        _plot_theory_vs_des(pd.DataFrame(rows), args.output_dir)


def _plot_theory_vs_des(df: pd.DataFrame, output_dir: str) -> None:
    try:
        import matplotlib.pyplot as plt
    except Exception:
        return
    try:
        plt.style.use("seaborn-v0_8-whitegrid")
    except Exception:
        pass

    fig, ax = plt.subplots(figsize=(10, 6))
    ax.plot(df["TOTAL_TAGS"], df["des_slots_mean"], marker="o", linewidth=2.8, label="DES")
    ax.plot(df["TOTAL_TAGS"], df["theory_Ln"], marker="s", linewidth=2.2, linestyle="--", label="Raw recurrence")
    ax.plot(
        df["TOTAL_TAGS"],
        df["calibrated_theory_Ln"],
        marker="*",
        linewidth=2.8,
        linestyle="-.",
        label="Calibrated recurrence",
    )
    ax.set_title("Theory vs DES Slot Count", fontsize=18, fontweight="bold")
    ax.set_xlabel("Total Tags", fontsize=14)
    ax.set_ylabel("Slots", fontsize=14)
    ax.grid(True, linestyle="--", alpha=0.7)
    ax.legend(fontsize=11, frameon=True, framealpha=0.85)
    fig.tight_layout()
    fig.savefig(os.path.join(output_dir, "theory_vs_des.png"), dpi=300, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    main(sys.argv[1:])
