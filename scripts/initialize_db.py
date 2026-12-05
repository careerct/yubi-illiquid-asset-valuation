import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.backend.main import startup
startup(); print('Database schema initialized and sample synthetic records inserted if empty.')
