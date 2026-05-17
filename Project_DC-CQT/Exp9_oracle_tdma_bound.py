import sys

from experiment_common import FORMAL_TAG_VALUES, QUICK_TAG_VALUES, parse_args, run_grid
from models import PhysicalParams, ScenarioConfig


def main(argv=None):
    args = parse_args(argv, "results/exp9_oracle_tdma_bound")
    values = QUICK_TAG_VALUES if args.quick else FORMAL_TAG_VALUES
    runs = args.runs or (1 if args.quick else 30)
    run_grid(
        x_axis="TOTAL_TAGS",
        x_values=values,
        algorithms=["Oracle-TDMA", "Graph-Coloring TDMA", "CA-QT", "DC-CQT-Safe"],
        base_config=ScenarioConfig(total_tags=values[0], binary_length=48, seed=91),
        base_params=PhysicalParams(epc_commit_probability=0.98, capture_threshold_db=6.0),
        runs=runs,
        output_dir=args.output_dir,
        make_plots=not args.no_plots,
        config_update=lambda c, v: setattr(c, "total_tags", int(v)),
        plot_name="exp9_oracle_tdma_bound",
    )


if __name__ == "__main__":
    main(sys.argv[1:])
