from dataclasses import dataclass
from datetime import datetime, timedelta
import random


@dataclass
class InitializationContext:
    current_datetime: datetime
    rng: random.Random

    @classmethod
    def create(
        cls,
        start_datetime: datetime,
        random_seed: int,
    ) -> "InitializationContext":
        return cls(
            current_datetime=start_datetime,
            rng=random.Random(random_seed),
        )

    def advance(self, min_seconds: int = 1, max_seconds: int = 15) -> datetime:
        self.current_datetime += timedelta(
            seconds=self.rng.randint(
                min_seconds,
                max_seconds,
            )
        )

        return self.current_datetime