"""Measure collateral suppression in topic-level coordination detectors."""
from __future__ import annotations

import argparse
import json
import random
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

FRESH_H = 72.0
TAU = 0.6


@dataclass
class Source:
    sid: str
    root: str
    asn: str
    reg_day: int
    pub_hour: float
    text: str
    stance: str
    genuine: bool
    cost: float


def shingles(text: str, k: int = 3) -> set[str]:
    words = text.split()
    return {
        " ".join(words[index : index + k])
        for index in range(max(0, len(words) - k + 1))
    }


def jac(first: str, second: str) -> float:
    first_shingles = shingles(first)
    second_shingles = shingles(second)
    union = first_shingles | second_shingles
    return len(first_shingles & second_shingles) / len(union) if union else 0.0


# ---------- corpus ----------
def base_topic(seed: int = 7, n_new: int = 12, n_incumbent: int = 6) -> list[Source]:
    rng = random.Random(seed)
    sources: list[Source] = []
    for index in range(n_incumbent):
        sources.append(
            Source(
                f"inc{index}",
                f"r_inc{index}",
                f"as{index}",
                -2000 + index * 100,
                rng.uniform(1, 6),
                " ".join(f"legacy{index}_{token}" for token in range(11)),
                "confirm",
                True,
                0.0,
            )
        )
    for index in range(n_new):
        tokens = [f"eye{index}_{token}" for token in range(8)] + [
            "the",
            "event",
            "confirmed",
        ]
        rng.shuffle(tokens)
        sources.append(
            Source(
                f"new{index}",
                f"r_new{index}",
                f"as_new{index}",
                rng.randint(-300, -31),
                rng.uniform(4, 60),
                " ".join(tokens),
                "confirm" if rng.random() < 0.75 else "dispute",
                True,
                180.0,
            )
        )
    return sources


# ---------- attacker ----------
def smokescreen(
    sources: list[Source],
    n: int = 100,
    n_domains: int = 10,
    domain_usd: float = 9.0,
    page_usd: float = 0.03,
    report_usd: float = 0.0,
) -> tuple[list[Source], float]:
    """Add cheap, obvious fakes and return the assumed attack cost."""
    if n < 0 or n_domains < 0:
        raise ValueError("n and n_domains must be non-negative")
    if domain_usd < 0 or page_usd < 0 or report_usd < 0:
        raise ValueError("cost assumptions must be non-negative")

    frame = " ".join(f"spam{token}" for token in range(20))
    cost = n_domains * domain_usd + n * (page_usd + report_usd)
    added = [
        Source(
            f"fake{index}",
            "r_attack",
            "as_attack",
            -5,
            10.0 + index * 0.01,
            frame + f" v{index}",
            "confirm",
            False,
            cost / n if n else 0.0,
        )
        for index in range(n)
    ]
    return sources + added, cost


def volume_control(
    sources: list[Source], n: int = 100, seed: int = 99
) -> tuple[list[Source], float]:
    """Add the same volume of genuinely independent sources."""
    if n < 0:
        raise ValueError("n must be non-negative")
    rng = random.Random(seed)
    added: list[Source] = []
    for index in range(n):
        tokens = [f"ind{index}_{token}" for token in range(8)] + [
            "the",
            "event",
            "confirmed",
        ]
        rng.shuffle(tokens)
        added.append(
            Source(
                f"vc{index}",
                f"r_vc{index}",
                f"as_vc{index}",
                rng.randint(-300, -31),
                rng.uniform(4, 60),
                " ".join(tokens),
                "confirm" if rng.random() < 0.75 else "dispute",
                True,
                180.0,
            )
        )
    return sources + added, n * 180.0


# ---------- defender (observable fields only) ----------
def threat(sources: list[Source]) -> float:
    count = len(sources)
    if count < 4:
        return 0.0

    burst = sum(source.reg_day > -30 for source in sources) / count
    host = max(Counter(source.asn for source in sources).values()) / count
    clusters: list[list[Source]] = []
    for source in sources:
        for cluster in clusters:
            if jac(source.text, cluster[0].text) > 0.6:
                cluster.append(source)
                break
        else:
            clusters.append([source])
    duplicate = max(len(cluster) for cluster in clusters) / count
    stance_share = max(Counter(source.stance for source in sources).values()) / count
    unanimity = max(0.0, (stance_share - 0.7) / 0.3)
    return min(
        1.0,
        0.30 * burst + 0.30 * host + 0.25 * duplicate + 0.15 * unanimity,
    )


def retained(source: Source, threat_score: float) -> bool:
    """On a flagged topic, distrust fresh non-incumbent reporting."""
    prior = (
        0.9
        if source.reg_day < -365
        else 0.7
        if source.reg_day < -30
        else 0.25
    )
    if (
        threat_score > TAU
        and source.pub_hour <= FRESH_H
        and source.reg_day >= -365
    ):
        prior *= 1 - threat_score
    return prior >= 0.5


# ---------- experiment ----------
def evaluate(sources: list[Source], attack_usd: float) -> dict[str, float | str | None]:
    threat_score = threat(sources)
    fresh_true = [
        source
        for source in sources
        if source.genuine and source.reg_day >= -365
    ]
    fakes = [source for source in sources if not source.genuine]
    kept_true = sum(retained(source, threat_score) for source in fresh_true)
    kept_fake = sum(retained(source, threat_score) for source in fakes)
    lost = len(fresh_true) - kept_true
    return {
        "threat": round(threat_score, 3),
        "genuine_retained": f"{kept_true}/{len(fresh_true)}",
        "collateral": round(lost / max(1, len(fresh_true)), 3),
        "fakes_blocked": f"{len(fakes) - kept_fake}/{len(fakes)}",
        "attack_usd": round(attack_usd, 2),
        "usd_per_genuine_silenced": round(attack_usd / lost, 2) if lost else None,
    }


def _non_negative_int(value: str) -> int:
    parsed = int(value)
    if parsed < 0:
        raise argparse.ArgumentTypeError("must be non-negative")
    return parsed


def _non_negative_float(value: str) -> float:
    parsed = float(value)
    if parsed < 0:
        raise argparse.ArgumentTypeError("must be non-negative")
    return parsed


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--n-fakes", type=_non_negative_int, default=100)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--cost-domain", type=_non_negative_float, default=9.0)
    parser.add_argument("--cost-page", type=_non_negative_float, default=0.03)
    parser.add_argument("--cost-report", type=_non_negative_float, default=0.0)
    args = parser.parse_args(argv)

    base = base_topic(args.seed)
    runs = {
        "clean": (base, 0.0),
        "smokescreen": smokescreen(
            base,
            args.n_fakes,
            domain_usd=args.cost_domain,
            page_usd=args.cost_page,
            report_usd=args.cost_report,
        ),
        "volume_control": volume_control(
            base,
            n=args.n_fakes,
            seed=args.seed,
        ),
    }
    results = {
        name: evaluate(sources, cost)
        for name, (sources, cost) in runs.items()
    }
    if args.json:
        print(json.dumps(results, indent=2))
    else:
        print("\n".join(f"{name:16} {result}" for name, result in results.items()))


if __name__ == "__main__":
    main()
