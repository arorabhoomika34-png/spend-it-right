"""Settings. Everything has a default that matches the previous hardcoded values."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
MODEL_DIR = Path(os.getenv("MODEL_DIR") or BASE_DIR / "models")
DATA_DIR = Path(os.getenv("DATA_DIR") or BASE_DIR / "data")

ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "ALLOWED_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if origin.strip()
]

# Upper limits to stop oversized requests
MAX_GOAL_LENGTH = 2000
MAX_CREATORS_LIMIT = 50
