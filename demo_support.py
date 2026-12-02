"""Adapters that let the thesis code run as a free, single-process web demo.

The thesis code itself is copied unchanged. Two things differ from the
thesis setup, and both are swapped in here from the outside:

1. Embeddings without PyTorch.
   The thesis loads `SentenceTransformer("all-MiniLM-L6-v2")`. Here the same
   model runs as an ONNX file through onnxruntime (shipped with ChromaDB), which
   saves about 1 GB and fits free hosting. Verified against the vectors the
   thesis stored in models/knowledge_embeddings.pkl (see verify_embeddings.py).

2. Backend and dashboard in one process.
   The thesis dashboard calls its FastAPI backend over HTTP. Free hosts run a
   single process, so requests to http://inprocess are routed to the same
   FastAPI app through FastAPI's TestClient. Validation and error handling in
   the API still run exactly as in the thesis.

No LLM: Ollama isn't available on the host, and the thesis code is designed
to fall back to its curated knowledge base in that case. The thesis's own
ablation showed this changes no retrieval decision (and is ~10x faster).
"""
from __future__ import annotations

import sys
import types
from functools import lru_cache

import numpy as np

IN_PROCESS_BASE = "http://inprocess"
MODEL_NAMES = {"all-MiniLM-L6-v2", "sentence-transformers/all-MiniLM-L6-v2"}


@lru_cache(maxsize=1)
def _onnx_model():
    from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2

    return ONNXMiniLM_L6_V2()  # downloads once and checks its SHA-256 checksum


class OnnxSentenceTransformer:
    """Drop-in for the part of `SentenceTransformer` the thesis uses: `.encode()`."""

    def __init__(self, model_name_or_path: str = "all-MiniLM-L6-v2", *args, **kwargs):
        if model_name_or_path not in MODEL_NAMES:
            raise ValueError(f"Only all-MiniLM-L6-v2 is available in the demo, not {model_name_or_path!r}")

    def encode(self, sentences, convert_to_numpy: bool = True, normalize_embeddings: bool = False, **kwargs):
        single = isinstance(sentences, str)
        texts = [sentences] if single else list(sentences)
        vectors = np.asarray(_onnx_model()(texts), dtype=np.float32)
        if normalize_embeddings:
            vectors = vectors / np.linalg.norm(vectors, axis=1, keepdims=True)
        return vectors[0] if single else vectors


def install_embedding_shim() -> None:
    """Make `from sentence_transformers import SentenceTransformer` return the ONNX version."""
    module = types.ModuleType("sentence_transformers")
    module.SentenceTransformer = OnnxSentenceTransformer
    sys.modules["sentence_transformers"] = module


def install_inprocess_api(get_client) -> None:
    """Route requests.get/post for http://inprocess/... to the in-process FastAPI app."""
    import requests

    if getattr(requests, "_mdg_demo_patched", False):  # Streamlit re-runs the script on every click
        return
    real = {"get": requests.get, "post": requests.post}

    def route(method: str, url: str, **kwargs):
        if not url.startswith(IN_PROCESS_BASE):
            return real[method](url, **kwargs)
        kwargs.pop("timeout", None)
        resp = get_client().request(method.upper(), url[len(IN_PROCESS_BASE):] or "/", **kwargs)
        # Re-wrap as a real requests.Response so the dashboard's error handling
        # (raise_for_status, requests.HTTPError, .json()) works unchanged.
        out = requests.models.Response()
        out.status_code = resp.status_code
        out._content = resp.content
        out.headers = requests.structures.CaseInsensitiveDict(resp.headers)
        out.url, out.reason, out.encoding = url, resp.reason_phrase, resp.encoding or "utf-8"
        return out

    requests.get = lambda url, **kw: route("get", url, **kw)
    requests.post = lambda url, **kw: route("post", url, **kw)
    requests._mdg_demo_patched = True
