from threading import RLock
from ..ml.train import ValuationModel
from ..data_ingestion.synthetic import generate_synthetic_bonds
from ..preprocessing.pipeline import preprocess

lock=RLock(); model=ValuationModel(); dataset=None; quality={}; inventory=[]; model_version="initial-v1"; calibration_version="normalized-split-conformal-v1"
def bootstrap():
    global dataset, quality, inventory
    if dataset is None:
        raw=generate_synthetic_bonds(600,42)
        dataset,quality=preprocess(raw)
        inventory=[{"name":"Deterministic synthetic development dataset","provider":"Internal generator","category":"Synthetic bond observations","format":"in-memory CSV-compatible","records":len(dataset),"access_status":"generated","source_type":"synthetic","limitations":"Not actual market transactions; suitable for software validation only."}]
    if model.pipeline is None:
        model.fit(dataset)
    return dataset
