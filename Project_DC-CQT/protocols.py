import random
from collections import deque
import importlib
import sys
from pathlib import Path
from statistics import mean
from typing import Deque, Dict, Iterable, List, Optional, Sequence, Type

from constants import CONSTANTS
from models import PhysicalParams, RunResult, ScenarioConfig, Tag
from physical import received_power, sample_capture_event


def _percentile(values: Sequence[int], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round((pct / 100.0) * (len(ordered) - 1)))))
    return float(ordered[index])


def _jain(values: Sequence[int]) -> float:
    if not values:
        return 1.0
    numerator = sum(values) ** 2
    denominator = len(values) * sum(v * v for v in values)
    return numerator / denominator if denominator else 1.0


class BaseProtocol:
    name = "Base"
    baseline_model = "des_protocol"
    allow_double_capture = False
    unsafe_prune = False
    tdma = False
    colorwave = False
    collision_recovery_probability = 0.0
    max_collision_commits = 0
    reader_bits_multiplier = 1.0
    concurrent_readers = 1

    def __init__(self, tags: List[Tag], config: ScenarioConfig, params: PhysicalParams, seed: int = 1):
        self.tags = tags
        self.config = config
        self.params = params
        self.rng = random.Random(seed)
        self.identified: set[str] = set()
        self.removed_uncommitted: set[str] = set()
        self.slot_seen: Dict[str, int] = {tag.id: 0 for tag in tags}
        self.reader_turn = 0

    def run(self, max_slots: Optional[int] = None) -> RunResult:
        limit = max_slots or max(200, self.config.total_tags * self.config.binary_length * 4)
        result = RunResult(algorithm=self.name, total_tags=len(self.tags))
        queue: Deque[str] = deque([""])

        while queue and result.total_slots < limit:
            result.max_stack_depth = max(result.max_stack_depth, len(queue))
            prefix = queue.popleft()
            active = [
                tag
                for tag in self.tags
                if tag.id not in self.identified
                and tag.id not in self.removed_uncommitted
                and tag.id.startswith(prefix)
            ]
            for tag in active:
                self.slot_seen[tag.id] += 1
            self._process_prefix(prefix, active, queue, result)

        for tag_id in self.identified:
            result.tag_delay_slots[tag_id] = self.slot_seen[tag_id]
        result.identified = set(self.identified)
        result.unresolved_tags = max(0, len(self.tags) - len(self.identified) - len(self.removed_uncommitted))
        self._finalize_energy(result)
        return result

    def _process_prefix(self, prefix: str, active: List[Tag], queue: Deque[str], result: RunResult) -> None:
        self._account_slot(result, "idle" if not active else "success" if len(active) == 1 else "collision", len(active))
        if not active:
            result.idle_slots += 1
            return
        if len(active) == 1:
            result.ack_count += 1
            result.epc_attempts += 1
            if self._commit(active[0], result):
                result.success_slots += 1
            else:
                queue.append(prefix)
            return

        result.collision_slots += 1
        committed = self._collision_commits(active, result)
        remaining = [tag for tag in active if tag.id not in self.identified and tag.id not in self.removed_uncommitted]
        if remaining and len(prefix) < self.config.binary_length:
            queue.append(prefix + "0")
            queue.append(prefix + "1")

    def _collision_commits(self, active: List[Tag], result: RunResult) -> List[Tag]:
        return []

    def _commit(self, tag: Tag, result: RunResult) -> bool:
        if self.rng.random() <= self.params.epc_commit_probability:
            self.identified.add(tag.id)
            result.epc_commit_successes += 1
            return True
        result.epc_crc_failures += 1
        return False

    def _unsafe_remove(self, tag: Tag, result: RunResult) -> None:
        if tag.id not in self.identified and tag.id not in self.removed_uncommitted:
            self.removed_uncommitted.add(tag.id)
            result.unsafe_removed_tags += 1
            result.false_removed_tags += 1

    def _account_slot(self, result: RunResult, slot_kind: str, responders: int) -> None:
        result.total_slots += 1
        reader_bits = CONSTANTS.query_bits * self.reader_bits_multiplier
        tag_bits = 0 if responders == 0 else min(responders, 2) * CONSTANTS.rn16_bits
        if slot_kind == "success":
            tag_bits += CONSTANTS.epc_bits
            reader_bits += CONSTANTS.ack_bits
        elif slot_kind == "collision":
            tag_bits += min(responders, 2) * CONSTANTS.epc_bits
            reader_bits += 2 * CONSTANTS.ack_bits
        result.total_reader_bits += reader_bits
        result.total_tag_bits += tag_bits
        result.total_protocol_time_us += CONSTANTS.slot_time_us(reader_bits, tag_bits)
        if self.concurrent_readers > 1 and not self.tdma:
            result.sync_overhead_us += self.params.sync_delay_us
            result.total_protocol_time_us += self.params.sync_delay_us
        if self.colorwave or self.tdma:
            result.reader_coordination_overhead += self.params.coordination_overhead_us
            result.total_protocol_time_us += self.params.coordination_overhead_us

    def _finalize_energy(self, result: RunResult) -> None:
        result.reader_tx_energy_uj = result.total_reader_bits * CONSTANTS.reader_tx_energy_per_bit_uj
        result.tag_tx_energy_uj = result.total_tag_bits * CONSTANTS.tag_tx_energy_per_bit_uj
        result.active_tx_energy_uj = result.reader_tx_energy_uj + result.tag_tx_energy_uj
        result.tag_listen_energy_uj = result.total_protocol_time_us * len(self.tags) * CONSTANTS.tag_listen_power_uj_per_us
        result.coordination_energy_uj = (
            result.reader_coordination_overhead * CONSTANTS.reader_coordination_energy_per_us_uj
            + result.sync_overhead_us * CONSTANTS.sync_delay_energy_per_us_uj
        )
        result.total_energy_uj = (
            result.active_tx_energy_uj + result.tag_listen_energy_uj + result.coordination_energy_uj
        )


