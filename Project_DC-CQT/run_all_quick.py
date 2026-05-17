import importlib


EXPERIMENTS = [
    "Exp1_capture_probability",
    "Exp2_theory_vs_simulation",
    "Exp3_main_sota_comparison",
    "Exp4_robustness",
    "Exp5_id_distribution",
    "Exp6_fairness_and_tail_latency",
    "Exp7_ablation",
    "Exp8_baseline_fairness",
    "Exp9_oracle_tdma_bound",
    "Exp10_capture_region_heatmap",
]


def main():
    for name in EXPERIMENTS:
        module = importlib.import_module(name)
        module.main(["--quick", "--no-plots"])


if __name__ == "__main__":
    main()
