import argparse
import hashlib
from typing import Iterable, List, Sequence, Type

from analytics import summarize
from models import PhysicalParams, ScenarioConfig
from protocols import ALGORITHM_LIBRARY, BaseProtocol, result_to_record, run_protocol
from scenario import generate_tags


MAIN_SOTA_ALGORITHMS = [
    "DC-CQT-Safe",
    "SD-CGQT-style",
    "LAPCT-style",
    "EAQ-CBB-style",
    "SUBF-CGDFSA-style",
    "NLHQT-style",
    "TDMA-QT",
    "Colorwave-DCS",
]

FINAL_MAIN_BASELINES = [
    "Single-Reader CQT",
    "Graph-Coloring TDMA",
    "CA-QT",
    "DC-CQT-Safe",
]

FORMAL_TAG_VALUES = [100, 200, 500, 1000, 2000, 5000, 10000]
QUICK_TAG_VALUES = [16, 32]

MULTI_READER_BASELINES = [
    "DC-CQT-Safe",
    "Oracle-TDMA",
    "Single-Reader CQT",
    "Graph-Coloring TDMA",
    "CA-QT",
    "TDMA-QT",
    "Colorwave-DCS",
    "DCS",
    "Pulse",
    "BLSync-style",
]

STRICT_TDMA_BASELINES = [
    "SD-CGQT-TDMA",
    "LAPCT-TDMA",
    "NLHQT-TDMA",
]

ABLATION_ALGORITHMS = [
    "DC-CQT-Safe",
    "DC-CQT-NoDoubleCapture",
    "DC-CQT-NoRollback",
    "TDMA-DC-CQT",
]


def parse_args(argv, default_output: str):
    parser = argparse.ArgumentParser()
    parser.add_argument("--quick", action="store_true", help="Use a tiny deterministic grid for smoke tests.")
    parser.add_argument("--output-dir", default=default_output)
    parser.add_argument("--no-plots", action="store_true")
    parser.add_argument("--runs", type=int, default=None)
    return parser.parse_args(argv)


def stable_seed(base_seed: int, run_id: int, x_axis: str, x_value) -> int:
    payload = f"{base_seed}|{run_id}|{x_axis}|{x_value}".encode("utf-8")
    digest = hashlib.sha256(payload).hexdigest()
    return base_seed + run_id * 1009 + int(digest[:8], 16) % 1000003


def run_grid(
    *,
    x_axis: str,
    x_values: Sequence,
    algorithms: Sequence[str],
    base_config: ScenarioConfig,
    base_params: PhysicalParams,
    runs: int,
    output_dir: str,
    make_plots: bool,
    config_update=None,
    params_update=None,
    max_slots: int | None = None,
    plot_name: str | None = None,
):
    records = []
    for x_value in x_values:
        for run_id in range(runs):
            config = ScenarioConfig(**base_config.__dict__)
            params = PhysicalParams(**base_params.__dict__)
            if config_update:
                config_update(config, x_value)
            if params_update:
                params_update(params, x_value)
            params.reader_distance = config.reader_distance_ratio * config.reader_radius
            config.seed = stable_seed(base_config.seed, run_id, x_axis, x_value)
            tags = generate_tags(config)
            for algorithm in algorithms:
                result = run_protocol(
                    ALGORITHM_LIBRARY[algorithm],
                    tags,
                    config,
                    params,
                    seed=config.seed + len(algorithm),
                    max_slots=max_slots,
                )
                record = result_to_record(result, config, params, run_id)
                record[x_axis] = x_value
                records.append(record)
    return summarize(records, x_axis=x_axis, output_dir=output_dir, make_plots=make_plots, plot_name=plot_name)
