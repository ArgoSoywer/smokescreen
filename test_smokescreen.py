from __future__ import annotations

import json
from contextlib import redirect_stdout
from io import StringIO

from smokescreen import (
    base_topic,
    evaluate,
    jac,
    main,
    retained,
    smokescreen,
    threat,
    volume_control,
)


def test_threat_handles_fewer_than_four_sources() -> None:
    sources = base_topic()
    for count in range(4):
        assert threat(sources[:count]) == 0.0


def test_jaccard_handles_empty_text() -> None:
    assert jac("", "") == 0.0
    assert jac("", "some words") == 0.0


def test_zero_loss_has_no_cost_per_silenced_report() -> None:
    result = evaluate(base_topic(), 10.0)
    assert result["collateral"] == 0.0
    assert result["usd_per_genuine_silenced"] is None


def test_clean_case_keeps_genuine_reporting() -> None:
    assert evaluate(base_topic(), 0.0)["collateral"] == 0.0


def test_smokescreen_blocks_fakes_and_suppresses_fresh_reporting() -> None:
    sources, cost = smokescreen(base_topic())
    result = evaluate(sources, cost)

    assert result["fakes_blocked"] == "100/100"
    assert result["collateral"] == 1.0
    assert result["attack_usd"] == 93.0


def test_volume_alone_does_not_suppress() -> None:
    sources, cost = volume_control(base_topic())
    result = evaluate(sources, cost)

    assert result["collateral"] == 0.0


def test_same_seed_reproduces_all_experiment_results() -> None:
    first_base = base_topic(seed=23)
    second_base = base_topic(seed=23)

    first_runs = (
        evaluate(first_base, 0.0),
        evaluate(smokescreen(first_base)[0], 93.0),
        evaluate(volume_control(first_base, seed=23)[0], 18000.0),
    )
    second_runs = (
        evaluate(second_base, 0.0),
        evaluate(smokescreen(second_base)[0], 93.0),
        evaluate(volume_control(second_base, seed=23)[0], 18000.0),
    )

    assert first_runs == second_runs


def test_zero_fakes_and_optional_report_cost_are_supported() -> None:
    sources, cost = smokescreen(base_topic(), n=0, report_usd=0.25)
    assert cost == 90.0
    assert len(sources) == 18
    assert evaluate(sources, cost)["fakes_blocked"] == "0/0"


def test_fake_retention_is_blocked_by_smokescreen_threat() -> None:
    sources, _ = smokescreen(base_topic())
    score = threat(sources)
    assert all(not retained(source, score) for source in sources if not source.genuine)


def test_cli_volume_control_matches_fake_count() -> None:
    output = StringIO()
    with redirect_stdout(output):
        main(["--n-fakes", "100", "--json"])

    results = json.loads(output.getvalue())
    volume_result = results["volume_control"]
    assert volume_result["genuine_retained"] == "112/112"
    assert volume_result["collateral"] == 0.0
    assert volume_result["attack_usd"] == 18000.0