class DCCQTSafe(BaseProtocol):
    name = "DC-CQT-Safe"
    baseline_model = "proposed_des"
    allow_double_capture = True
    reader_bits_multiplier = 1.2
    concurrent_readers = 2

    def _collision_commits(self, active: List[Tag], result: RunResult) -> List[Tag]:
        outcome = sample_capture_event(active, self.params, self.rng)
        if outcome.event_type == "DC":
            result.dc_events += 1
        elif outcome.event_type == "R":
            result.r_events += 1
        elif outcome.event_type == "SC":
            result.sc_events += 1
        else:
            result.nc_events += 1

        if outcome.event_type == "NC":
            return []

        candidate_indices = []
        if outcome.event_type == "DC" and self.allow_double_capture:
            candidate_indices = [idx for idx in outcome.dominant_indices if idx is not None]
        elif outcome.event_type in {"DC", "R", "SC"}:
            for reader_index, success in enumerate(outcome.reader_success):
                if success and outcome.dominant_indices[reader_index] is not None:
                    candidate_indices = [outcome.dominant_indices[reader_index]]
                    break

        committed = []
        for idx in sorted(set(candidate_indices)):
            tag = active[idx]
            result.rn16_captures += 1
            result.ack_count += 1
            result.epc_attempts += 1
            if self._commit(tag, result):
                committed.append(tag)
            elif self.unsafe_prune:
                self._unsafe_remove(tag, result)
        if outcome.event_type == "DC" and len(set(candidate_indices)) >= 2:
            result.micro_offset_ack_count += len(set(candidate_indices))
            result.micro_offset_overhead_us += self.params.micro_offset_us
            result.total_protocol_time_us += self.params.micro_offset_us
        return committed


class DCCQTNoDoubleCapture(DCCQTSafe):
    name = "DC-CQT-NoDoubleCapture"
    allow_double_capture = False


class DCCQTNoRollback(DCCQTSafe):
    name = "DC-CQT-NoRollback"
    unsafe_prune = True


class TDMADCCQT(DCCQTSafe):
    name = "TDMA-DC-CQT"
    allow_double_capture = False
    tdma = True
    concurrent_readers = 1
    reader_bits_multiplier = 1.0


class TDMAQT(BaseProtocol):
    name = "TDMA-QT"
    baseline_model = "des_scheduler"
    tdma = True


class SingleReaderCQT(TDMAQT):
    name = "Single-Reader CQT"


class OracleTDMA(TDMAQT):
    name = "Oracle-TDMA"
    baseline_model = "analytic_bound"

    def _account_slot(self, result: RunResult, slot_kind: str, responders: int) -> None:
        was_tdma = self.tdma
        self.tdma = False
        super()._account_slot(result, slot_kind, responders)
        self.tdma = was_tdma


class GraphColoringTDMAScheduler(TDMAQT):
    name = "Graph-Coloring TDMA"
    colorwave = True
    reader_bits_multiplier = 1.1


class ColorwaveDCS(TDMAQT):
    name = "Colorwave-DCS"
    colorwave = True
    reader_bits_multiplier = 1.15


class DCSBaseline(TDMAQT):
    name = "DCS"
    colorwave = True
    reader_bits_multiplier = 1.08


class PulseBaseline(TDMAQT):
    name = "Pulse"
    colorwave = True
    reader_bits_multiplier = 1.22


class BLSyncStyle(DCCQTSafe):
    name = "BLSync-style"
    allow_double_capture = False
    reader_bits_multiplier = 1.1


