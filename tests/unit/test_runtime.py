"""Tests for simulation runtime orchestration."""

from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from synthetic_database.simulation.runtime import run_simulation


def make_config(
    mode: str,
    start_datetime: datetime,
    end_datetime: datetime | None = None,
):
    """Create a minimal simulation configuration for runtime tests."""

    return SimpleNamespace(
        mode=mode,
        start_datetime=start_datetime,
        end_datetime=end_datetime,
        scale="small",
        random_seed=42,
        live_profile="realistic",
    )


@patch(
    "synthetic_database.simulation.runtime.get_connection"
)
@patch(
    "synthetic_database.simulation.runtime.load_simulation_config"
)
@patch(
    "synthetic_database.simulation.runtime.get_last_completed_date"
)
@patch(
    "synthetic_database.simulation.runtime.fail_abandoned_simulation_runs"
)
@patch(
    "synthetic_database.simulation.runtime.create_simulation_run"
)
@patch(
    "synthetic_database.simulation.runtime.simulate_date_range"
)
@patch(
    "synthetic_database.simulation.runtime.complete_simulation_run"
)
def test_historical_mode_uses_complete_date_range(
    mock_complete_run,
    mock_simulate_date_range,
    mock_create_run,
    mock_fail_abandoned,
    mock_last_completed,
    mock_load_config,
    mock_get_connection,
):
    """Historical mode should simulate the configured complete range."""

    conn = MagicMock()
    mock_get_connection.return_value = conn

    mock_load_config.return_value = make_config(
        mode="historical",
        start_datetime=datetime(2021, 1, 1),
        end_datetime=datetime(2021, 1, 10, 23, 59, 59),
    )

    mock_fail_abandoned.return_value = 0
    mock_last_completed.return_value = None
    mock_create_run.return_value = 1
    mock_simulate_date_range.return_value = []

    run_simulation()

    mock_simulate_date_range.assert_called_once()

    call_kwargs = mock_simulate_date_range.call_args.kwargs

    assert call_kwargs["start_date"].isoformat() == "2021-01-02"
    assert call_kwargs["end_date"].isoformat() == "2021-01-10"

    mock_complete_run.assert_called_once_with(
        conn=conn,
        run_id=1,
    )

    conn.close.assert_called_once()


@patch(
    "synthetic_database.simulation.runtime.run_live_sales"
)
@patch(
    "synthetic_database.simulation.runtime.simulate_day"
)
@patch(
    "synthetic_database.simulation.runtime.get_connection"
)
@patch(
    "synthetic_database.simulation.runtime.load_simulation_config"
)
@patch(
    "synthetic_database.simulation.runtime.get_last_completed_date"
)
@patch(
    "synthetic_database.simulation.runtime.fail_abandoned_simulation_runs"
)
@patch(
    "synthetic_database.simulation.runtime.create_simulation_run"
)
@patch(
    "synthetic_database.simulation.runtime.simulate_date_range"
)
@patch(
    "synthetic_database.simulation.runtime.complete_simulation_run"
)
def test_historical_live_with_past_end_skips_partial_day(
    mock_complete_run,
    mock_simulate_date_range,
    mock_create_run,
    mock_fail_abandoned,
    mock_last_completed,
    mock_load_config,
    mock_get_connection,
    mock_simulate_day,
    mock_run_live_sales,
):
    """
    Historical-live with a past end date should backfill the
    complete range without creating a partial current day.
    """

    conn = MagicMock()
    mock_get_connection.return_value = conn

    now = datetime.now()
    start_datetime = now - timedelta(days=10)
    end_datetime = now - timedelta(days=5)

    mock_load_config.return_value = make_config(
        mode="historical_live",
        start_datetime=start_datetime,
        end_datetime=end_datetime,
    )

    mock_fail_abandoned.return_value = 0
    mock_last_completed.return_value = None
    mock_create_run.return_value = 2
    mock_simulate_date_range.return_value = []

    run_simulation()

    mock_simulate_date_range.assert_called_once()

    call_kwargs = mock_simulate_date_range.call_args.kwargs

    assert call_kwargs["end_date"] == end_datetime.date()

    mock_simulate_day.assert_not_called()

    mock_run_live_sales.assert_called_once_with(
        conn=conn,
        scale="small",
        random_seed=42,
        live_profile="realistic",
    )

    conn.close.assert_called_once()


