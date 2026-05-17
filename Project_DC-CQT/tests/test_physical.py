import math
import random

from physical import classify_capture_from_powers, received_power
from models import PhysicalParams, Tag


def test_capture_events_are_exclusive_and_exhaustive():
    cases = [
        ([[10.0, 1.0], [1.0, 10.0]], "DC"),
        ([[10.0, 1.0], [10.0, 1.0]], "R"),
        ([[10.0, 1.0], [1.0, 1.2]], "SC"),
        ([[1.0, 1.0], [1.0, 1.0]], "NC"),
    ]

    for powers, expected in cases:
        outcome = classify_capture_from_powers(
            powers,
            r2r_interference=0.0,
            noise_power=0.0,
            capture_threshold_linear=2.0,
        )
        indicators = {
            "DC": outcome.event_type == "DC",
            "R": outcome.event_type == "R",
            "SC": outcome.event_type == "SC",
            "NC": outcome.event_type == "NC",
        }
        assert sum(indicators.values()) == 1
        assert outcome.event_type == expected


def test_capture_probability_estimates_sum_to_one_for_collisions():
    from physical import estimate_capture_probabilities
    from scenario import generate_tags
    from models import PhysicalParams, ScenarioConfig

    config = ScenarioConfig(total_tags=12, binary_length=16, seed=7)
    tags = generate_tags(config)
    params = PhysicalParams(reader_distance=0.8, reader_radius=1.0, capture_threshold_db=3.0)

    probs = estimate_capture_probabilities(tags, params, trials=100, seed=11)

    assert set(probs) == {"DC", "R", "SC", "NC"}
    assert math.isclose(sum(probs.values()), 1.0, rel_tol=0.0, abs_tol=1e-9)


def test_received_power_uses_minimum_reference_distance_to_avoid_singularity():
    params = PhysicalParams(
        reader_distance=0.0,
        min_reference_distance=0.1,
        path_loss_alpha=2.0,
        fading=False,
    )
    rng = random.Random(1)
    at_reader = Tag(id="0", x=0.0, y=0.0)
    near_reader = Tag(id="1", x=0.05, y=0.0)
    at_clamp = Tag(id="2", x=0.1, y=0.0)

    power_at_reader = received_power(at_reader, 0, params, rng)
    power_near_reader = received_power(near_reader, 0, params, rng)
    power_at_clamp = received_power(at_clamp, 0, params, rng)

    assert math.isfinite(power_at_reader)
    assert power_at_reader == power_at_clamp
    assert power_near_reader == power_at_clamp
