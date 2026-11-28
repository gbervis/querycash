"""Unit tests for live sales activity rates."""

from datetime import datetime

import pytest

from synthetic_database.simulation.sales import (
    get_live_sales_rate,
)


def test_live_sales_rate_is_positive_during_open_hours() -> None:
    simulation_datetime = datetime(
        2026,
        11,
        27,
        18,
        0,
    )

    rate = get_live_sales_rate(
        simulation_datetime=simulation_datetime,
        store_format="Medium Supermarket",
        scale="medium",
    )

    assert rate > 0


def test_live_sales_rate_is_zero_outside_open_hours() -> None:
    simulation_datetime = datetime(
        2026,
        11,
        27,
        23,
        0,
    )

    rate = get_live_sales_rate(
        simulation_datetime=simulation_datetime,
        store_format="Medium Supermarket",
        scale="medium",
    )

    assert rate == 0.0


def test_live_sales_rate_is_zero_on_sunday() -> None:
    simulation_datetime = datetime(
        2026,
        11,
        29,
        12,
        0,
    )

    rate = get_live_sales_rate(
        simulation_datetime=simulation_datetime,
        store_format="Medium Supermarket",
        scale="medium",
    )

    assert rate == 0.0


def test_live_sales_rate_reflects_hour_weights() -> None:
    morning_rate = get_live_sales_rate(
        simulation_datetime=datetime(
            2026,
            11,
            27,
            9,
            0,
        ),
        store_format="Medium Supermarket",
        scale="medium",
    )

    evening_rate = get_live_sales_rate(
        simulation_datetime=datetime(
            2026,
            11,
            27,
            18,
            0,
        ),
        store_format="Medium Supermarket",
        scale="medium",
    )

    assert evening_rate > morning_rate


def test_live_sales_rate_rejects_invalid_store_format() -> None:
    with pytest.raises(
        ValueError,
        match="Unsupported store format",
    ):
        get_live_sales_rate(
            simulation_datetime=datetime(
                2026,
                11,
                27,
                18,
                0,
            ),
            store_format="Mojon Supermarket",
        )

def test_continuous_live_sales_rate_is_positive_at_night() -> None:
    rate = get_live_sales_rate(
        simulation_datetime=datetime(
            2026,
            11,
            27,
            23,
            0,
        ),
        store_format="Medium Supermarket",
        scale="medium",
        live_profile="continuous",
    )

    assert rate > 0


def test_continuous_live_sales_rate_is_positive_on_sunday() -> None:
    rate = get_live_sales_rate(
        simulation_datetime=datetime(
            2026,
            11,
            29,
            12,
            0,
        ),
        store_format="Medium Supermarket",
        scale="medium",
        live_profile="continuous",
    )

    assert rate > 0


def test_live_sales_rate_rejects_invalid_profile() -> None:
    with pytest.raises(
        ValueError,
        match="Unsupported live profile",
    ):
        get_live_sales_rate(
            simulation_datetime=datetime(
                2026,
                11,
                27,
                18,
                0,
            ),
            store_format="Medium Supermarket",
            live_profile="mojonete",
        )

def test_continuous_live_sales_rate_has_minimum_activity() -> None:
    rate = get_live_sales_rate(
        simulation_datetime=datetime(
            2026,
            11,
            28,
            2,
            30,
        ),
        store_format="Convenience",
        scale="small",
        live_profile="continuous",
    )

    assert rate >= 30.0


def test_realistic_live_sales_rate_does_not_use_continuous_minimum() -> None:
    rate = get_live_sales_rate(
        simulation_datetime=datetime(
            2026,
            11,
            28,
            2,
            30,
        ),
        store_format="Convenience",
        scale="small",
        live_profile="realistic",
    )

    assert rate == 0.0
