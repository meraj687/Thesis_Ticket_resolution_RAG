"""Prove the demo (ONNX embeddings, no PyTorch, no LLM) reproduces the thesis results.

    python verify_embeddings.py

1. Re-embeds all knowledge records with the ONNX model and compares them with
   the vectors the thesis stored (models/knowledge_embeddings.pkl, built with
   sentence-transformers).
2. Re-runs the thesis's 25-query suite through the same service the API uses
   and compares status, semantic score and business object with the thesis's
   recorded no-LLM run (evaluation/results/query_suite_results_no_llm.csv).
3. Re-runs the 10 pilot tickets and compares status and top match with
   evaluation/results/pilot_evaluation_results.csv.
"""
import csv
import os
import sys
from pathlib import Path

import joblib
import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("OLLAMA_HOST", "http://127.0.0.1:9")  # no LLM, like the demo

import demo_support  # noqa: E402

demo_support.install_embedding_shim()

from app.core.paths import EMBEDDING_PATH  # noqa: E402
from app.repositories.embedding_repository import EmbeddingRepository  # noqa: E402
from app.services.recommendation_service import RecommendationService  # noqa: E402
from evaluation.test_queries import QUERIES  # noqa: E402

RESULTS = ROOT / "evaluation" / "results"

# 1. Knowledge vectors -------------------------------------------------------
records = EmbeddingRepository.load_records()
stored = np.asarray(joblib.load(EMBEDDING_PATH), dtype=np.float32)
onnx = demo_support.OnnxSentenceTransformer().encode([r.to_embedding_text() for r in records],
                                                    normalize_embeddings=True)
cos = (stored * onnx).sum(axis=1)
print(f"1. knowledge vectors: {len(records)} records, min cosine {cos.min():.6f}, "
      f"max abs diff {np.abs(stored - onnx).max():.2e}")

service = RecommendationService()

# 2. Query suite (thesis no-LLM run) ------------------------------------------
recorded = {row["id"]: row for row in csv.DictReader(open(RESULTS / "query_suite_results_no_llm.csv", encoding="utf-8"))}
same_status = same_bo = 0
max_score_diff = 0.0
for q in QUERIES:
    out = service.analyze_ticket(q["ticket"])
    rec = recorded[q["id"]]
    same_status += out.get("status") == rec["status"]
    incidents = out.get("similar_incidents") or [{}]
    semantic = incidents[0].get("semantic_similarity", incidents[0].get("similarity"))
    if semantic is not None and rec["semantic_%"]:
        max_score_diff = max(max_score_diff, abs(float(semantic) - float(rec["semantic_%"])))
    bo = (out.get("recommendation") or {}).get("business_object") or incidents[0].get("business_object") or ""
    same_bo += (bo or "") == (rec["business_object"] or "")
print(f"2. query suite: status identical {same_status}/{len(QUERIES)}, business object identical "
      f"{same_bo}/{len(QUERIES)}, max semantic-score difference {max_score_diff:.2f} points")

# 3. Pilot tickets ------------------------------------------------------------
pilot = list(csv.DictReader(open(RESULTS / "pilot_evaluation_results.csv", encoding="utf-8")))
same = 0
for row in pilot:
    out = service.analyze_ticket(row["ticket"])
    top = (out.get("similar_incidents") or [{}])[0].get("issue", "")
    ok = out.get("status") == row["status"] and (row["status"] != "success" or top == row["top_issue"])
    same += ok
    if not ok:
        print(f"   pilot {row['test_id']}: recorded {row['status']} / {row['top_issue']!r}, "
              f"demo {out.get('status')} / {top!r}")
print(f"3. pilot tickets: status and top match identical {same}/{len(pilot)}")