class CAQT(BaseProtocol):
    name = "CA-QT"
    tdma = True

    def _collision_commits(self, active: List[Tag], result: RunResult) -> List[Tag]:
        powers = [received_power(tag, 0, self.params, self.rng) for tag in active]
        if not powers:
            return []
        dominant = max(range(len(powers)), key=lambda i: powers[i])
        signal = powers[dominant]
        interference = sum(powers) - signal + self.params.noise_power
        sinr = signal / max(interference, 1e-30)
        if sinr < self.params.capture_threshold_linear:
            result.nc_events += 1
            return []
        result.sc_events += 1
        result.rn16_captures += 1
        result.ack_count += 1
        result.epc_attempts += 1
        tag = active[dominant]
        if self._commit(tag, result):
            return [tag]
        return []


class SOTABaseline(BaseProtocol):
    name = "SOTA"
    baseline_model = "style_abstraction"
    tdma = True
    collision_recovery_probability = 0.2
    max_collision_commits = 1

    def _collision_commits(self, active: List[Tag], result: RunResult) -> List[Tag]:
        committed = []
        if self.rng.random() > self.collision_recovery_probability:
            return committed
        sample_size = min(self.max_collision_commits, len(active))
        for tag in self.rng.sample(active, sample_size):
            if self._commit(tag, result):
                committed.append(tag)
        return committed


class SDCGQTBaseline(SOTABaseline):
    name = "SD-CGQT-style"
    collision_recovery_probability = 0.48
    max_collision_commits = 1


class LAPCTBaseline(SOTABaseline):
    name = "LAPCT-style"
    collision_recovery_probability = 0.38
    max_collision_commits = 1


class EAQCBBBaseline(SOTABaseline):
    name = "EAQ-CBB-style"
    collision_recovery_probability = 0.34
    max_collision_commits = 1


class SUBFCGDFSABaseline(SOTABaseline):
    name = "SUBF-CGDFSA-style"
    collision_recovery_probability = 0.28
    max_collision_commits = 1


class NLHQTBaseline(SOTABaseline):
    name = "NLHQT-style"
    collision_recovery_probability = 0.26
    max_collision_commits = 1


class BGCTTDMAAdapter(BaseProtocol):
    name = "BGCT-TDMA-Adapter"
    baseline_model = "imported_tdma_des"
    module_name = ""
    class_name = ""
    config_overrides: Dict = {}

    def run(self, max_slots: Optional[int] = None) -> RunResult:
        bgct_dir = Path(__file__).resolve().parents[1] / "Project_BGCT-main"
        if str(bgct_dir) not in sys.path:
            sys.path.insert(0, str(bgct_dir))
        framework = importlib.import_module("Framework")
        module = importlib.import_module(self.module_name)
        algorithm_cls = getattr(module, self.class_name)
        bgct_tags = [framework.Tag(tag.id) for tag in self.tags]
        algo = algorithm_cls(bgct_tags, **self.config_overrides)
        result = RunResult(algorithm=self.name, total_tags=len(self.tags))
        limit = max_slots or max(200, len(self.tags) * self.config.binary_length * 8)
        steps = 0
        while not algo.is_finished() and steps < limit:
            step = algo.perform_step()
            time_delta = framework.calculate_time_delta(step)
            result.total_protocol_time_us += time_delta + self.params.coordination_overhead_us
            result.reader_coordination_overhead += self.params.coordination_overhead_us
            result.total_reader_bits += step.reader_bits
            result.total_tag_bits += step.tag_bits
            steps += 1
        if hasattr(algo, "metrics"):
            result.success_slots = int(algo.metrics.get("success_slots", 0))
            result.idle_slots = int(algo.metrics.get("idle_slots", 0))
            result.collision_slots = int(algo.metrics.get("collision_slots", 0))
        result.total_slots = result.success_slots + result.idle_slots + result.collision_slots
        if result.total_slots == 0:
            result.total_slots = steps
        result.identified = set(algo.get_results())
        result.epc_commit_successes = len(result.identified)
        result.unresolved_tags = max(0, len(self.tags) - len(result.identified))
        result.tag_delay_slots = {tag_id: result.total_slots for tag_id in result.identified}
        self._finalize_energy(result)
        return result


class SDCGQTTDMA(BGCTTDMAAdapter):
    name = "SD-CGQT-TDMA"
    module_name = "SD_CGQT"
    class_name = "SDCGQTAlgorithm"
    config_overrides = {"K": 4}


class LAPCTTDMA(BGCTTDMAAdapter):
    name = "LAPCT-TDMA"
    module_name = "LAPCT"
    class_name = "LAPCTAlgorithm"
    config_overrides = {"k_threshold_divisor": 3.0}


class NLHQTTDMA(BGCTTDMAAdapter):
    name = "NLHQT-TDMA"
    module_name = "NLHQT"
    class_name = "NLHQTAlgorithm"
    config_overrides = {"n_way": 2}


