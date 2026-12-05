import sys
from pathlib import Path
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.backend.preprocessing.pipeline import preprocess
src=Path(sys.argv[1]) if len(sys.argv)>1 else Path('data/synthetic/synthetic_bond_observations.csv')
df=pd.read_csv(src); clean,report=preprocess(df); out=Path('data/processed/clean_bonds.csv'); out.parent.mkdir(parents=True,exist_ok=True); clean.to_csv(out,index=False)
Path('reports/data_quality_report.md').write_text('# Data Quality Report\n\n```json\n'+__import__('json').dumps(report,indent=2)+'\n```\n')
print(report)
