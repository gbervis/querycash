import os
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

import yaml


PROJECT_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_CONFIG_PATH = Path(
    os.getenv(
        "QUERYCASH_CONFIG_FILE",
        PROJECT_ROOT / "config" / "simulation.yaml",
    )
)

MIN_SIMULATION_DATETIME = datetime(2001, 3, 17)

VALID_SCALES = {"small", "medium", "large"}

VALID_SIMULATION_MODES = {
    "historical",
    "historical_live",
    "live",
}

VALID_LIVE_PROFILES = {
    "realistic",
    "continuous",
}


@dataclass(frozen=True)
class SimulationConfig:
    mode: str
    start_datetime: datetime | None
    end_datetime: datetime | None
    scale: str
    random_seed: int
    live_profile: str


def load_simulation_config(
    config_path: Path = DEFAULT_CONFIG_PATH,
) -> SimulationConfig:
    with config_path.open("r", encoding="utf-8") as file:
        raw_config = yaml.safe_load(file)

    simulation = raw_config["simulation"]

    mode = simulation.get("mode", "historical")

    if mode not in VALID_SIMULATION_MODES:
        raise ValueError(
            "simulation.mode must be one of: "
            "'historical', 'historical_live', 'live'"
        )

    start_datetime = simulation.get("start_datetime")
    end_datetime = simulation.get("end_datetime")
    scale = simulation.get("scale", "medium")
    random_seed = simulation.get("random_seed", 42)

    live_profile = simulation.get(
        "live_profile",
        "realistic",
    )

    if live_profile not in VALID_LIVE_PROFILES:
        raise ValueError(
            "simulation.live_profile must be either "
            "'realistic' or 'continuous'"
        )

    # Historical modes default to the first Monday 5 years ago.
    if (
        mode in {"historical", "historical_live"}
        and start_datetime is None
    ):
        current_year = datetime.now().year
        start_year = current_year - 5
    
        start_datetime = datetime(
            year=start_year,
            month=1,
            day=1,
        )
    
        while start_datetime.weekday() != 0:
            start_datetime += timedelta(days=1)
    
    if isinstance(start_datetime, str):
        start_datetime = datetime.fromisoformat(start_datetime)
    
    if isinstance(end_datetime, str):
        end_datetime = datetime.fromisoformat(end_datetime)
    
    if (
        start_datetime is not None
        and start_datetime < MIN_SIMULATION_DATETIME
    ):
        raise ValueError(
            "start_datetime cannot be earlier than "
            "2001-03-17T00:00:00"
        )

    if scale not in VALID_SCALES:
        raise ValueError(
            f"Invalid scale '{scale}'. "
            f"Expected one of: {sorted(VALID_SCALES)}"
        )

    if mode == "historical":
        if end_datetime is None:
            raise ValueError(
                "end_datetime is required in historical mode"
            )

        if end_datetime < start_datetime:
            raise ValueError(
                "end_datetime cannot be earlier than start_datetime"
            )

    elif mode == "historical_live":
        if (
            end_datetime is not None
            and end_datetime < start_datetime
        ):
            raise ValueError(
                "end_datetime cannot be earlier than start_datetime"
            )

        if (
            end_datetime is not None
            and end_datetime > datetime.now()
        ):
            raise ValueError(
                "end_datetime cannot be in the future "
                "in historical_live mode"
            )

    elif mode == "live":
        if start_datetime is not None:
            raise ValueError(
                "start_datetime must not be set in live mode"
            )

        if end_datetime is not None:
            raise ValueError(
                "end_datetime must not be set in live mode"
            )

    return SimulationConfig(
        mode=mode,
        start_datetime=start_datetime,
        end_datetime=end_datetime,
        scale=scale,
        random_seed=random_seed,
        live_profile=live_profile,
    )