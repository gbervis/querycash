from pathlib import Path

import kagglehub

PROJECT_ROOT = Path(__file__).resolve().parents[1]

BIGBASKET_DATASET = "chinmayshanbhag/big-basket-products/versions/1"
BIGBASKET_DIR = PROJECT_ROOT / "data" / "raw"

def download_bigbasket() -> None:
    BIGBASKET_DIR.mkdir(parents=True, exist_ok=True)

    kagglehub.dataset_download(
        BIGBASKET_DATASET,
        output_dir=str(BIGBASKET_DIR),
    )

if __name__ == "__main__":
    download_bigbasket()