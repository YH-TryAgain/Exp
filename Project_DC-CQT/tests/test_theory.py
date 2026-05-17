from theory import calibrate_theory_scale, compute_expected_slots


def test_theory_recurrence_has_boundary_conditions_and_monotone_growth():
    q = {n: {"DC": 0.25, "R": 0.15, "SC": 0.35, "NC": 0.25} for n in range(2, 10)}
    values = compute_expected_slots(max_n=8, q_by_n=q, rho_c=0.95)

    assert values[0] == 1.0
    assert values[1] > 1.0
    assert values[8] > values[4] > values[2]


def test_theory_scale_uses_anchor_point_ratio():
    theory = {10: 20.0, 20: 50.0}
    observed = {10: 30.0, 20: 90.0}

    scale = calibrate_theory_scale(theory, observed, anchor_n=10)

    assert scale == 1.5
