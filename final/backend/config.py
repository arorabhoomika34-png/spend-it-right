"""Settings. Everything except the optional LLM has a working default."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
MODEL_DIR = Path(os.getenv("MODEL_DIR") or BASE_DIR / "models")
DATA_DIR = Path(os.getenv("DATA_DIR") or BASE_DIR / "data")

ALLOWED_ORIGINS = [o.strip().rstrip("/") for o in os.getenv(
    "ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",") if o.strip()]

# Optional OpenAI-compatible language model, used only to interpret wording.
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "").rstrip("/")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "")

MAX_TEXT = 2000
MAX_CREATORS_LIMIT = 20
DEFAULT_MAX_CREATORS = 8
