from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set


@dataclass
class Tag:
    id: str
    x: float
    y: float
    power_bias: float = 1.0


@dataclass
class ScenarioConfig:
    total_tags: int = 100
    binary_length: int = 96
    id_distribution: str = "random"
    prefix_length: Optional[int] = None
    reader_distance_ratio: float = 0.8
    reader_radius: float = 1.0
    seed: int = 1


@dataclass
class PhysicalParams:
    reader_distance: float = 0.8
    reader_radius: float = 1.0
    tx_power: float = 1.0
    reader_gain_1: float = 1.0
    reader_gain_2: float = 1.0
    backscatter_constant: float = 1.0
    path_loss_alpha: float = 2.2
    r2r_residual_factor: float = 1e-4
    r2r_path_loss_beta: float = 2.0
    noise_power: float = 1e-9
    capture_threshold_db: float = 6.0
    epc_commit_probability: float = 0.98
    coordination_overhead_us: float = 5.0
    sync_delay_us: float = 10.0
    micro_offset_us: float = 2.0
    min_reference_distance: float = 0.05
    fading: bool = True

    @property
    def capture_threshold_linear(self) -> float:
        return 10.0 ** (self.capture_threshold_db / 10.0)


@dataclass
class CaptureOutcome:
    event_type: str
    reader_success: List[bool]
    dominant_indices: List[Optional[int]]
    sinr: List[float]


@dataclass
class RunResult:
    algorithm: str
    total_tags: int
    identified: Set[str] = field(default_factory=set)
    total_slots: int = 0
    success_slots: int = 0
    idle_slots: int = 0
    collision_slots: int = 0
    total_protocol_time_us: float = 0.0
    total_reader_bits: float = 0.0
    total_tag_bits: float = 0.0
    total_energy_uj: float = 0.0
    reader_tx_energy_uj: float = 0.0
    tag_tx_energy_uj: float = 0.0
    active_tx_energy_uj: float = 0.0
    tag_listen_energy_uj: float = 0.0
    coordination_energy_uj: float = 0.0
    dc_events: int = 0
    r_events: int = 0
    sc_events: int = 0
    nc_events: int = 0
    epc_commit_successes: int = 0
    unsafe_removed_tags: int = 0
    false_removed_tags: int = 0
    unresolved_tags: int = 0
    rn16_captures: int = 0
    ack_count: int = 0
    micro_offset_ack_count: int = 0
    epc_attempts: int = 0
    epc_crc_failures: int = 0
    reader_coordination_overhead: float = 0.0
    sync_overhead_us: float = 0.0
    micro_offset_overhead_us: float = 0.0
    tag_delay_slots: Dict[str, int] = field(default_factory=dict)
    max_stack_depth: int = 0

    @property
    def identified_tags_count(self) -> int:
        return len(self.identified)

    @property
    def missed_tags(self) -> int:
        return self.unresolved_tags

    @property
    def identification_rate(self) -> float:
        return self.identified_tags_count / self.total_tags if self.total_tags else 1.0

    @property
    def throughput_tags_per_sec(self) -> float:
        if self.total_protocol_time_us <= 0:
            return 0.0
        return self.identified_tags_count / (self.total_protocol_time_us / 1.0e6)

    @property
    def slots_per_identified_tag(self) -> float:
        return self.total_slots / max(1, self.identified_tags_count)

    @property
    def system_efficiency(self) -> float:
        return self.singleton_slot_ratio

    @property
    def singleton_slot_ratio(self) -> float:
        return self.success_slots / self.total_slots if self.total_slots else 0.0

    @property
    def tag_identification_efficiency(self) -> float:
        return self.identified_tags_count / self.total_slots if self.total_slots else 0.0

    @property
    def time_per_identified_tag_ms(self) -> float:
        return (self.total_protocol_time_us / 1000.0) / max(1, self.identified_tags_count)

    @property
    def energy_per_identified_tag_uj(self) -> float:
        return self.total_energy_uj / max(1, self.identified_tags_count)

    @property
    def avg_committed_tags_per_collision_slot(self) -> float:
        return self.epc_commit_successes / max(1, self.collision_slots)
