import importlib
from pathlib import Path


def test_every_experiment_supports_quick_mode(tmp_path):
    experiment_names = [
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

    for name in experiment_names:
        module = importlib.import_module(name)
        output_dir = tmp_path / name
        module.main(["--quick", "--output-dir", str(output_dir), "--no-plots"])
        csv_files = list(Path(output_dir).glob("*.csv"))
        assert csv_files, f"{name} did not produce csv output"


def test_exp2_outputs_theory_des_alignment(tmp_path):
    import Exp2_theory_vs_simulation as exp2

    output_dir = tmp_path / "exp2"
    exp2.main(["--quick", "--output-dir", str(output_dir), "--no-plots"])
    text = (output_dir / "theory_vs_des.csv").read_text()

    assert "theory_Ln" in text
    assert "calibrated_theory_Ln" in text
    assert "des_slots_mean" in text
    assert "relative_error" in text
    assert "calibrated_relative_error" in text


def test_exp1_generates_capture_probability_plot_when_plots_enabled(tmp_path):
    import pandas as pd
    import Exp1_capture_probability as exp1

    output_dir = tmp_path / "exp1"
    exp1.main(["--quick", "--output-dir", str(output_dir)])

    assert (output_dir / "capture_probabilities.csv").exists()
    assert (output_dir / "capture_probabilities.png").exists()
    df = pd.read_csv(output_dir / "capture_probabilities.csv")
    assert {"D_over_R", "collision_size", "q_DC", "q_R", "q_SC", "q_NC"} <= set(df.columns)
    assert set(df["collision_size"]) == {2, 4, 8}


def test_grid_seed_is_stable_across_processes():
    from experiment_common import stable_seed

    assert stable_seed(31, 0, "rho_c", 0.98) == stable_seed(31, 0, "rho_c", 0.98)
    assert stable_seed(31, 0, "rho_c", 0.98) != stable_seed(31, 1, "rho_c", 0.98)


def test_formal_tag_grid_reaches_10000_tags():
    from experiment_common import FORMAL_TAG_VALUES

    assert FORMAL_TAG_VALUES[-1] == 10000
    assert 5000 in FORMAL_TAG_VALUES


def test_exp3_main_set_has_only_final_four_baselines(tmp_path):
    import pandas as pd
    import Exp3_main_sota_comparison as exp3

    output_dir = tmp_path / "exp3"
    exp3.main(["--quick", "--output-dir", str(output_dir), "--no-plots"])
    df = pd.read_csv(output_dir / "summary_ci95.csv")

    assert set(df["algorithm"]) == {
        "Single-Reader CQT",
        "Graph-Coloring TDMA",
        "CA-QT",
        "DC-CQT-Safe",
    }


def test_exp10_outputs_capture_region_columns(tmp_path):
    import pandas as pd
    import Exp10_capture_region_heatmap as exp10

    output_dir = tmp_path / "exp10"
    exp10.main(["--quick", "--output-dir", str(output_dir), "--no-plots"])
    df = pd.read_csv(output_dir / "capture_region_heatmap.csv")

    assert {"D_over_R", "xi", "z0_db", "q_DC", "q_SC", "q_NC", "throughput_tags_per_sec", "false_removed_tags"} <= set(df.columns)


def test_bgct_style_plot_and_pivot_outputs(tmp_path):
    import pandas as pd
    import Exp3_main_sota_comparison as exp3
    import Exp9_oracle_tdma_bound as exp9

    exp3_dir = tmp_path / "exp3"
    exp3.main(["--quick", "--output-dir", str(exp3_dir)])
    assert (exp3_dir / "exp3_main_sota_comparison_plot.png").exists()
    assert (exp3_dir / "key_metrics.png").exists()
    assert (exp3_dir / "simulation_parameters.csv").exists()
    throughput = pd.read_csv(exp3_dir / "throughput_tags_per_sec.csv")
    assert "TOTAL_TAGS" in throughput.columns
    assert "DC-CQT-Safe" in throughput.columns
    params = pd.read_csv(exp3_dir / "simulation_parameters.csv")
    assert {"sync_delay_us", "micro_offset_us", "min_reference_distance"} <= set(params.columns)

    exp9_dir = tmp_path / "exp9"
    exp9.main(["--quick", "--output-dir", str(exp9_dir)])
    assert (exp9_dir / "exp9_oracle_tdma_bound_plot.png").exists()


def test_analytics_outputs_dc_cqt_specific_efficiency_and_relative_plots(tmp_path):
    from analytics import summarize

    records = [
        {
            "algorithm": "DC-CQT-Safe",
            "TOTAL_TAGS": 100,
            "total_slots": 50,
            "success_slots": 20,
            "identified_tags_count": 100,
            "total_protocol_time_ms": 100.0,
            "throughput_tags_per_sec": 1000.0,
            "slots_per_identified_tag": 0.5,
            "total_energy_uj": 200.0,
        },
        {
            "algorithm": "Single-Reader CQT",
            "TOTAL_TAGS": 100,
            "total_slots": 100,
            "success_slots": 90,
            "identified_tags_count": 100,
            "total_protocol_time_ms": 200.0,
            "throughput_tags_per_sec": 500.0,
            "slots_per_identified_tag": 1.0,
            "total_energy_uj": 400.0,
        },
    ]

    summarize(records, "TOTAL_TAGS", str(tmp_path), make_plots=True, plot_name="metric_check")

    assert (tmp_path / "tag_identification_efficiency.csv").exists()
    assert (tmp_path / "singleton_slot_ratio.csv").exists()
    assert (tmp_path / "relative_throughput_gain_vs_baseline.csv").exists()
    assert (tmp_path / "relative_slot_reduction_vs_baseline.csv").exists()
    assert (tmp_path / "relative_improvement_plot.png").exists()


def test_analytics_outputs_energy_component_pivots(tmp_path):
    from analytics import summarize

    records = [
        {
            "algorithm": "DC-CQT-Safe",
            "TOTAL_TAGS": 8,
            "total_slots": 12,
            "identified_tags_count": 8,
            "total_protocol_time_ms": 10.0,
            "throughput_tags_per_sec": 800.0,
            "reader_tx_energy_uj": 1.0,
            "tag_tx_energy_uj": 2.0,
            "active_tx_energy_uj": 3.0,
            "tag_listen_energy_uj": 4.0,
            "coordination_energy_uj": 0.5,
            "total_energy_uj": 7.5,
        }
    ]

    summarize(records, "TOTAL_TAGS", str(tmp_path), make_plots=False)

    assert (tmp_path / "active_tx_energy_uj.csv").exists()
    assert (tmp_path / "tag_listen_energy_uj.csv").exists()
    assert (tmp_path / "coordination_energy_uj.csv").exists()


def test_plot_metric_filter_skips_metrics_identical_for_all_algorithms():
    import pandas as pd
    from analytics import _filter_distinguishing_plot_metrics

    summary = pd.DataFrame(
        [
            {"TOTAL_TAGS": 100, "algorithm": "A", "flat_mean": 1.0, "varied_mean": 2.0},
            {"TOTAL_TAGS": 100, "algorithm": "B", "flat_mean": 1.0, "varied_mean": 3.0},
            {"TOTAL_TAGS": 200, "algorithm": "A", "flat_mean": 1.0, "varied_mean": 4.0},
            {"TOTAL_TAGS": 200, "algorithm": "B", "flat_mean": 1.0, "varied_mean": 5.0},
        ]
    )
    metrics = {
        "Flat": {"key": "flat", "ylabel": "same"},
        "Varied": {"key": "varied", "ylabel": "different"},
    }

    filtered = _filter_distinguishing_plot_metrics(summary, metrics)

    assert list(filtered) == ["Varied"]


def test_exp10_generates_heatmap_png_when_plots_enabled(tmp_path):
    import Exp10_capture_region_heatmap as exp10

    output_dir = tmp_path / "exp10"
    exp10.main(["--quick", "--output-dir", str(output_dir)])

    assert (output_dir / "capture_region_heatmap.csv").exists()
    assert (output_dir / "capture_region_heatmap.png").exists()