@patch(
    "synthetic_database.simulation.runtime.get_annual_inflation"
)
@patch(
    "synthetic_database.simulation.runtime.run_live_sales"
)
@patch(
    "synthetic_database.simulation.runtime.simulate_day"
)
@patch(
    "synthetic_database.simulation.runtime.get_connection"
)
@patch(
    "synthetic_database.simulation.runtime.load_simulation_config"
)
@patch(
    "synthetic_database.simulation.runtime.get_last_completed_date"
)
@patch(
    "synthetic_database.simulation.runtime.fail_abandoned_simulation_runs"
)
@patch(
    "synthetic_database.simulation.runtime.create_simulation_run"
)
@patch(
    "synthetic_database.simulation.runtime.simulate_date_range"
)
@patch(
    "synthetic_database.simulation.runtime.complete_simulation_run"
)
def test_historical_live_simulates_today_as_partial_day(
    mock_complete_run,
    mock_simulate_date_range,
    mock_create_run,
    mock_fail_abandoned,
    mock_last_completed,
    mock_load_config,
    mock_get_connection,
    mock_simulate_day,
    mock_run_live_sales,
    mock_get_annual_inflation,
):
    """
    Historical-live should simulate complete days through yesterday,
    then simulate today only through the current wall-clock time.
    """

    conn = MagicMock()
    mock_get_connection.return_value = conn

    now = datetime.now()
    start_datetime = now - timedelta(days=5)

    mock_load_config.return_value = make_config(
        mode="historical_live",
        start_datetime=start_datetime,
        end_datetime=None,
    )

    mock_fail_abandoned.return_value = 0
    mock_last_completed.return_value = None
    mock_create_run.return_value = 3
    mock_simulate_date_range.return_value = []
    mock_get_annual_inflation.return_value = 0.02

    mock_simulate_day.return_value = {
        "sales": 10,
        "purchase_orders": 2,
        "goods_receipts": 1,
        "returns": 1,
    }

    before_run = datetime.now()

    run_simulation()

    after_run = datetime.now()

    mock_simulate_date_range.assert_called_once()

    historical_kwargs = (
        mock_simulate_date_range.call_args.kwargs
    )

    assert historical_kwargs["end_date"] == (
        before_run.date() - timedelta(days=1)
    )

    mock_simulate_day.assert_called_once()

    partial_kwargs = mock_simulate_day.call_args.kwargs

    assert partial_kwargs["simulation_date"] == before_run.date()

    partial_cutoff = partial_kwargs["until_datetime"]

    assert before_run <= partial_cutoff <= after_run

    mock_run_live_sales.assert_called_once_with(
        conn=conn,
        scale="small",
        random_seed=42,
        live_profile="realistic",
    )

    conn.close.assert_called_once()


@patch(
    "synthetic_database.simulation.runtime.get_annual_inflation"
)
@patch(
    "synthetic_database.simulation.runtime.run_live_sales"
)
@patch(
    "synthetic_database.simulation.runtime.simulate_day"
)
@patch(
    "synthetic_database.simulation.runtime.get_connection"
)
@patch(
    "synthetic_database.simulation.runtime.load_simulation_config"
)
@patch(
    "synthetic_database.simulation.runtime.get_last_completed_date"
)
@patch(
    "synthetic_database.simulation.runtime.fail_abandoned_simulation_runs"
)
@patch(
    "synthetic_database.simulation.runtime.create_simulation_run"
)
@patch(
    "synthetic_database.simulation.runtime.simulate_date_range"
)
@patch(
    "synthetic_database.simulation.runtime.complete_simulation_run"
)
def test_partial_day_is_not_included_in_historical_checkpoint_range(
    mock_complete_run,
    mock_simulate_date_range,
    mock_create_run,
    mock_fail_abandoned,
    mock_last_completed,
    mock_load_config,
    mock_get_connection,
    mock_simulate_day,
    mock_run_live_sales,
    mock_get_annual_inflation,
):
    """
    The current partial day must not be passed to simulate_date_range,
    because only fully completed days may advance the daily checkpoint.
    """

    conn = MagicMock()
    mock_get_connection.return_value = conn

    now = datetime.now()

    mock_load_config.return_value = make_config(
        mode="historical_live",
        start_datetime=now - timedelta(days=3),
        end_datetime=None,
    )

    mock_fail_abandoned.return_value = 0
    mock_last_completed.return_value = None
    mock_create_run.return_value = 4
    mock_simulate_date_range.return_value = []
    mock_get_annual_inflation.return_value = 0.02

    mock_simulate_day.return_value = {
        "sales": 0,
        "purchase_orders": 0,
        "goods_receipts": 0,
        "returns": 0,
    }

    run_simulation()

    historical_kwargs = (
        mock_simulate_date_range.call_args.kwargs
    )

    assert historical_kwargs["end_date"] < now.date()

    partial_kwargs = mock_simulate_day.call_args.kwargs

    assert partial_kwargs["simulation_date"] == now.date()
    assert partial_kwargs["until_datetime"].date() == now.date()

    mock_complete_run.assert_called_once()

    mock_run_live_sales.assert_called_once()

    conn.close.assert_called_once()
