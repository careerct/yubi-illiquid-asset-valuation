import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.backend.services.state import bootstrap,model
bootstrap(); print({"calibration_records":model.calibrator.n,"method":"split conformal absolute residual"})
