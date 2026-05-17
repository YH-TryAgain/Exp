import math
from functools import lru_cache
from typing import Dict


EVENTS = ("DC", "R", "SC", "NC")


def default_capture_probabilities(n: int) -> Dict[str, float]:
    if n < 2:
        return {"DC": 0.0, "R": 0.0, "SC": 0.0, "NC": 0.0}
    dc = max(0.02, min(0.36, 0.34 / (1.0 + 0.015 * (n - 2))))
    r = max(0.02, min(0.18, 0.12 / (1.0 + 0.02 * (n - 2))))
    sc = max(0.10, min(0.38, 0.32 / (1.0 + 0.01 * (n - 2))))
    nc = max(0.0, 1.0 - dc - r - sc)
    total = dc + r + sc + nc
    return {"DC": dc / total, "R": r / total, "SC": sc / total, "NC": nc / total}


def stripping_distribution(event: str, rho_c: float) -> Dict[int, float]:
    if event == "DC":
        return {
            0: (1.0 - rho_c) ** 2,
            1: 2.0 * rho_c * (1.0 - rho_c),
            2: rho_c**2,
        }
    if event in {"SC", "R"}:
        return {0: 1.0 - rho_c, 1: rho_c, 2: 0.0}
    return {0: 1.0, 1: 0.0, 2: 0.0}


def compute_expected_slots(max_n: int, q_by_n: Dict[int, Dict[str, float]] | None = None, rho_c: float = 0.98) -> Dict[int, float]:
    q_by_n = q_by_n or {}

    @lru_cache(maxsize=None)
    def l_value(n: int) -> float:
        if n == 0:
            return 1.0
        if n == 1:
            return 1.0 / max(rho_c, 1e-12)

        q = q_by_n.get(n, default_capture_probabilities(n))
        expected_children = 0.0
        self_coefficient = 0.0
        for event in EVENTS:
            for stripped, prob_k in stripping_distribution(event, rho_c).items():
                remaining = max(0, n - stripped)
                split_cost = 0.0
                for left in range(remaining + 1):
                    probability = math.comb(remaining, left) * (0.5**remaining)
                    right = remaining - left
                    child_cost = 0.0
                    if left == n:
                        self_coefficient += q.get(event, 0.0) * prob_k * probability
                    else:
                        child_cost += l_value(left)
                    if right == n:
                        self_coefficient += q.get(event, 0.0) * prob_k * probability
                    else:
                        child_cost += l_value(right)
                    split_cost += probability * child_cost
                expected_children += q.get(event, 0.0) * prob_k * split_cost
        return (1.0 + expected_children) / max(1.0 - self_coefficient, 1e-12)

    return {n: l_value(n) for n in range(max_n + 1)}


def calibrate_theory_scale(theory_values: Dict[int, float], observed_values: Dict[int, float], anchor_n: int) -> float:
    theory = theory_values.get(anchor_n, 0.0)
    observed = observed_values.get(anchor_n, 0.0)
    if theory <= 0.0:
        return 1.0
    return observed / theory
