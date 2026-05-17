import random
from typing import Dict, List, Sequence

from models import CaptureOutcome, PhysicalParams, Tag


EVENTS = ("DC", "R", "SC", "NC")


def reader_positions(params: PhysicalParams) -> list[tuple[float, float]]:
    d = params.reader_distance
    return [(-d / 2.0, 0.0), (d / 2.0, 0.0)]


def received_power(tag: Tag, reader_index: int, params: PhysicalParams, rng: random.Random) -> float:
    rx, ry = reader_positions(params)[reader_index]
    distance = max(
        ((tag.x - rx) ** 2 + (tag.y - ry) ** 2) ** 0.5,
        params.min_reference_distance,
    )
    gain = params.reader_gain_1 if reader_index == 0 else params.reader_gain_2
    fading = rng.expovariate(1.0) if params.fading else 1.0
    return (
        params.tx_power
        * gain
        * params.backscatter_constant
        * fading
        * tag.power_bias
        * distance ** (-params.path_loss_alpha)
    )


def r2r_interference(params: PhysicalParams) -> float:
    d = max(params.reader_distance, params.min_reference_distance)
    return (
        params.r2r_residual_factor
        * params.tx_power
        * params.reader_gain_1
        * params.reader_gain_2
        * d ** (-params.r2r_path_loss_beta)
    )


def classify_capture_from_powers(
    powers_by_reader: Sequence[Sequence[float]],
    r2r_interference: float,
    noise_power: float,
    capture_threshold_linear: float,
) -> CaptureOutcome:
    reader_success = []
    dominant_indices = []
    sinrs = []

    for powers in powers_by_reader:
        if not powers:
            reader_success.append(False)
            dominant_indices.append(None)
            sinrs.append(0.0)
            continue
        dominant = max(range(len(powers)), key=lambda i: powers[i])
        signal = powers[dominant]
        interference = sum(powers) - signal + r2r_interference + noise_power
        sinr = signal / max(interference, 1e-30)
        reader_success.append(sinr >= capture_threshold_linear)
        dominant_indices.append(dominant)
        sinrs.append(sinr)

    if reader_success[0] and reader_success[1]:
        event = "DC" if dominant_indices[0] != dominant_indices[1] else "R"
    elif reader_success[0] or reader_success[1]:
        event = "SC"
    else:
        event = "NC"
    return CaptureOutcome(event, reader_success, dominant_indices, sinrs)


def sample_capture_event(tags: Sequence[Tag], params: PhysicalParams, rng: random.Random) -> CaptureOutcome:
    powers = [[received_power(tag, reader, params, rng) for tag in tags] for reader in range(2)]
    return classify_capture_from_powers(
        powers,
        r2r_interference=r2r_interference(params),
        noise_power=params.noise_power,
        capture_threshold_linear=params.capture_threshold_linear,
    )


def estimate_capture_probabilities(
    tags: Sequence[Tag], params: PhysicalParams, trials: int = 1000, seed: int = 1
) -> Dict[str, float]:
    rng = random.Random(seed)
    counts = {event: 0 for event in EVENTS}
    if len(tags) < 2:
        return counts
    for _ in range(trials):
        outcome = sample_capture_event(tags, params, rng)
        counts[outcome.event_type] += 1
    return {event: counts[event] / trials for event in EVENTS}
