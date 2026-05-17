import sys

from experiment_common import FORMAL_TAG_VALUES, MULTI_READER_BASELINES, QUICK_TAG_VALUES, STRICT_TDMA_BASELINES, parse_args, run_grid
from models import PhysicalParams, ScenarioConfig


def main(argv=None):
    args = parse_args(argv, "results/exp8_baseline_fairness")
    values = QUICK_TAG_VALUES if args.quick else FORMAL_TAG_VALUES
    runs = args.runs or (1 if args.quick else 30)
    algorithms = MULTI_READER_BASELINES + STRICT_TDMA_BASELINES + [
        "SD-CGQT-style",
        "LAPCT-style",
        "NLHQT-style",
    ]
    run_grid(
        x_axis="TOTAL_TAGS",
        x_values=values,
        algorithms=algorithms,
        base_config=ScenarioConfig(total_tags=values[0], binary_length=48, seed=81),
        base_params=PhysicalParams(epc_commit_probability=0.98, capture_threshold_db=6.0),
        runs=runs,
        output_dir=args.output_dir,
        make_plots=not args.no_plots,
        config_update=lambda c, v: setattr(c, "total_tags", int(v)),
        plot_name="exp8_baseline_fairness",
    )


if __name__ == "__main__":
    main(sys.argv[1:])
