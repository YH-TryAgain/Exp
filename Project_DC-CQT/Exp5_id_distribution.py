import sys

from experiment_common import MAIN_SOTA_ALGORITHMS, parse_args, run_grid
from models import PhysicalParams, ScenarioConfig


def main(argv=None):
    args = parse_args(argv, "results/exp5_id_distribution")
    values = ["random", "prefixed"] if args.quick else ["random", "sequential", "prefixed", "batch", "zipf-like"]
    runs = args.runs or (1 if args.quick else 20)
    run_grid(
        x_axis="id_distribution",
        x_values=values,
        algorithms=MAIN_SOTA_ALGORITHMS[:5],
        base_config=ScenarioConfig(total_tags=80 if not args.quick else 20, binary_length=48, seed=51),
        base_params=PhysicalParams(epc_commit_probability=0.98),
        runs=runs,
        output_dir=args.output_dir,
        make_plots=not args.no_plots,
        config_update=lambda c, v: setattr(c, "id_distribution", str(v)),
        plot_name="exp5_id_distribution",
    )


if __name__ == "__main__":
    main(sys.argv[1:])
