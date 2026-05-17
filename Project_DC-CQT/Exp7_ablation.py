import sys

from experiment_common import ABLATION_ALGORITHMS, parse_args, run_grid
from models import PhysicalParams, ScenarioConfig


def main(argv=None):
    args = parse_args(argv, "results/exp7_ablation")
    values = [16, 32] if args.quick else [100, 200, 500, 1000]
    runs = args.runs or (1 if args.quick else 30)
    run_grid(
        x_axis="TOTAL_TAGS",
        x_values=values,
        algorithms=ABLATION_ALGORITHMS,
        base_config=ScenarioConfig(total_tags=values[0], binary_length=48, seed=71),
        base_params=PhysicalParams(epc_commit_probability=0.95),
        runs=runs,
        output_dir=args.output_dir,
        make_plots=not args.no_plots,
        config_update=lambda c, v: setattr(c, "total_tags", int(v)),
        plot_name="exp7_ablation",
    )


if __name__ == "__main__":
    main(sys.argv[1:])
