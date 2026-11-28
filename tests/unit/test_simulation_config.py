"""Unit tests for simulation configuration."""

from pathlib import Path

import pytest

from synthetic_database.simulation_config import load_simulation_config


def write_config(
    tmp_path: Path,
    content: str,
) -> Path:
    """Create a temporary simulation configuration file."""
    config_path = tmp_path / "simulation.yaml"
    config_path.write_text(content, encoding="utf-8")
    return config_path


def test_historical_mode(tmp_path: Path) -> None:
    config_path = write_config(
        tmp_path,
        """
simulation:
  mode: historical
  start_datetime: 2021-01-03T00:00:00
  end_datetime: 2021-01-20T23:59:59
  scale: small
  random_seed: 42
""",
    )

    config = load_simulation_config(config_path)

    assert config.mode == "historical"
    assert config.start_datetime.year == 2021
    assert config.end_datetime.year == 2021
    assert config.scale == "small"
    assert config.random_seed == 42


def test_historical_live_mode(tmp_path: Path) -> None:
    config_path = write_config(
        tmp_path,
        """
simulation:
  mode: historical_live
  start_datetime: 2021-01-03T00:00:00
  end_datetime: 2021-01-20T23:59:59
  scale: small
  random_seed: 42
""",
    )

    config = load_simulation_config(config_path)

    assert config.mode == "historical_live"
    assert config.start_datetime is not None
    assert config.end_datetime is not None


def test_historical_live_without_end_datetime(
    tmp_path: Path,
) -> None:
    config_path = write_config(
        tmp_path,
        """
simulation:
  mode: historical_live
  start_datetime: 2021-01-03T00:00:00
  scale: small
  random_seed: 42
""",
    )

    config = load_simulation_config(config_path)

    assert config.mode == "historical_live"
    assert config.start_datetime is not None
    assert config.end_datetime is None


def test_live_mode(tmp_path: Path) -> None:
    config_path = write_config(
        tmp_path,
        """
simulation:
  mode: live
  scale: small
  random_seed: 42
""",
    )

    config = load_simulation_config(config_path)

    assert config.mode == "live"
    assert config.start_datetime is None
    assert config.end_datetime is None


def test_invalid_mode_raises_error(tmp_path: Path) -> None:
    config_path = write_config(
        tmp_path,
        """
simulation:
  mode: invalid
  scale: small
""",
    )

    with pytest.raises(
        ValueError,
        match="simulation.mode must be one of",
    ):
        load_simulation_config(config_path)


def test_live_mode_rejects_start_datetime(
    tmp_path: Path,
) -> None:
    config_path = write_config(
        tmp_path,
        """
simulation:
  mode: live
  start_datetime: 2021-01-03T00:00:00
  scale: small
""",
    )

    with pytest.raises(
        ValueError,
        match="start_datetime must not be set in live mode",
    ):
        load_simulation_config(config_path)


def test_live_mode_rejects_end_datetime(
    tmp_path: Path,
) -> None:
    config_path = write_config(
        tmp_path,
        """
simulation:
  mode: live
  end_datetime: 2021-01-20T23:59:59
  scale: small
""",
    )

    with pytest.raises(
        ValueError,
        match="end_datetime must not be set in live mode",
    ):
        load_simulation_config(config_path)


def test_historical_mode_requires_end_datetime(
    tmp_path: Path,
) -> None:
    config_path = write_config(
        tmp_path,
        """
simulation:
  mode: historical
  start_datetime: 2021-01-03T00:00:00
  scale: small
""",
    )

    with pytest.raises(
        ValueError,
        match="end_datetime is required in historical mode",
    ):
        load_simulation_config(config_path)


def test_end_datetime_cannot_precede_start_datetime(
    tmp_path: Path,
) -> None:
    config_path = write_config(
        tmp_path,
        """
simulation:
  mode: historical
  start_datetime: 2021-01-20T00:00:00
  end_datetime: 2021-01-03T00:00:00
  scale: small
""",
    )

    with pytest.raises(
        ValueError,
        match="end_datetime cannot be earlier",
    ):
        load_simulation_config(config_path)

def test_start_datetime_cannot_precede_minimum(
    tmp_path: Path,
) -> None:
    config_path = write_config(
        tmp_path,
        """
simulation:
  mode: historical
  start_datetime: 2001-03-16T00:00:00
  end_datetime: 2001-03-20T23:59:59
  scale: small
""",
    )

    with pytest.raises(
        ValueError,
        match="start_datetime cannot be earlier",
    ):
        load_simulation_config(config_path)


def test_historical_live_rejects_future_end_datetime(
    tmp_path: Path,
) -> None:
    config_path = write_config(
        tmp_path,
        """
simulation:
  mode: historical_live
  start_datetime: 2021-01-03T00:00:00
  end_datetime: 2999-01-01T00:00:00
  scale: small
""",
    )

    with pytest.raises(
        ValueError,
        match="end_datetime cannot be in the future",
    ):
        load_simulation_config(config_path)


def test_missing_mode_defaults_to_historical(
    tmp_path: Path,
) -> None:
    config_path = write_config(
        tmp_path,
        """
simulation:
  start_datetime: 2021-01-03T00:00:00
  end_datetime: 2021-01-20T23:59:59
  scale: small
""",
    )

    config = load_simulation_config(config_path)

    assert config.mode == "historical"

def test_live_profile_defaults_to_realistic(
    tmp_path: Path,
) -> None:
    config_path = write_config(
        tmp_path,
        """
simulation:
  mode: live
  scale: small
""",
    )

    config = load_simulation_config(config_path)

    assert config.live_profile == "realistic"


def test_invalid_live_profile_raises_error(
    tmp_path: Path,
) -> None:
    config_path = write_config(
        tmp_path,
        """
simulation:
  mode: live
  scale: small
  live_profile: mojoneitor
""",
    )

    with pytest.raises(
        ValueError,
        match="simulation.live_profile must be either",
    ):
        load_simulation_config(config_path)