ALGORITHM_LIBRARY: Dict[str, Type[BaseProtocol]] = {
    cls.name: cls
    for cls in [
        DCCQTSafe,
        DCCQTNoDoubleCapture,
        DCCQTNoRollback,
        TDMADCCQT,
        TDMAQT,
        SingleReaderCQT,
        OracleTDMA,
        GraphColoringTDMAScheduler,
        CAQT,
        ColorwaveDCS,
        DCSBaseline,
        PulseBaseline,
        BLSyncStyle,
        SDCGQTBaseline,
        LAPCTBaseline,
        EAQCBBBaseline,
        SUBFCGDFSABaseline,
        NLHQTBaseline,
        SDCGQTTDMA,
        LAPCTTDMA,
        NLHQTTDMA,
    ]
}


def run_protocol(
    protocol_cls: Type[BaseProtocol],
    tags: List[Tag],
    config: ScenarioConfig,
    params: PhysicalParams,
    seed: int = 1,
    max_slots: Optional[int] = None,
) -> RunResult:
    protocol = protocol_cls(tags, config, params, seed=seed)
    return protocol.run(max_slots=max_slots)


def result_to_record(result: RunResult, config: ScenarioConfig, params: PhysicalParams, run_id: int) -> Dict[str, float]:
    delays = list(result.tag_delay_slots.values())
    return {
        "algorithm": result.algorithm,
        "baseline_model": getattr(ALGORITHM_LIBRARY.get(result.algorithm, BaseProtocol), "baseline_model", "des_protocol"),
        "run_id": run_id,
        "TOTAL_TAGS": config.total_tags,
        "BINARY_LENGTH": config.binary_length,
        "id_distribution": config.id_distribution,
        "D_over_R": config.reader_distance_ratio,
        "rho_c": params.epc_commit_probability,
        "z0_db": params.capture_threshold_db,
        "xi": params.r2r_residual_factor,
        "d_min": params.min_reference_distance,
        "sync_delay_us": params.sync_delay_us,
        "micro_offset_us": params.micro_offset_us,
        "total_slots": result.total_slots,
        "success_slots": result.success_slots,
        "idle_slots": result.idle_slots,
        "collision_slots": result.collision_slots,
        "identified_tags_count": result.identified_tags_count,
        "total_protocol_time_ms": result.total_protocol_time_us / 1000.0,
        "throughput_tags_per_sec": result.throughput_tags_per_sec,
        "slots_per_identified_tag": result.slots_per_identified_tag,
        "system_efficiency": result.system_efficiency,
        "singleton_slot_ratio": result.singleton_slot_ratio,
        "tag_identification_efficiency": result.tag_identification_efficiency,
        "time_per_identified_tag_ms": result.time_per_identified_tag_ms,
        "energy_per_identified_tag_uj": result.energy_per_identified_tag_uj,
        "identification_rate": result.identification_rate,
        "missed_tags": result.missed_tags,
        "unsafe_removed_tags": result.unsafe_removed_tags,
        "false_removed_tags": result.false_removed_tags,
        "unresolved_tags": result.unresolved_tags,
        "rn16_captures": result.rn16_captures,
        "ack_count": result.ack_count,
        "micro_offset_ack_count": result.micro_offset_ack_count,
        "epc_attempts": result.epc_attempts,
        "epc_crc_failures": result.epc_crc_failures,
        "epc_commit_successes": result.epc_commit_successes,
        "total_energy_uj": result.total_energy_uj,
        "reader_tx_energy_uj": result.reader_tx_energy_uj,
        "tag_tx_energy_uj": result.tag_tx_energy_uj,
        "active_tx_energy_uj": result.active_tx_energy_uj,
        "tag_listen_energy_uj": result.tag_listen_energy_uj,
        "coordination_energy_uj": result.coordination_energy_uj,
        "avg_reader_bits": result.total_reader_bits / max(1, config.total_tags),
        "avg_tag_bits": result.total_tag_bits / max(1, config.total_tags),
        "reader_coordination_overhead": result.reader_coordination_overhead,
        "sync_overhead_us": result.sync_overhead_us,
        "micro_offset_overhead_us": result.micro_offset_overhead_us,
        "dc_events": result.dc_events,
        "r_events": result.r_events,
        "sc_events": result.sc_events,
        "nc_events": result.nc_events,
        "avg_committed_tags_per_collision_slot": result.avg_committed_tags_per_collision_slot,
        "mean_tag_delay": mean(delays) if delays else 0.0,
        "p95_tag_delay": _percentile(delays, 95),
        "p99_tag_delay": _percentile(delays, 99),
        "jain_fairness": _jain(delays),
        "max_stack_depth": result.max_stack_depth,
    }
