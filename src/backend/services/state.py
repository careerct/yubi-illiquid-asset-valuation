"""Process-local active dataset/model state with restart recovery."""
from pathlib import Path
from threading import RLock
import hashlib
import json
import pandas as pd

from ..ml.train import ValuationModel
from ..data_ingestion.synthetic import generate_synthetic_bonds
from ..preprocessing.pipeline import preprocess

lock = RLock()
model = ValuationModel()
dataset = None
quality = {}
inventory = []
model_version = "untrained"
calibration_version = "normalized-split-conformal-v1"
active_source_type = None


def _root():
    return Path(__file__).resolve().parents[3]


def dataset_fingerprint(frame):
    payload = pd.util.hash_pandas_object(frame, index=True).values.tobytes()
    return hashlib.sha256(payload).hexdigest()


def artifact_paths():
    folder = _root() / "models"
    return folder / "active_model.joblib", folder / "active_model.json"


def invalidate_model_artifact():
    for path in artifact_paths():
        if path.exists():
            path.unlink()


def persist_model():
    artifact, metadata = artifact_paths()
    model.save(artifact)
    metadata.write_text(json.dumps({
        "artifact_schema_version": 2,
        "model_version": model_version,
        "calibration_version": calibration_version,
        "source_type": active_source_type,
        "dataset_fingerprint": dataset_fingerprint(dataset),
        "model_name": model.model_name,
    }, indent=2))


def bootstrap():
    """Restore active CSV and its model artifact, or create deterministic demo data."""
    global dataset, quality, inventory, model_version, calibration_version, active_source_type
    if dataset is None:
        active_file = _root() / "data" / "processed" / "active_dataset.csv"
        if active_file.exists():
            raw = pd.read_csv(active_file)
            dataset, quality = preprocess(raw)
            source_types = sorted(dataset["source_type"].astype(str).str.upper().unique().tolist())
            inventory = [{
                "name": "Persisted active dataset",
                "provider": "Local processed dataset",
                "category": "Bond observations",
                "format": "CSV",
                "records": int(len(dataset)),
                "access_status": "restored",
                "source_type": ", ".join(source_types),
                "limitations": "Restored from active_dataset.csv; validate source provenance.",
            }]
        else:
            raw = generate_synthetic_bonds(600, 42)
            dataset, quality = preprocess(raw)
            inventory = [{
                "name": "Deterministic synthetic development dataset",
                "provider": "Internal generator",
                "category": "Synthetic bond observations",
                "format": "in-memory CSV-compatible",
                "records": int(len(dataset)),
                "access_status": "generated",
                "source_type": "SYNTHETIC",
                "limitations": "Not actual market transactions; software validation only.",
            }]

    source_types = sorted(dataset["source_type"].astype(str).str.upper().unique().tolist())
    artifact, metadata = artifact_paths()
    fingerprint = dataset_fingerprint(dataset)
    if active_source_type is None and len(source_types) == 1:
        active_source_type = source_types[0]
    elif active_source_type is None and metadata.exists():
        try:
            saved = json.loads(metadata.read_text())
            saved_source = str(saved.get("source_type", "")).upper()
            if (
                saved_source in source_types
                and saved.get("dataset_fingerprint") == fingerprint
            ):
                active_source_type = saved_source
        except (ValueError, OSError):
            pass

    if model.pipeline is None and len(dataset) >= 60 and active_source_type:
        restored = False
        if artifact.exists() and metadata.exists():
            try:
                meta = json.loads(metadata.read_text())
                if (
                    meta.get("artifact_schema_version") == 2
                    and meta.get("dataset_fingerprint") == fingerprint
                    and meta.get("source_type") == active_source_type
                ):
                    loaded = ValuationModel.load(artifact)
                    if not hasattr(loaded, "num_features") or not hasattr(loaded, "cat_features"):
                        raise ValueError("Model artifact schema is outdated")
                    model.__dict__.update(loaded.__dict__)
                    model_version = meta.get("model_version", "restored-model")
                    calibration_version = meta.get(
                        "calibration_version", calibration_version
                    )
                    restored = True
            except Exception:
                restored = False
        if not restored:
            model.fit(dataset, source_type=active_source_type)
            model_version = f"restored-{model.model_name.lower().replace(' ', '-')}"
            persist_model()
    return dataset
