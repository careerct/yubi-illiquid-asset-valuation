from pathlib import Path
import argparse, json, sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from src.backend.data_ingestion.real_observations import build_real_observations

def main():
    parser = argparse.ArgumentParser(
        description="Build historical real observations from normalized NSE/RBI files."
    )
    parser.add_argument(
        "--price-face-value-basis", type=float, required=True,
        help="Verified NSE price quote face-value basis; do not guess this value."
    )
    args = parser.parse_args()
    _, report = build_real_observations(args.price_face_value_basis)
    print(json.dumps(report, indent=2))

if __name__ == "__main__":
    main()
