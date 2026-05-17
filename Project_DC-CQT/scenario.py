import random
from typing import List

from models import ScenarioConfig, Tag


def _make_ids(config: ScenarioConfig, rng: random.Random) -> List[str]:
    total = config.total_tags
    length = config.binary_length
    mode = config.id_distribution
    ids = set()

    if mode == "sequential":
        return [format(i, f"0{length}b")[-length:] for i in range(total)]

    if mode in {"prefixed", "batch", "common-prefix"}:
        prefix_len = config.prefix_length or max(1, int(length * 0.65))
        prefix = "".join(rng.choice("01") for _ in range(prefix_len))
        while len(ids) < total:
            suffix = "".join(rng.choice("01") for _ in range(length - prefix_len))
            ids.add(prefix + suffix)
        return sorted(ids)

    if mode in {"zipf", "zipf-like"}:
        prefix_len = config.prefix_length or max(1, int(length * 0.75))
        hot_prefixes = ["".join(rng.choice("01") for _ in range(prefix_len)) for _ in range(4)]
        while len(ids) < total:
            prefix = hot_prefixes[min(3, int(rng.expovariate(1.2)))]
            suffix = "".join(rng.choice("01") for _ in range(length - prefix_len))
            ids.add(prefix + suffix)
        return sorted(ids)

    while len(ids) < total:
        ids.add("".join(rng.choice("01") for _ in range(length)))
    return sorted(ids)


def _sample_overlap_position(config: ScenarioConfig, rng: random.Random) -> tuple[float, float]:
    radius = config.reader_radius
    distance = config.reader_distance_ratio * radius
    left_x = -distance / 2.0
    right_x = distance / 2.0
    while True:
        x = rng.uniform(left_x - radius, right_x + radius)
        y = rng.uniform(-radius, radius)
        if (x - left_x) ** 2 + y**2 <= radius**2 and (x - right_x) ** 2 + y**2 <= radius**2:
            return x, y


def generate_tags(config: ScenarioConfig) -> List[Tag]:
    rng = random.Random(config.seed)
    ids = _make_ids(config, rng)
    tags = []
    for tag_id in ids:
        x, y = _sample_overlap_position(config, rng)
        tags.append(Tag(id=tag_id, x=x, y=y, power_bias=rng.lognormvariate(0.0, 0.15)))
    return tags
