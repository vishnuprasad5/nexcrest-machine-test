from functools import lru_cache
from pathlib import Path

import joblib

from ..config import settings


@lru_cache(maxsize=1)
def _load_pipeline(path: Path, modified_ns: int):
    return joblib.load(path)


def load_pipeline():
    path = settings.model_path.resolve()
    return _load_pipeline(path, path.stat().st_mtime_ns)
