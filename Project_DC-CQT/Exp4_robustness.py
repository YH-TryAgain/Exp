import sys

from analytics import summarize
from experiment_common import MAIN_SOTA_ALGORITHMS, parse_args, stable_seed
from models import PhysicalParams, ScenarioConfig
from protocols import ALGORITHM_LIBRARY, result_to_record, run_protocol
from scenario import generate_tags


def _sweeps(quick: bool):
    if quick:
        return {
            "rho_c": [0.9, 0.98],
            "xi": [1e-5, 1e-3],
            "z0_db": [3.0, 9.0],
            "N0": [1e-10, 1e-8],
        }
    return {
        "rho_c": [0.8, 0.9, 0.95, 0.98, 1.0],
        "xi": [1e-5, 1e-4, 1e-3, 1e-2],
        "z0_db": [0.0, 3.0, 6.0, 9.0, 12.0],
        "N0": [1e-11, 1e-10, 1e-9, 1e-8],
    }


def _apply_param(params: PhysicalParams, name: str, value: float) -> None:
    if name == "rho_c":
        params.epc_commit_probability = float(value)
    elif name == "xi":
        params.r2r_residual_factor = float(value)
    elif name == "z0_db":
        params.capture_threshold_db = float(value)
    elif name == "N0":
        params.noise_power = float(value)


def main(argv=None):
    args = parse_args(argv, "results/exp4_robustness")
    runs = args.runs or (1 if args.quick else 20)
    algorithms = MAIN_SOTA_ALGORITHMS[:5]
    records = []
    base_config = ScenarioConfig(total_tags=20 if args.quick else 100, binary_length=48, seed=41)

    for param_name, values in _sweeps(args.quick).items():
        for value in values:
            for run_id in range(runs):
                config = ScenarioConfig(**base_config.__dict__)
                config.seed = stable_seed(base_config.seed, run_id, param_name, value)
                params = PhysicalParams(epc_commit_probability=0.98)
                _apply_param(params, param_name, value)
                params.reader_distance = config.reader_distance_ratio * config.reader_radius
                tags = generate_tags(config)
                for algorithm in algorithms:
                    result = run_protocol(
                        ALGORITHM_LIBRARY[algorithm],
                        tags,
                        config,
                        params,
                        seed=config.seed + len(algorithm),
                    )
                    record = result_to_record(result, config, params, run_id)
                    record["robustness_case"] = f"{param_name}={value:g}"
                    record["robustness_param"] = param_name
                    record["robustness_value"] = value
                    records.append(record)
    summarize(
        records,
        x_axis="robustness_case",
        output_dir=args.output_dir,
        make_plots=not args.no_plots,
        plot_name="exp4_robustness",
    )


if __name__ == "__main__":
    main(sys.argv[1:])
