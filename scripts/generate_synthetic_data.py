import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.backend.data_ingestion.synthetic import generate_synthetic_bonds
n=int(sys.argv[1]) if len(sys.argv)>1 else 600
out=Path('data/synthetic/synthetic_bond_observations.csv'); out.parent.mkdir(parents=True,exist_ok=True)
generate_synthetic_bonds(n,42).to_csv(out,index=False)
print(f"Generated {n} explicitly synthetic observations at {out}")
