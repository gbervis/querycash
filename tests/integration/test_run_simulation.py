"""Integration tests for the simulation runtime."""

from datetime import datetime
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from synthetic_database.simulation.runtime import run_simulation


def test_run_simulation_marks_run_failed_on_error():
    """Mark the simulation run as failed when execution fails."""

    config = SimpleNamespace(
        start_datetime=datetime(2021, 4, 1),
        end_datetime=datetime(2021, 4, 3, 23, 59, 59),
        scale="small",
        random_seed=42,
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

    assert conn.commit.call_count == 2
    conn.close.assert_called_once()
