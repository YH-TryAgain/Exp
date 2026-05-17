import sys
import os

import pandas as pd

from experiment_common import MAIN_SOTA_ALGORITHMS, parse_args, run_grid
from models import PhysicalParams, ScenarioConfig
from protocols import ALGORITHM_LIBRARY, run_protocol
from scenario import generate_tags


def main(argv=None):
    args = parse_args(argv, "results/exp6_fairness_and_tail_latency")
    values = [0.5, 1.1] if args.quick else [0.2, 0.5, 0.8, 1.1, 1.4]
    runs = args.runs or (1 if args.quick else 30)
    summary = run_grid(
        x_axis="D_over_R",
        x_values=values,
        algorithms=MAIN_SOTA_ALGORITHMS[:5],
        base_config=ScenarioConfig(total_tags=80 if not args.quick else 20, binary_length=48, seed=61),
        base_params=PhysicalParams(epc_commit_probability=0.98),
        runs=runs,
        output_dir=args.output_dir,
        make_plots=not args.no_plots,
        config_update=lambda c, v: setattr(c, "reader_distance_ratio", float(v)),
        plot_name="exp6_fairness_and_tail_latency",
    )
    rows = []
    for d_over_r in values:
        config = ScenarioConfig(
            total_tags=80 if not args.quick else 20,
            binary_length=48,
            seed=6100 + int(d_over_r * 100),
            reader_distance_ratio=float(d_over_r),
        )
        params = PhysicalParams(epc_commit_probability=0.98, reader_distance=float(d_over_r))
        tags = generate_tags(config)
        for algorithm in MAIN_SOTA_ALGORITHMS[:5]:
            result = run_protocol(ALGORITHM_LIBRARY[algorithm], tags, config, params, seed=config.seed + len(algorithm))
            delays = sorted(result.tag_delay_slots.values())
            total = len(delays)
            for idx, delay in enumerate(delays, start=1):
                rows.append(
                    {
                        "D_over_R": d_over_r,
                        "algorithm": algorithm,
                        "tag_delay_slots": delay,
                        "cdf": idx / max(1, total),
                    }
                )
    if rows:
        os.makedirs(args.output_dir, exist_ok=True)
        pd.DataFrame(rows).to_csv(os.path.join(args.output_dir, "tag_delay_cdf.csv"), index=False)


if __name__ == "__main__":
    main(sys.argv[1:])
