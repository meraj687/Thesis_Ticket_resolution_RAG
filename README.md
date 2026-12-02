# SAP MDG Support Assistant: live demo of an MSc thesis

**▶ [Live demo: sap-mdg-rag.streamlit.app](https://sap-mdg-rag.streamlit.app)** (the first visit may take a minute while the model loads)

Free, public demo of my MSc thesis *"Intelligent SAP MDG Support Ticket
Classification and Resolution Recommendation Using NLP and Retrieval-Augmented
Generation (RAG)"* (MSc Artificial Intelligence, IU International University of
Applied Sciences, 2026).

**Thesis source code:** https://github.com/meraj687/SAP_Ticket_Recommendation_Thesis.
This repository runs that code (copied unchanged in `app/`) in a form that fits free hosting.

## What it does

Paste an SAP Master Data Governance support ticket, e.g. *"Vendor replication from
MDG to ECC fails with an RFC connection timeout"*. The system:

1. embeds the ticket (all-MiniLM-L6-v2) and searches a FAISS index of 55 curated
   SAP MDG knowledge records (cosine similarity, hybrid re-ranking)
2. rejects out-of-scope or low-confidence tickets instead of guessing
3. classifies business object, SAP module and category, and routes the ticket to a
   department and resolver role
4. returns root causes, diagnostic steps and resolutions, each traceable to a
   retrieved record, with a confidence score

## Thesis results (from `evaluation/results/`)

| Evaluation | Result |
|---|---|
| Pilot study (10 tickets) | 10/10 correct accept/reject decisions |
| 25-query stress suite | 11/14 scored queries passed; 4/4 out-of-scope queries rejected |
| Business-object classification | 77.3% vs. a 32.7% majority-class baseline |
| Category classification | 81.5%, **below** the 92.7% majority baseline: 51 of 55 records are "Replication", so this figure says little (reported honestly in the thesis) |
| LLM ablation (Llama 3.2 on vs. off) | Same retrieval decisions on all 25 queries; response time ~2 s without the LLM vs. 20–36 s with it |

## How this demo differs from the thesis setup

| Thesis | Demo | Verified |
|---|---|---|
| `sentence-transformers` + PyTorch | The **same model as ONNX** (onnxruntime), with no PyTorch, to fit free hosting | All 55 knowledge vectors match the thesis's stored vectors (cosine 1.000000, max difference 1.4e-7) |
| Llama 3.2 via Ollama writes the summary | No LLM on the host, so the thesis's **built-in fallback** answers from the knowledge base | The 25-query suite reproduces the thesis's no-LLM run exactly: status 25/25, business object 25/25, score difference 0.00. Pilot: 10/10 identical |
| FastAPI backend + Streamlit dashboard as two processes | Same FastAPI app called **in-process** (FastAPI TestClient) | API validation and error handling unchanged |

Reproduce the verification: `python verify_embeddings.py`

The adapters are in `demo_support.py` and `streamlit_app.py`. The thesis code in `app/`
is a copy of the thesis's final local version and has not been modified.

## Data

The tickets and the knowledge base are **synthetic**, generated from templates written
for the thesis (`app/data/dataset_generator.py`, `app/knowledge/`), with no real company or client data.
This demo runs on Streamlit Community Cloud: please don't enter confidential ticket text.

## Run locally

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run streamlit_app.py
```

## Deploy (Streamlit Community Cloud)

share.streamlit.io → Create app → this repository, branch `main`, main file
`streamlit_app.py`, Python 3.12.

## License

MIT, see [LICENSE](LICENSE).
