from models import PhysicalParams, ScenarioConfig
from protocols import CAQT, DCCQTSafe, DCCQTNoRollback, GraphColoringTDMAScheduler, OracleTDMA, result_to_record, run_protocol
from scenario import generate_tags
from models import Tag


def test_zero_and_singleton_prefixes_terminate_without_split():
    config = ScenarioConfig(total_tags=1, binary_length=8, seed=1)
    params = PhysicalParams(epc_commit_probability=1.0)
    result = run_protocol(DCCQTSafe, generate_tags(config), config, params, seed=1)

    assert result.identified_tags_count == 1
    assert result.collision_slots == 0
    assert result.success_slots == 1
    assert result.total_slots == 1


def test_safe_protocol_does_not_strip_when_epc_commit_fails():
    config = ScenarioConfig(total_tags=8, binary_length=8, seed=2)
    params = PhysicalParams(
        epc_commit_probability=0.0,
        capture_threshold_db=-20.0,
        noise_power=1e-12,
    )
    result = run_protocol(DCCQTSafe, generate_tags(config), config, params, seed=2, max_slots=80)

    assert result.identified_tags_count == 0
    assert result.unsafe_removed_tags == 0
    assert result.missed_tags == 8


def test_safe_protocol_identifies_all_small_uniform_sets():
    for n in range(2, 17):
        config = ScenarioConfig(total_tags=n, binary_length=8, seed=n)
        params = PhysicalParams(
            epc_commit_probability=1.0,
            capture_threshold_db=3.0,
            noise_power=1e-12,
        )
        result = run_protocol(DCCQTSafe, generate_tags(config), config, params, seed=n)

        assert result.identified_tags_count == n
        assert result.identification_rate == 1.0
        assert result.missed_tags == 0


def test_no_rollback_records_unsafe_removals_when_commit_fails():
    config = ScenarioConfig(total_tags=8, binary_length=8, seed=3)
    params = PhysicalParams(
        epc_commit_probability=0.0,
        capture_threshold_db=-20.0,
        noise_power=1e-12,
    )
    result = run_protocol(DCCQTNoRollback, generate_tags(config), config, params, seed=3, max_slots=80)

    assert result.false_removed_tags > 0
    assert result.identification_rate < 1.0


def test_dc_event_generates_two_micro_offset_acks_and_epc_attempts():
    tags = [
        Tag(id="00", x=-0.45, y=0.0, power_bias=1.0),
        Tag(id="01", x=0.45, y=0.0, power_bias=1.0),
    ]
    config = ScenarioConfig(total_tags=2, binary_length=2, seed=4)
    params = PhysicalParams(
        reader_distance=0.9,
        reader_radius=1.0,
        epc_commit_probability=1.0,
        capture_threshold_db=-10.0,
        noise_power=1e-12,
        fading=False,
    )

    result = run_protocol(DCCQTSafe, tags, config, params, seed=4)

    assert result.dc_events >= 1
    assert result.micro_offset_ack_count >= 2
    assert result.epc_attempts >= 2
    assert result.epc_crc_failures == 0
    assert result.false_removed_tags == 0


def test_crc_failure_keeps_safe_tag_active_without_false_removal():
    config = ScenarioConfig(total_tags=4, binary_length=4, seed=5)
    params = PhysicalParams(
        epc_commit_probability=0.0,
        capture_threshold_db=-20.0,
        noise_power=1e-12,
    )
    result = run_protocol(DCCQTSafe, generate_tags(config), config, params, seed=5, max_slots=40)

    assert result.epc_attempts > 0
    assert result.epc_crc_failures == result.epc_attempts
    assert result.false_removed_tags == 0
    assert result.unresolved_tags == 4


def test_oracle_tdma_is_avoidance_bound_without_double_capture():
    config = ScenarioConfig(total_tags=8, binary_length=8, seed=8)
    params = PhysicalParams(epc_commit_probability=1.0)
    tags = generate_tags(config)

    oracle = run_protocol(OracleTDMA, tags, config, params, seed=8)
    graph = run_protocol(GraphColoringTDMAScheduler, tags, config, params, seed=8)

    assert oracle.dc_events == 0
    assert oracle.false_removed_tags == 0
    assert oracle.identification_rate == 1.0
    assert oracle.reader_coordination_overhead < graph.reader_coordination_overhead


def test_ca_qt_captures_at_most_one_tag_per_collision_slot():
    tags = [
        Tag(id="00", x=-0.45, y=0.0, power_bias=1.0),
        Tag(id="01", x=0.45, y=0.0, power_bias=1.0),
    ]
    config = ScenarioConfig(total_tags=2, binary_length=2, seed=9)
    params = PhysicalParams(
        epc_commit_probability=1.0,
        capture_threshold_db=-10.0,
        noise_power=1e-12,
        fading=False,
    )

    result = run_protocol(CAQT, tags, config, params, seed=9)

    assert result.dc_events == 0
    assert result.rn16_captures <= result.collision_slots
    assert result.false_removed_tags == 0


def test_ca_qt_crc_failure_does_not_strip_tag():
    config = ScenarioConfig(total_tags=4, binary_length=4, seed=10)
    params = PhysicalParams(
        epc_commit_probability=0.0,
        capture_threshold_db=-20.0,
        noise_power=1e-12,
    )

    result = run_protocol(CAQT, generate_tags(config), config, params, seed=10, max_slots=40)

    assert result.epc_attempts > 0
    assert result.false_removed_tags == 0


def test_result_record_exposes_energy_components_and_baseline_model():
    config = ScenarioConfig(total_tags=4, binary_length=4, seed=12)
    params = PhysicalParams(epc_commit_probability=1.0)
    tags = generate_tags(config)

    graph_result = run_protocol(GraphColoringTDMAScheduler, tags, config, params, seed=12)
    record = result_to_record(graph_result, config, params, run_id=0)

    assert record["baseline_model"] == "des_scheduler"
    assert record["reader_tx_energy_uj"] > 0
    assert record["tag_tx_energy_uj"] > 0
    assert record["tag_listen_energy_uj"] > 0
    assert record["coordination_energy_uj"] > 0
    assert record["active_tx_energy_uj"] == record["reader_tx_energy_uj"] + record["tag_tx_energy_uj"]
    assert record["total_energy_uj"] >= record["active_tx_energy_uj"]


def test_dc_cqt_records_sync_and_micro_offset_time_overheads():
    tags = [
        Tag(id="00", x=-0.45, y=0.0, power_bias=1.0),
        Tag(id="01", x=0.45, y=0.0, power_bias=1.0),
    ]
    config = ScenarioConfig(total_tags=2, binary_length=2, seed=13)
    params = PhysicalParams(
        reader_distance=0.9,
        reader_radius=1.0,
        epc_commit_probability=1.0,
        capture_threshold_db=-10.0,
        noise_power=1e-12,
        fading=False,
    )

    result = run_protocol(DCCQTSafe, tags, config, params, seed=13)
    record = result_to_record(result, config, params, run_id=0)

    assert result.sync_overhead_us == result.total_slots * params.sync_delay_us
    assert result.micro_offset_overhead_us >= params.micro_offset_us
    assert record["sync_overhead_us"] == result.sync_overhead_us
    assert record["micro_offset_overhead_us"] == result.micro_offset_overhead_us
