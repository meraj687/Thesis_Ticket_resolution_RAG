"""
Project path resolution.

Every file location in the project is derived from PROJECT_ROOT, which is
computed from this file's own location. This means the application behaves
identically whether it is started from the repository root, from VS Code's
debugger, or from any other working directory.
"""

from pathlib import Path

# app/core/paths.py -> app/core -> app -> <project root>
PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data"
MODELS_DIR = PROJECT_ROOT / "models"
REPORTS_DIR = PROJECT_ROOT / "reports"

KNOWLEDGE_PATH = DATA_DIR / "knowledge" / "sap_mdg_knowledge.json"
EMBEDDING_PATH = MODELS_DIR / "embeddings" / "knowledge_embeddings.pkl"
FAISS_INDEX_PATH = MODELS_DIR / "faiss" / "faiss.index"


def ensure_dirs() -> None:
    """Create the writable output directories if they do not exist."""
    for path in (
        EMBEDDING_PATH.parent,
        FAISS_INDEX_PATH.parent,
        REPORTS_DIR,
    ):
        path.mkdir(parents=True, exist_ok=True)
