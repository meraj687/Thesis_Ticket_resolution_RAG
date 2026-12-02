"""Live demo entry point (Streamlit Community Cloud): main file = streamlit_app.py, Python 3.12.

Runs the thesis dashboard (app/ui/dashboard_v2.py) unchanged, with the adapters
from demo_support.py: ONNX embeddings instead of PyTorch, and the FastAPI backend
called in-process. See README.md.
"""
import os
import runpy
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("MDG_API_BASE", "http://inprocess")
# Nothing listens on this port, so the thesis's Ollama client fails fast and the
# thesis falls back to its knowledge base (as in its no-LLM ablation run).
os.environ.setdefault("OLLAMA_HOST", "http://127.0.0.1:9")

import demo_support  # noqa: E402

demo_support.install_embedding_shim()


@st.cache_resource(show_spinner=False)
def api_client():
    """The thesis FastAPI app, created once per server and shared by all visitors."""
    from fastapi.testclient import TestClient

    from app.api.app import app

    return TestClient(app)


demo_support.install_inprocess_api(api_client)

# The thesis dashboard says analysis runs locally and grounds an LLM. In this public
# copy neither is true, so a notice is shown right under the page setup (the
# dashboard calls st.set_page_config first; this wraps it without editing the dashboard).
DEMO_NOTICE = (
    "**Public demo of an MSc thesis.** This copy runs on Streamlit Community Cloud, so text you "
    "enter is processed on that server: please don't enter confidential ticket data. The LLM "
    "(Llama 3.2) isn't available here, so answers come from the thesis's knowledge base. In the "
    "thesis's ablation this no-LLM mode made the same retrieval decisions, about 10x faster. "
    "Code: github.com/meraj687/SAP_Ticket_Recommendation_Thesis"
)
if not getattr(st, "_mdg_notice_wrapped", False):
    _set_page_config = st.set_page_config

    def _set_page_config_with_notice(*args, **kwargs):
        _set_page_config(*args, **kwargs)
        st.info(DEMO_NOTICE, icon="ℹ️")

    st.set_page_config = _set_page_config_with_notice
    st._mdg_notice_wrapped = True

runpy.run_path(str(ROOT / "app" / "ui" / "dashboard_v2.py"), run_name="__main__")
