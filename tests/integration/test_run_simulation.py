"""Integration tests for the simulation runtime."""

from datetime import datetime
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from synthetic_database.simulation.runtime import run_simulation


def test_run_simulation_marks_run_failed_on_error():
    """Mark the simulation run as failed when execution fails."""

    config = SimpleNamespace(
        mode="historical",
        start_datetime=datetime(2021, 4, 1),
        end_datetime=datetime(2021, 4, 3, 23, 59, 59),
        scale="small",
        random_seed=42,
        live_profile="realistic",
    )

    conn = MagicMock()
    run_id = 123

    with (
        patch(
            "synthetic_database.simulation.runtime.load_simulation_config",
            return_value=config,
        ),
        patch(
            "synthetic_database.simulation.runtime.get_connection",
            return_value=conn,
        ),
        patch(
            "synthetic_database.simulation.runtime.get_last_completed_date",
            return_value=None,
        ),
        patch(
            "synthetic_database.simulation.runtime.create_simulation_run",
            return_value=run_id,
        ),
        patch(
            "synthetic_database.simulation.runtime.simulate_date_range",
            side_effect=RuntimeError("Simulated failure"),
        ),
        patch(
            "synthetic_database.simulation.runtime.fail_simulation_run",
        ) as mock_fail_run,
        patch(
            "synthetic_database.simulation.runtime.fail_abandoned_simulation_runs",
            return_value=0,
        ),
    ):
        with pytest.raises(
            RuntimeError,
            match="Simulated failure",
        ):
            run_simulation()

    conn.rollback.assert_called_once()

    mock_fail_run.assert_called_once_with(
        conn=conn,
        run_id=run_id,
    )

    assert conn.commit.call_count == 3
    conn.close.assert_called_once()

def test_run_simulation_reconciles_abandoned_runs():
    """Reconcile abandoned runs before reading the checkpoint."""

    config = SimpleNamespace(
        mode="historical",
        start_datetime=datetime(2021, 4, 1),
        end_datetime=datetime(2021, 4, 3, 23, 59, 59),
        scale="small",
        random_seed=42,
        live_profile="realistic",
    )

    conn = MagicMock()
    calls = []

    def fail_abandoned(conn):
        calls.append("fail_abandoned")
        return 2

    def get_checkpoint(conn):
        calls.append("get_checkpoint")
        return datetime(2021, 4, 3).date()

    with (
        patch(
            "synthetic_database.simulation.runtime.load_simulation_config",
            return_value=config,
        ),
        patch(
            "synthetic_database.simulation.runtime.get_connection",
            return_value=conn,
        ),
        patch(
            "synthetic_database.simulation.runtime.fail_abandoned_simulation_runs",
            side_effect=fail_abandoned,
        ),
        patch(
            "synthetic_database.simulation.runtime.get_last_completed_date",
            side_effect=get_checkpoint,
        ),
    ):
        run_simulation()

    assert calls == [
        "fail_abandoned",
        "get_checkpoint",
    ]

    conn.commit.assert_called_once()
    conn.close.assert_called_once()
