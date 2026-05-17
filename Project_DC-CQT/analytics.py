import os
import math
from typing import List

import pandas as pd

from constants import CONSTANTS
from plot_config import style_for_algorithm


KPI_COLUMNS = [
    "total_slots",
    "success_slots",
    "idle_slots",
    "collision_slots",
    "identified_tags_count",
    "total_protocol_time_ms",
    "throughput_tags_per_sec",
    "slots_per_identified_tag",
    "system_efficiency",
    "singleton_slot_ratio",
    "tag_identification_efficiency",
    "time_per_identified_tag_ms",
    "energy_per_identified_tag_uj",
    "identification_rate",
    "missed_tags",
    "unsafe_removed_tags",
    "false_removed_tags",
    "unresolved_tags",
    "rn16_captures",
    "ack_count",
    "micro_offset_ack_count",
    "epc_attempts",
    "epc_crc_failures",
    "epc_commit_successes",
    "total_energy_uj",
    "reader_tx_energy_uj",
    "tag_tx_energy_uj",
    "active_tx_energy_uj",
    "tag_listen_energy_uj",
    "coordination_energy_uj",
    "avg_reader_bits",
    "avg_tag_bits",
    "reader_coordination_overhead",
    "sync_overhead_us",
    "micro_offset_overhead_us",
    "dc_events",
    "r_events",
    "sc_events",
    "nc_events",
    "avg_committed_tags_per_collision_slot",
    "mean_tag_delay",
    "p95_tag_delay",
    "p99_tag_delay",
    "jain_fairness",
    "max_stack_depth",
]

PROPOSED_ALGORITHM = "DC-CQT-Safe"


