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


@dataclass(frozen=True)
class SimulationConfig:
    start_datetime: datetime
    end_datetime: datetime | None
    scale: str
    random_seed: int


def load_simulation_config(
    config_path: Path = DEFAULT_CONFIG_PATH,
) -> SimulationConfig:
    with config_path.open("r", encoding="utf-8") as file:
        raw_config = yaml.safe_load(file)

    simulation = raw_config["simulation"]

    start_datetime = simulation.get("start_datetime")
    end_datetime = simulation.get("end_datetime")
    scale = simulation.get("scale", "medium")
    random_seed = simulation.get("random_seed", 42)

    # If it is None, default to the first Monday 5 years ago.
    if start_datetime is None:
        current_year = datetime.now().year
        start_year = current_year - 5
    
        start_datetime = datetime(
            year=start_year,
            month=1,
            day=1,
        )
    
        while start_datetime.weekday() != 0:
            start_datetime += timedelta(days=1)

    if start_datetime < MIN_SIMULATION_DATETIME:
        raise ValueError(
            "start_datetime cannot be earlier than "
            "2001-03-17T00:00:00"
        )

    if isinstance(start_datetime, str):
        start_datetime = datetime.fromisoformat(start_datetime)

    if isinstance(end_datetime, str):
        end_datetime = datetime.fromisoformat(end_datetime)

    if scale not in VALID_SCALES:
        raise ValueError(
            f"Invalid scale '{scale}'. "
            f"Expected one of: {sorted(VALID_SCALES)}"
        )

    if (
        end_datetime is not None
        and end_datetime < start_datetime
    ):
        raise ValueError(
            "end_datetime cannot be earlier than start_datetime"
        )

    return SimulationConfig(
        start_datetime=start_datetime,
        end_datetime=end_datetime,
        scale=scale,
        random_seed=random_seed,
    )