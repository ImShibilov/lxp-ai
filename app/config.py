"""Central configuration. Defaults are safe for local development."""
from pathlib import Path
import os
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[1]
load_dotenv(ROOT_DIR / ".env")
DATASET_FILE = ROOT_DIR / "combined_learning_materials.json"
INDEX_FILE = ROOT_DIR / "rag_index.json"
WEB_DIR = ROOT_DIR / "web"
OLLAMA_URL = os.getenv("LXP_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
CHAT_MODEL = os.getenv("LXP_CHAT_MODEL", "qwen2.5:7b")
EMBED_MODEL = os.getenv("LXP_EMBED_MODEL", "nomic-embed-text")
MIN_SIMILARITY = float(os.getenv("LXP_MIN_SIMILARITY", "0.82"))
MAX_QUESTION_LENGTH = 2000
MAX_CONTEXT_CHARS = 18000
MAX_WEB_SOURCES = 3
