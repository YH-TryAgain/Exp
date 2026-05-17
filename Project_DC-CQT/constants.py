from dataclasses import dataclass


@dataclass(frozen=True)
class SimulationConstants:
    tari_us: float = 12.5
    query_bits: int = 22
    query_rep_bits: int = 4
    ack_bits: int = 18
    nak_bits: int = 8
    rn16_bits: int = 16
    epc_bits: int = 96
    reader_tx_energy_per_bit_uj: float = 0.002
    tag_tx_energy_per_bit_uj: float = 0.0005
    tag_listen_power_uj_per_us: float = 0.0001
    reader_coordination_energy_per_us_uj: float = 0.0002
    sync_delay_energy_per_us_uj: float = 0.0002
    micro_offset_us: float = 2.0
    sync_delay_us: float = 10.0

    @property
    def rtcal_us(self) -> float:
        return 2.5 * self.tari_us

    @property
    def t1_us(self) -> float:
        return max(self.rtcal_us, 10.0)

    @property
    def t2_us(self) -> float:
        return self.t1_us + 20.0

    @property
    def reader_bps(self) -> float:
        return 1.0 / (self.tari_us * 1e-6)

    @property
    def tag_bps(self) -> float:
        return 2.0 * self.reader_bps

    def slot_time_us(self, reader_bits: float, tag_bits: float) -> float:
        return (
            reader_bits / (self.reader_bps / 1.0e6)
            + self.t1_us
            + tag_bits / (self.tag_bps / 1.0e6)
            + self.t2_us
        )


CONSTANTS = SimulationConstants()
