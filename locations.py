import os
from pathlib import Path

BASE = Path(__file__).resolve().parent
MODEL = Path(os.getenv('LOCALSCRIBE_MODEL', BASE / 'assets'))
SPEAKER = Path(os.getenv('LOCALSCRIBE_SPEAKER', BASE / 'assets'))
CACHE = Path(os.getenv('LOCALSCRIBE_CACHE', BASE))
