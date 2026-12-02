"""
Embedding Repository

Loads embeddings and knowledge metadata used by the retrieval engine.

Paths are resolved from the project root (see app/core/paths.py) so the
application runs identically from any working directory.
"""

import json

import joblib

from app.core.paths import EMBEDDING_PATH, KNOWLEDGE_PATH
from app.models.knowledge_record import KnowledgeRecord


class EmbeddingRepository:

    EMBEDDING_PATH = EMBEDDING_PATH
    KNOWLEDGE_PATH = KNOWLEDGE_PATH

    @classmethod
    def load_embeddings(cls):

        if not cls.EMBEDDING_PATH.exists():
            raise FileNotFoundError(
                f"Embedding file not found: {cls.EMBEDDING_PATH}\n"
                "Run 'python main.py' once to build the embeddings "
                "and the FAISS index."
            )

        return joblib.load(cls.EMBEDDING_PATH)

    @classmethod
    def load_records(cls):

        if not cls.KNOWLEDGE_PATH.exists():
            raise FileNotFoundError(
                f"Knowledge file not found: {cls.KNOWLEDGE_PATH}"
            )

        with open(cls.KNOWLEDGE_PATH, encoding="utf-8") as file:
            data = json.load(file)

        if not isinstance(data, list):
            raise ValueError(
                f"Expected a JSON array of records in {cls.KNOWLEDGE_PATH}, "
                f"found {type(data).__name__}."
            )

        return [KnowledgeRecord.from_dict(record) for record in data]