def _safe_divide(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    return numerator.divide(denominator.where(denominator != 0)).fillna(0.0)


def _augment_metrics(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    if "identified_tags_count" not in df.columns:
        if {"identification_rate", "TOTAL_TAGS"} <= set(df.columns):
            df["identified_tags_count"] = df["identification_rate"] * df["TOTAL_TAGS"]
        elif {"epc_commit_successes"} <= set(df.columns):
            df["identified_tags_count"] = df["epc_commit_successes"]

    if "singleton_slot_ratio" not in df.columns:
        if {"success_slots", "total_slots"} <= set(df.columns):
            df["singleton_slot_ratio"] = _safe_divide(df["success_slots"], df["total_slots"])
        elif "system_efficiency" in df.columns:
            df["singleton_slot_ratio"] = df["system_efficiency"]

    if "system_efficiency" not in df.columns and "singleton_slot_ratio" in df.columns:
        df["system_efficiency"] = df["singleton_slot_ratio"]

    if "tag_identification_efficiency" not in df.columns and {"identified_tags_count", "total_slots"} <= set(df.columns):
        df["tag_identification_efficiency"] = _safe_divide(df["identified_tags_count"], df["total_slots"])

    if "time_per_identified_tag_ms" not in df.columns and {"total_protocol_time_ms", "identified_tags_count"} <= set(df.columns):
        df["time_per_identified_tag_ms"] = _safe_divide(df["total_protocol_time_ms"], df["identified_tags_count"])

    if "energy_per_identified_tag_uj" not in df.columns and {"total_energy_uj", "identified_tags_count"} <= set(df.columns):
        df["energy_per_identified_tag_uj"] = _safe_divide(df["total_energy_uj"], df["identified_tags_count"])

    if "reader_tx_energy_uj" not in df.columns and {"avg_reader_bits", "TOTAL_TAGS"} <= set(df.columns):
        df["reader_tx_energy_uj"] = df["avg_reader_bits"] * df["TOTAL_TAGS"] * CONSTANTS.reader_tx_energy_per_bit_uj

    if "tag_tx_energy_uj" not in df.columns and {"avg_tag_bits", "TOTAL_TAGS"} <= set(df.columns):
        df["tag_tx_energy_uj"] = df["avg_tag_bits"] * df["TOTAL_TAGS"] * CONSTANTS.tag_tx_energy_per_bit_uj

    if "active_tx_energy_uj" not in df.columns and {"reader_tx_energy_uj", "tag_tx_energy_uj"} <= set(df.columns):
        df["active_tx_energy_uj"] = df["reader_tx_energy_uj"] + df["tag_tx_energy_uj"]

    if "coordination_energy_uj" not in df.columns and "reader_coordination_overhead" in df.columns:
        df["coordination_energy_uj"] = (
            df["reader_coordination_overhead"] * CONSTANTS.reader_coordination_energy_per_us_uj
        )

    if "tag_listen_energy_uj" not in df.columns and {"total_energy_uj", "active_tx_energy_uj", "coordination_energy_uj"} <= set(df.columns):
        df["tag_listen_energy_uj"] = (
            df["total_energy_uj"] - df["active_tx_energy_uj"] - df["coordination_energy_uj"]
        ).clip(lower=0.0)

    if "min_reference_distance" not in df.columns and "d_min" in df.columns:
        df["min_reference_distance"] = df["d_min"]

    return df


def _write_simulation_parameters(df: pd.DataFrame, output_dir: str) -> None:
    parameter_columns = [
        "BINARY_LENGTH",
        "id_distribution",
        "D_over_R",
        "rho_c",
        "z0_db",
        "xi",
        "min_reference_distance",
        "sync_delay_us",
        "micro_offset_us",
        "baseline_model",
    ]
    available = [col for col in parameter_columns if col in df.columns]
    rows = df[available].drop_duplicates().sort_values(available).reset_index(drop=True) if available else pd.DataFrame()
    for name, value in {
        "tari_us": CONSTANTS.tari_us,
        "rtcal_us": CONSTANTS.rtcal_us,
        "t1_us": CONSTANTS.t1_us,
        "t2_us": CONSTANTS.t2_us,
        "query_bits": CONSTANTS.query_bits,
        "ack_bits": CONSTANTS.ack_bits,
        "rn16_bits": CONSTANTS.rn16_bits,
        "epc_bits": CONSTANTS.epc_bits,
        "reader_tx_energy_per_bit_uj": CONSTANTS.reader_tx_energy_per_bit_uj,
        "tag_tx_energy_per_bit_uj": CONSTANTS.tag_tx_energy_per_bit_uj,
        "tag_listen_power_uj_per_us": CONSTANTS.tag_listen_power_uj_per_us,
        "reader_coordination_energy_per_us_uj": CONSTANTS.reader_coordination_energy_per_us_uj,
        "sync_delay_energy_per_us_uj": CONSTANTS.sync_delay_energy_per_us_uj,
    }.items():
        rows[name] = value
    rows.to_csv(os.path.join(output_dir, "simulation_parameters.csv"), index=False)


def _filter_distinguishing_plot_metrics(summary: pd.DataFrame, kpi_config: dict) -> dict:
    filtered = {}
    for title, config in kpi_config.items():
        mean_col = f"{config['key']}_mean"
        if mean_col not in summary.columns:
            continue
        values = pd.to_numeric(summary[mean_col], errors="coerce").dropna()
        if values.empty:
            continue
        if values.nunique(dropna=True) <= 1:
            continue
        filtered[title] = config
    return filtered


def summarize(
    records: List[dict],
    x_axis: str,
    output_dir: str,
    make_plots: bool = True,
    plot_name: str | None = None,
) -> pd.DataFrame:
    os.makedirs(output_dir, exist_ok=True)
    df = pd.DataFrame(records)
    df = _augment_metrics(df)
    raw_path = os.path.join(output_dir, "raw_results.csv")
    df.to_csv(raw_path, index=False)
    _write_simulation_parameters(df, output_dir)

    grouped = df.groupby([x_axis, "algorithm"], dropna=False)
    rows = []
    for (x_value, algorithm), group in grouped:
        row = {x_axis: x_value, "algorithm": algorithm, "runs": len(group)}
        for col in KPI_COLUMNS:
            if col in group:
                mean = group[col].mean()
                std = group[col].std(ddof=1) if len(group) > 1 else 0.0
                row[f"{col}_mean"] = mean
                row[f"{col}_std"] = std
                row[f"{col}_ci95"] = 1.96 * std / (len(group) ** 0.5) if len(group) > 1 else 0.0
        rows.append(row)
    summary = pd.DataFrame(rows)
    summary.to_csv(os.path.join(output_dir, "summary_ci95.csv"), index=False)

    for col in KPI_COLUMNS:
        if col not in df:
            continue
        pivot = df.pivot_table(index=x_axis, columns="algorithm", values=col, aggfunc="mean")
        pivot.to_csv(os.path.join(output_dir, f"{col}.csv"))

    if make_plots:
        _plot_bgct_style(summary, x_axis, output_dir, plot_name=plot_name)
        _plot_relative_improvements(df, x_axis, output_dir)
    _write_relative_improvement_tables(df, x_axis, output_dir)
    return summary


def _plot_bgct_style(summary: pd.DataFrame, x_axis: str, output_dir: str, plot_name: str | None = None) -> None:
    try:
        import matplotlib.pyplot as plt
    except Exception:
        return

    try:
        plt.style.use("seaborn-v0_8-whitegrid")
    except Exception:
        pass

    kpi_config = {
        "Total Time (ms)": {"key": "total_protocol_time_ms", "ylabel": "Time (ms)"},
        "Throughput (tags/sec)": {"key": "throughput_tags_per_sec", "ylabel": "Tags / Second"},
        "Total Slots": {"key": "total_slots", "ylabel": "Slots"},
        "Slots per Identified Tag": {"key": "slots_per_identified_tag", "ylabel": "Slots / Tag"},
        "Tag Identification Efficiency": {"key": "tag_identification_efficiency", "ylabel": "Tags / Slot"},
        "Singleton Slot Ratio": {"key": "singleton_slot_ratio", "ylabel": "Success Slots / Total Slots"},
        "Total Energy (uJ)": {"key": "total_energy_uj", "ylabel": "Energy (uJ)"},
        "Active TX Energy (uJ)": {"key": "active_tx_energy_uj", "ylabel": "TX Energy (uJ)"},
        "Energy per Identified Tag (uJ)": {"key": "energy_per_identified_tag_uj", "ylabel": "uJ / Tag"},
        "Tag Listen Energy (uJ)": {"key": "tag_listen_energy_uj", "ylabel": "Listen Energy (uJ)"},
        "Sync Overhead (us)": {"key": "sync_overhead_us", "ylabel": "Time (us)"},
        "Micro-offset Overhead (us)": {"key": "micro_offset_overhead_us", "ylabel": "Time (us)"},
        "Avg Reader Bits Sent": {"key": "avg_reader_bits", "ylabel": "Bits"},
        "Avg Tag Bits Sent": {"key": "avg_tag_bits", "ylabel": "Bits"},
        "False Removed Tags": {"key": "false_removed_tags", "ylabel": "Tags"},
        "P95 Tag Delay": {"key": "p95_tag_delay", "ylabel": "Slots"},
        "DC Events": {"key": "dc_events", "ylabel": "Events"},
        "Capture Commits / Collision": {"key": "avg_committed_tags_per_collision_slot", "ylabel": "Tags / Collision"},
    }
    available = _filter_distinguishing_plot_metrics(summary, kpi_config)
    if not available:
        return

    ncols = 3
    nrows = math.ceil(len(available) / ncols)
    fig, axes = plt.subplots(nrows=nrows, ncols=ncols, figsize=(26, 8 * nrows))
    axes = list(axes.flatten()) if hasattr(axes, "flatten") else [axes]

    for ax, (title, config) in zip(axes, available.items()):
        metric = config["key"]
        mean_col = f"{metric}_mean"
        for algorithm, group in summary.groupby("algorithm"):
            group = group.sort_values(x_axis)
            plot_kwargs = style_for_algorithm(algorithm)
            x_values = pd.to_numeric(group[x_axis], errors="coerce") if pd.api.types.is_numeric_dtype(group[x_axis]) else group[x_axis]
            y_values = pd.to_numeric(group[mean_col], errors="coerce")
            ax.plot(x_values, y_values, label=algorithm, alpha=0.85, **plot_kwargs)
            ci_col = f"{metric}_ci95"
            if ci_col in group.columns and pd.api.types.is_numeric_dtype(group[x_axis]):
                ci_values = pd.to_numeric(group[ci_col], errors="coerce").fillna(0.0)
                color = plot_kwargs.get("color")
                ax.fill_between(
                    x_values,
                    y_values - ci_values,
                    y_values + ci_values,
                    color=color,
                    alpha=0.12,
                    linewidth=0,
                )
        ax.set_title(title, fontsize=20, fontweight="bold")
        ax.set_xlabel(x_axis.replace("_", " ").title(), fontsize=16)
        ax.set_ylabel(config["ylabel"], fontsize=16)
        ax.tick_params(axis="both", which="major", labelsize=14)
        ax.grid(True, which="both", linestyle="--", alpha=0.7)
        ax.legend(fontsize=11, frameon=True, framealpha=0.8, loc="best")

    for idx in range(len(available), len(axes)):
        fig.delaxes(axes[idx])

    fig.tight_layout(pad=4.0)
    experiment_name = plot_name or os.path.basename(os.path.normpath(output_dir))
    fig.savefig(os.path.join(output_dir, f"{experiment_name}_plot.png"), dpi=300, bbox_inches="tight")
    fig.savefig(os.path.join(output_dir, "key_metrics.png"), dpi=300, bbox_inches="tight")
    plt.close(fig)


def _mean_pivot(df: pd.DataFrame, x_axis: str, metric: str) -> pd.DataFrame | None:
    if metric not in df.columns or PROPOSED_ALGORITHM not in set(df["algorithm"]):
        return None
    pivot = df.pivot_table(index=x_axis, columns="algorithm", values=metric, aggfunc="mean")
    if PROPOSED_ALGORITHM not in pivot.columns:
        return None
    return pivot


def _relative_tables(df: pd.DataFrame, x_axis: str) -> dict[str, pd.DataFrame]:
    tables = {}
    metric_specs = {
        "relative_throughput_gain_vs_baseline": ("throughput_tags_per_sec", "gain"),
        "relative_slot_reduction_vs_baseline": ("total_slots", "reduction"),
        "relative_time_reduction_vs_baseline": ("total_protocol_time_ms", "reduction"),
        "relative_energy_reduction_vs_baseline": ("total_energy_uj", "reduction"),
    }
    for table_name, (metric, mode) in metric_specs.items():
        pivot = _mean_pivot(df, x_axis, metric)
        if pivot is None:
            continue
        baseline_columns = [col for col in pivot.columns if col != PROPOSED_ALGORITHM]
        if not baseline_columns:
            continue
        proposed = pivot[PROPOSED_ALGORITHM]
        if mode == "gain":
            table = pivot[baseline_columns].rdiv(proposed, axis=0).subtract(1.0).multiply(100.0)
        else:
            table = pivot[baseline_columns].subtract(proposed, axis=0).divide(pivot[baseline_columns]).multiply(100.0)
        tables[table_name] = table.replace([float("inf"), float("-inf")], 0.0).fillna(0.0)
    return tables


def _write_relative_improvement_tables(df: pd.DataFrame, x_axis: str, output_dir: str) -> None:
    for table_name, table in _relative_tables(df, x_axis).items():
        table.to_csv(os.path.join(output_dir, f"{table_name}.csv"))


def _plot_relative_improvements(df: pd.DataFrame, x_axis: str, output_dir: str) -> None:
    tables = _relative_tables(df, x_axis)
    if not tables:
        return
    try:
        import matplotlib.pyplot as plt
    except Exception:
        return

    try:
        plt.style.use("seaborn-v0_8-whitegrid")
    except Exception:
        pass

    title_map = {
        "relative_throughput_gain_vs_baseline": "Throughput Gain over Baseline (%)",
        "relative_slot_reduction_vs_baseline": "Slot Reduction vs Baseline (%)",
        "relative_time_reduction_vs_baseline": "Time Reduction vs Baseline (%)",
        "relative_energy_reduction_vs_baseline": "Energy Reduction vs Baseline (%)",
    }

    ncols = 2
    nrows = math.ceil(len(tables) / ncols)
    fig, axes = plt.subplots(nrows=nrows, ncols=ncols, figsize=(20, 7 * nrows))
    axes = list(axes.flatten()) if hasattr(axes, "flatten") else [axes]

    for ax, (table_name, table) in zip(axes, tables.items()):
        for algorithm in table.columns:
            plot_kwargs = style_for_algorithm(algorithm)
            ax.plot(table.index, table[algorithm], label=algorithm, alpha=0.85, **plot_kwargs)
        ax.axhline(0.0, color="black", linewidth=1.0, alpha=0.45)
        ax.set_title(title_map.get(table_name, table_name), fontsize=18, fontweight="bold")
        ax.set_xlabel(x_axis.replace("_", " ").title(), fontsize=14)
        ax.set_ylabel("Improvement (%)", fontsize=14)
        ax.tick_params(axis="both", which="major", labelsize=12)
        ax.grid(True, which="both", linestyle="--", alpha=0.7)
        ax.legend(fontsize=10, frameon=True, framealpha=0.8, loc="best")

    for idx in range(len(tables), len(axes)):
        fig.delaxes(axes[idx])

    fig.tight_layout(pad=3.0)
    fig.savefig(os.path.join(output_dir, "relative_improvement_plot.png"), dpi=300, bbox_inches="tight")
    plt.close(fig)
