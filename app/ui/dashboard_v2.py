"""
=============================================================================
SAP MDG Intelligent Support Assistant
Enterprise Dashboard  ·  v3
=============================================================================

Streamlit front-end for the RAG ticket-resolution API.

Design notes
------------
* Single source of truth for colour/spacing lives in THEMES + build_css().
  Nothing else in this file hard-codes a hex value.
* Every API result is kept in st.session_state, so interacting with any
  widget (theme switch, tab, download button) no longer wipes the analysis.
* All rendering paths use .get() with defaults - a missing or malformed
  field degrades to a placeholder instead of raising KeyError.
* All model/user supplied strings are HTML-escaped before they reach
  unsafe_allow_html markup.

Run with:
    streamlit run app/ui/dashboard_v2.py
=============================================================================
"""

from __future__ import annotations

import html
import json
import os
import re
import sys
import time
from typing import Any

# ---------------------------------------------------------------------------
# Project root bootstrap (allows `streamlit run app/ui/dashboard_v2.py`)
# ---------------------------------------------------------------------------

PROJECT_ROOT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..")
)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import pandas as pd
import requests
import streamlit as st

try:
    import altair as alt

    HAS_ALTAIR = True
except ImportError:  # pragma: no cover
    HAS_ALTAIR = False

try:
    import app.utils.report_generator as report_generator

    HAS_PDF = True
except Exception:  # pragma: no cover - reportlab missing, etc.
    report_generator = None
    HAS_PDF = False


# ===========================================================================
# CONFIGURATION
# ===========================================================================

API_BASE = os.getenv("MDG_API_BASE", "http://127.0.0.1:8000")
API_URL = f"{API_BASE}/analyze-ticket"
HEALTH_URL = f"{API_BASE}/"
REQUEST_TIMEOUT = 180

APP_TITLE = "SAP MDG Intelligent Support Assistant"
APP_SUBTITLE = (
    "Retrieval-Augmented Resolution Recommendation for SAP Master Data Governance"
)

AUTHOR = "Mohammad Aryaan"
PROGRAMME = "MSc Artificial Intelligence · IU International University"

EXAMPLE_TICKETS = [
    "Vendor replication from MDG to ECC fails with an RFC connection timeout.",
    "Customer master change request is stuck in workflow approval for 3 days.",
    "Duplicate business partner records created after data load from S/4HANA.",
    "Material master fields are greyed out for the requester in the Fiori app.",
]

st.set_page_config(
    page_title=APP_TITLE,
    page_icon="🧠",
    layout="wide",
    # "auto" keeps the sidebar open on desktop but collapses it on small
    # screens. With "expanded" the sidebar overlays the whole page on a phone
    # and covers the Analyse button until the user closes it manually.
    initial_sidebar_state="auto",
)


# ---------------------------------------------------------------------------
# Streamlit width-API compatibility
# Streamlit >= 1.49 deprecates use_container_width in favour of width="stretch".
# ---------------------------------------------------------------------------

def _stretch() -> dict[str, Any]:
    try:
        major, minor = (int(part) for part in st.__version__.split(".")[:2])
    except (ValueError, AttributeError):  # pragma: no cover
        return {"use_container_width": True}
    if (major, minor) >= (1, 49):
        return {"width": "stretch"}
    return {"use_container_width": True}


STRETCH = _stretch()


# ===========================================================================
# DESIGN TOKENS
# ===========================================================================

THEMES: dict[str, dict[str, str]] = {
    "dark": {
        "bg_grad_a": "#0B1220",
        "bg_grad_b": "#101B2E",
        "surface": "#131F33",
        "surface_2": "#18273E",
        "border": "#2C3F58",
        "border_strong": "#3E5573",
        "text": "#E8EDF5",
        "text_muted": "#93A4BC",
        "text_faint": "#8593A8",   # 5.30:1 on surface - WCAG AA
        "accent": "#4EA1FF",
        "accent_soft": "rgba(78,161,255,.14)",
        "success": "#35C48D",
        "success_soft": "rgba(53,196,141,.14)",
        "warning": "#F2B441",
        "warning_soft": "rgba(242,180,65,.14)",
        "danger": "#F26B6B",
        "danger_soft": "rgba(242,107,107,.14)",
        "shadow": "0 8px 24px rgba(0,0,0,.35)",
        "shadow_hover": "0 14px 32px rgba(0,0,0,.45)",
        "grid": "#2C3F58",
    },
    "light": {
        "bg_grad_a": "#F7F9FC",
        "bg_grad_b": "#EEF2F8",
        "surface": "#FFFFFF",
        "surface_2": "#F8FAFD",
        "border": "#CBD5E1",
        "border_strong": "#94A3B8",
        "text": "#0F1E33",
        "text_muted": "#54657D",
        "text_faint": "#5B6B80",   # 5.44:1 on white - WCAG AA
        "accent": "#0A6ED1",  # SAP Fiori blue
        "accent_soft": "rgba(10,110,209,.13)",
        "success": "#107E3E",
        "success_soft": "rgba(16,126,62,.12)",
        "warning": "#9A5200",      # 5.86:1 on white
        "warning_soft": "rgba(154,82,0,.16)",
        "danger": "#BB0000",
        "danger_soft": "rgba(187,0,0,.10)",
        "shadow": "0 2px 10px rgba(15,30,51,.07)",
        "shadow_hover": "0 10px 24px rgba(15,30,51,.13)",
        "grid": "#CBD5E1",
    },
}


def build_css(t: dict[str, str]) -> str:
    """Return the full stylesheet for the active theme."""
    return f"""
<style>
:root {{
  --surface:{t['surface']};
  --surface-2:{t['surface_2']};
  --border:{t['border']};
  --border-strong:{t['border_strong']};
  --text:{t['text']};
  --muted:{t['text_muted']};
  --faint:{t['text_faint']};
  --accent:{t['accent']};
  --accent-soft:{t['accent_soft']};
  --success:{t['success']};
  --success-soft:{t['success_soft']};
  --warning:{t['warning']};
  --warning-soft:{t['warning_soft']};
  --danger:{t['danger']};
  --danger-soft:{t['danger_soft']};
  --shadow:{t['shadow']};
  --shadow-hover:{t['shadow_hover']};
  --r-sm:8px; --r-md:12px; --r-lg:16px;
  --sp-1:6px; --sp-2:12px; --sp-3:18px; --sp-4:26px; --sp-5:40px;
}}

/* ---------- app shell ---------- */
.stApp {{
  background: linear-gradient(180deg,{t['bg_grad_a']} 0%,{t['bg_grad_b']} 100%);
  color: var(--text);
}}
.block-container {{
  max-width: 1320px;
  padding-top: 1.4rem;
  padding-bottom: 3rem;
}}
section[data-testid="stSidebar"] > div {{
  background: var(--surface);
  border-right: 1px solid var(--border);
}}
section[data-testid="stSidebar"] * {{ color: var(--text); }}

/* Streamlit's own top bar / toolbar must not stay light in dark mode */
header[data-testid="stHeader"],
div[data-testid="stHeader"],
div[data-testid="stAppToolbar"] {{
  background: transparent !important;
  box-shadow: none !important;
}}
div[data-testid="stToolbarActions"] * {{ color: var(--muted) !important; }}

/* expander + json blocks follow the theme */
details, div[data-testid="stExpander"] > details {{
  background: var(--surface) !important;
  border: 1px solid var(--border) !important;
  border-radius: var(--r-md) !important;
}}
div[data-testid="stJson"] {{
  background: var(--surface) !important;
  border: 1px solid var(--border) !important;
  border-radius: var(--r-md) !important;
  padding: 10px !important;
}}

h1,h2,h3,h4,h5,h6 {{ color: var(--text); letter-spacing:-.01em; }}
p, li, label, span, div {{ color: var(--text); }}
a {{ color: var(--accent); }}
hr {{ border-color: var(--border); }}

/* ---------- inputs ---------- */
textarea, .stTextArea textarea {{
  background: var(--surface) !important;
  color: var(--text) !important;
  border: 1px solid var(--border) !important;
  border-radius: var(--r-md) !important;
  font-size: 15px !important;
  line-height: 1.6 !important;
}}
.stTextArea textarea:focus {{
  border-color: var(--accent) !important;
  box-shadow: 0 0 0 3px var(--accent-soft) !important;
}}
.stTextArea textarea::placeholder {{ color: var(--faint) !important; }}

/* ---------- buttons ----------
   Streamlit ships its own button styles with high specificity, so the
   secondary/primary base-button test-ids are targeted explicitly. */
.stButton > button,
.stDownloadButton > button,
.stFormSubmitButton > button,
button[data-testid="stBaseButton-secondary"],
button[data-testid="stBaseButton-secondaryFormSubmit"],
button[data-testid="stBaseButton-primary"],
button[data-testid="stBaseButton-primaryFormSubmit"] {{
  width: 100%;
  border-radius: var(--r-md) !important;
  border: 1px solid var(--border-strong) !important;
  background: var(--surface) !important;
  color: var(--text) !important;
  font-weight: 600 !important;
  padding: .62rem 1rem;
  transition: .18s ease;
}}
.stButton > button:hover,
.stDownloadButton > button:hover,
button[data-testid="stBaseButton-secondary"]:hover {{
  border-color: var(--accent) !important;
  color: var(--accent) !important;
  background: var(--surface-2) !important;
  transform: translateY(-1px);
}}
.stFormSubmitButton > button,
button[data-testid="stBaseButton-secondaryFormSubmit"],
button[data-testid="stBaseButton-primaryFormSubmit"] {{
  background: var(--accent) !important;
  border-color: var(--accent) !important;
  color: #FFFFFF !important;
  height: 48px;
  font-size: 16px !important;
}}
.stFormSubmitButton > button:hover,
button[data-testid="stBaseButton-secondaryFormSubmit"]:hover,
button[data-testid="stBaseButton-primaryFormSubmit"]:hover {{
  background: var(--accent) !important;
  color: #FFFFFF !important;
  filter: brightness(1.1);
  box-shadow: var(--shadow-hover);
  transform: translateY(-1px);
}}
.stButton > button p,
.stDownloadButton > button p,
.stFormSubmitButton > button p {{ color: inherit !important; }}

/* Streamlit signals focus by changing border-color, which the rules above pin
   with !important — leaving keyboard users no visible focus at all
   (WCAG 2.4.7). Restore an explicit ring. */
.stButton > button:focus-visible,
.stDownloadButton > button:focus-visible,
.stFormSubmitButton > button:focus-visible,
button[data-testid^="stBaseButton"]:focus-visible,
.stTabs [role="tab"]:focus-visible,
[data-testid="stSidebar"] [role="radio"]:focus-visible {{
  /* box-shadow, not outline: Streamlit's stylesheet neutralises outline on
     its buttons, and box-shadow is the mechanism its own focus styling uses,
     so this survives the cascade. Outline is kept as a fallback for forced-
     colours / high-contrast modes, where box-shadow is not rendered. */
  box-shadow: 0 0 0 3px var(--accent) !important;
  outline: 3px solid transparent !important;
  outline-offset: 2px !important;
  border-color: var(--accent) !important;
}}

/* ---------- tabs ---------- */
.stTabs [data-baseweb="tab-list"] {{
  gap: 4px;
  border-bottom: 1px solid var(--border);
}}
.stTabs [data-baseweb="tab"] {{
  height: 44px;
  padding: 0 18px;
  border-radius: var(--r-sm) var(--r-sm) 0 0;
  color: var(--muted);
  font-weight: 600;
}}
.stTabs [aria-selected="true"] {{
  color: var(--accent) !important;
  background: var(--accent-soft);
}}
/* selected-tab underline: Streamlit's default is red, retint to the accent */
.stTabs .react-aria-SelectionIndicator,
[role="tablist"] .react-aria-SelectionIndicator {{
  background-color: var(--accent) !important;
}}

/* ---------- generic surface ---------- */
.card {{
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--r-lg);
  padding: var(--sp-3);
  box-shadow: var(--shadow);
  transition: .2s ease;
  height: 100%;
}}
.card:hover {{
  border-color: var(--accent);
  box-shadow: var(--shadow-hover);
  transform: translateY(-2px);
}}

/* ---------- hero ---------- */
.hero {{
  background: var(--surface);
  border: 1px solid var(--border);
  border-left: 4px solid var(--accent);
  border-radius: var(--r-lg);
  padding: 24px 28px;
  box-shadow: var(--shadow);
  margin-bottom: var(--sp-4);
}}
.hero h1 {{ font-size: 27px; margin: 0 0 6px 0; font-weight: 700; }}
.hero p {{ color: var(--muted); margin: 0; font-size: 15px; max-width: 780px; }}
.hero-tags {{ margin-top: 16px; display: flex; flex-wrap: wrap; gap: 7px; }}
.tag {{
  font-size: 11.5px; font-weight: 600; letter-spacing: .04em;
  text-transform: uppercase;
  padding: 5px 11px; border-radius: 999px;
  background: var(--accent-soft); color: var(--accent);
  border: 1px solid var(--border);
}}

/* ---------- stat tiles ---------- */
.stat {{
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--r-lg);
  padding: 16px 18px;
  box-shadow: var(--shadow);
  transition: .2s ease;
  height: 100%;
}}
.stat:hover {{ border-color: var(--accent); transform: translateY(-2px); }}
.stat-label {{
  font-size: 11.5px; font-weight: 700; letter-spacing: .07em;
  text-transform: uppercase; color: var(--muted); margin-bottom: 8px;
}}
.stat-value {{
  font-size: 24px; font-weight: 700; color: var(--text);
  line-height: 1.15; word-break: break-word;
}}
.stat-value.sm {{ font-size: 17px; }}
.stat-sub {{ font-size: 12.5px; color: var(--faint); margin-top: 6px; }}

/* ---------- section heading ---------- */
.sec {{
  display: flex; align-items: baseline; gap: 10px;
  margin: var(--sp-4) 0 var(--sp-2) 0;
}}
.sec-title {{ font-size: 18px; font-weight: 700; color: var(--text); }}
.sec-note {{ font-size: 13px; color: var(--faint); }}

/* ---------- list items ---------- */
.item {{
  display: flex; gap: 14px; align-items: flex-start;
  background: var(--surface);
  border: 1px solid var(--border);
  border-left: 3px solid var(--accent);
  border-radius: var(--r-md);
  padding: 14px 16px;
  margin-bottom: 10px;
  transition: .18s ease;
}}
.item:hover {{ background: var(--surface-2); }}
.item.warn {{ border-left-color: var(--warning); }}
.item.ok {{ border-left-color: var(--success); }}
.item-num {{
  flex: 0 0 26px; height: 26px; width: 26px;
  display: flex; align-items: center; justify-content: center;
  border-radius: 50%;
  background: var(--accent-soft); color: var(--accent);
  font-size: 12.5px; font-weight: 700;
}}
.item.warn .item-num {{ background: var(--warning-soft); color: var(--warning); }}
.item.ok .item-num {{ background: var(--success-soft); color: var(--success); }}
.item-body {{
  font-size: 14.5px; line-height: 1.65; color: var(--text);
  flex: 1 1 auto; min-width: 0;
}}
/* the source chip sits in its own right-hand gutter rather than inline, so a
   finding with a citation is exactly as tall as one without */
.item-src {{
  flex: 0 0 auto;
  align-self: flex-start;
  margin-left: 10px;
  padding: 3px 9px;
  border-radius: 999px;
  background: var(--accent-soft);
  color: var(--accent);
  font-size: 10.5px; font-weight: 700; letter-spacing: .04em;
  white-space: nowrap;
}}
.item-src.none {{ background: transparent; color: var(--faint); }}

/* ---------- meter ---------- */
.meter-track {{
  height: 9px; width: 100%;
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-radius: 999px; overflow: hidden;
}}
.meter-fill {{ height: 100%; border-radius: 999px; }}
.meter-row {{
  display: flex; justify-content: space-between;
  font-size: 12.5px; color: var(--muted); margin-top: 6px;
}}


/* ---------- table ---------- */
table.mdg {{
  width: 100%; border-collapse: separate; border-spacing: 0;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--r-md); overflow: hidden;
  font-size: 13.5px;
}}
table.mdg th {{
  text-align: left; padding: 11px 14px;
  background: var(--surface-2); color: var(--muted);
  font-size: 11.5px; font-weight: 700;
  letter-spacing: .06em; text-transform: uppercase;
  border-bottom: 1px solid var(--border);
}}
table.mdg td {{
  padding: 11px 14px; color: var(--text);
  border-bottom: 1px solid var(--border);
  vertical-align: top;
}}
table.mdg tr:last-child td {{ border-bottom: none; }}
table.mdg tr:hover td {{ background: var(--surface-2); }}
table.mdg td.k {{ color: var(--muted); font-weight: 600; white-space: nowrap; }}

/* ---------- fluid tile grid ----------
   Used instead of st.columns for every row of equal tiles. auto-fit +
   minmax means the column count follows the available width at ANY
   resolution, with no breakpoints, and every cell is the same height.
   st.columns cannot do either: its gap is fixed, its children do not
   equalise, and a wrapped flex row lets the last row stretch. */
.tile-grid {{
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
  gap: 14px;
  margin: 4px 0 6px 0;
}}
.tile {{
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--r-lg);
  padding: 15px 17px;
  box-shadow: var(--shadow);
  transition: border-color .18s ease, transform .18s ease;
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}}
.tile:hover {{ border-color: var(--accent); transform: translateY(-2px); }}
.tile-grid > .tile:last-child {{ grid-column: auto / -1; }}
.tile-label {{
  font-size: 11px; font-weight: 700; letter-spacing: .07em;
  text-transform: uppercase; color: var(--muted);
}}
.tile-value {{
  font-size: 16.5px; font-weight: 700; color: var(--text);
  line-height: 1.35; overflow-wrap: anywhere;
}}
.tile-value.lg {{ font-size: 22px; }}
.tile-sub {{ font-size: 12px; color: var(--faint); }}

/* ---------- pipeline stepper ---------- */
.steps {{
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 12px;
  margin-top: 4px;
}}
.step {{
  position: relative;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--r-lg);
  padding: 16px 16px 14px 16px;
  box-shadow: var(--shadow);
  min-width: 0;
  transition: border-color .18s ease, transform .18s ease;
}}
.step:hover {{ border-color: var(--accent); transform: translateY(-2px); }}
.step-top {{ display: flex; align-items: center; gap: 10px; margin-bottom: 10px; }}
.step-icon {{
  width: 34px; height: 34px; flex: 0 0 34px;
  display: flex; align-items: center; justify-content: center;
  border-radius: 10px;
  background: var(--accent-soft);
  color: var(--accent);
}}
.step-icon svg {{ width: 18px; height: 18px; stroke: currentColor; fill: none;
  stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; }}
.step-no {{
  margin-left: auto;
  font-size: 10.5px; font-weight: 700; letter-spacing: .1em;
  color: var(--faint);
}}
.step-name {{ font-size: 14px; font-weight: 650; color: var(--text); line-height: 1.3; }}
.step-meta {{ font-size: 12px; color: var(--muted); margin-top: 3px; overflow-wrap: anywhere; }}

/* ---------- Streamlit tooltip: unstyled it renders light-on-light ---------- */
[data-testid="stTooltipContent"],
div[data-baseweb="tooltip"] > div,
div[data-baseweb="popover"] div[role="tooltip"] {{
  background: var(--surface-2) !important;
  color: var(--text) !important;
  border: 1px solid var(--border-strong) !important;
  border-radius: var(--r-sm) !important;
  box-shadow: var(--shadow-hover) !important;
  font-size: 12.5px !important;
  max-width: 320px !important;
}}
[data-testid="stTooltipContent"] * {{ color: var(--text) !important; }}

/* ---------- reflowing key/value grid ----------
   Replaces the 4-column tables that squeezed values such as
   "all-MiniLM-L6-v2" over three lines once the card narrowed. auto-fit means
   the number of columns follows the available width with no breakpoints. */
.kv-grid {{
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  gap: 1px;
  background: var(--border);
  border: 1px solid var(--border);
  border-radius: var(--r-md);
  overflow: hidden;
  margin-top: 10px;
}}
.kv-cell {{
  background: var(--surface);
  padding: 11px 14px;
  min-width: 0;
}}
/* With six items in a four-track grid the last row left two empty cells and
   a large hole in the bottom-right. Stretching the final cell across whatever
   tracks remain fills the row at any column count. */
.kv-cell:last-child {{ grid-column: auto / -1; }}
.kv-key {{
  font-size: 10.5px; font-weight: 700; letter-spacing: .06em;
  text-transform: uppercase; color: var(--muted); margin-bottom: 4px;
}}
.kv-val {{
  font-size: 13.5px; color: var(--text); line-height: 1.45;
  overflow-wrap: anywhere;
}}

/* ---------- badges & banners ---------- */
.badge {{
  display: inline-block; padding: 3px 10px; border-radius: 999px;
  font-size: 11.5px; font-weight: 700; letter-spacing: .03em;
  white-space: nowrap;
}}
.badge.ok {{ background: var(--success-soft); color: var(--success); }}
.badge.warn {{ background: var(--warning-soft); color: var(--warning); }}
.badge.bad {{ background: var(--danger-soft); color: var(--danger); }}
.badge.info {{ background: var(--accent-soft); color: var(--accent); }}

.banner {{
  border-radius: var(--r-md); padding: 15px 18px;
  border: 1px solid var(--border); border-left-width: 4px;
  font-size: 14px; margin-bottom: var(--sp-2);
}}
.banner.ok {{ background: var(--success-soft); border-left-color: var(--success); }}
.banner.warn {{ background: var(--warning-soft); border-left-color: var(--warning); }}
.banner.bad {{ background: var(--danger-soft); border-left-color: var(--danger); }}
.banner.info {{ background: var(--accent-soft); border-left-color: var(--accent); }}
/* only the leading title is a block — a <b> used for emphasis mid-sentence
   must stay inline, or it breaks the paragraph across three lines */
.banner > b:first-child {{ display: block; margin-bottom: 4px; font-size: 15px; }}

/* ---------- sidebar status ---------- */
.srow {{
  display: flex; align-items: center; gap: 9px;
  padding: 8px 0; font-size: 13.5px; color: var(--text);
  border-bottom: 1px solid var(--border);
}}
.srow:last-child {{ border-bottom: none; }}
.dot {{ height: 8px; width: 8px; border-radius: 50%; flex: 0 0 8px; }}
.dot.on {{ background: var(--success); box-shadow: 0 0 0 3px var(--success-soft); }}
.dot.off {{ background: var(--danger); box-shadow: 0 0 0 3px var(--danger-soft); }}
.dot.idle {{ background: var(--faint); }}

.foot {{
  margin-top: var(--sp-5); padding-top: var(--sp-3);
  border-top: 1px solid var(--border);
  font-size: 12.5px; color: var(--faint); text-align: center;
}}

/* ---------- form note ---------- */
.form-note {{
  font-size: 12.5px;
  color: var(--faint);
  padding-top: 12px;
  line-height: 1.5;
}}

/* ---------- provenance note ---------- */
.prov {{
  font-size: 12px;
  color: var(--faint);
  margin: -4px 0 10px 0;
}}

/* Hide Streamlit chrome. The header backdrop is transparent (above), so
   anything left in it composites directly over the page content on scroll —
   the Deploy button printed across the KPI tiles in every scrolled
   screenshot. display:none, not visibility:hidden, so nothing reserves
   space. */
[data-testid="stAppDeployButton"],
[data-testid="stMainMenu"],
#MainMenu,
footer {{ display: none !important; }}

/* =======================================================================
   RESPONSIVE LAYOUT

   Streamlit's st.columns() renders a flex row that does not wrap, so on a
   narrow screen five KPI tiles are squeezed to unreadable slivers. These
   rules let the horizontal blocks wrap into a grid and scale type down at
   each breakpoint. Verified at 1600, 1280, 1024, 768 and 390 px.
   ======================================================================= */

/* laptops and small desktops */
@media (max-width: 1400px) {{
  .block-container {{ max-width: 100%; padding-left: 2.2rem; padding-right: 2.2rem; }}
  .hero h1 {{ font-size: 24px; }}
  .stat-value {{ font-size: 22px; }}
}}

/* -----------------------------------------------------------------------
   RESPONSIVE BEHAVIOUR

   Tile rows (KPIs, operational context, the pipeline, key/value grids) are
   real CSS grids built with auto-fit + minmax, so their column count follows
   the available width continuously — no breakpoints, correct at any
   resolution, and every cell shares a height.

   Only the rows that must stay Streamlit columns are handled here: they are
   allowed to wrap, and each child is given a sensible minimum so two panels
   never squeeze into unreadable slivers.
   ----------------------------------------------------------------------- */

/* Do NOT override the gap on a Streamlit column row. Streamlit sizes its
   columns as percentages that already account for its own gap, so changing
   the gap pushes the row past 100% and the last column wraps for no reason —
   that is what split the four example chips 3 + 1 and dropped the Analyse
   button onto its own line at full desktop width. */
div[data-testid="stHorizontalBlock"] {{
  align-items: stretch !important;
}}

/* The example chips are a genuine tile row, so they get a real grid. */
.chips-row + div div[data-testid="stHorizontalBlock"],
div[data-testid="stVerticalBlock"]:has(> div > .stElementContainer .chips-row)
  div[data-testid="stHorizontalBlock"] {{
  display: grid !important;
  grid-template-columns: repeat(auto-fit, minmax(230px, 1fr));
  gap: 12px !important;
}}
.chips-row + div div[data-testid="stColumn"],
div[data-testid="stVerticalBlock"]:has(> div > .stElementContainer .chips-row)
  div[data-testid="stColumn"] {{
  width: auto !important;
  min-width: 0 !important;
  flex: none !important;
}}

@media (max-width: 1400px) {{
  .block-container {{ max-width: 100%; padding-left: 2rem; padding-right: 2rem; }}
  .hero h1 {{ font-size: 24px; }}
}}

@media (max-width: 900px) {{
  .block-container {{ padding-left: 1.1rem; padding-right: 1.1rem; }}

  /* below this width two side-by-side panels stop being readable */
  div[data-testid="stHorizontalBlock"] {{ flex-wrap: wrap !important; }}
  div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] {{
    min-width: min(100%, 320px);
  }}
  .hero {{ padding: 20px; }}
  .hero h1 {{ font-size: 21px; }}
  .hero p {{ font-size: 14px; }}
  .sec-title {{ font-size: 16.5px; }}
  .tile-value {{ font-size: 15.5px; }}
  .tile-value.lg {{ font-size: 20px; }}
  table.mdg {{ font-size: 12.5px; }}
  table.mdg th, table.mdg td {{ padding: 9px 10px; }}
  .stTabs [data-baseweb="tab"] {{ padding: 0 12px; font-size: 13.5px; }}
}}

@media (max-width: 640px) {{
  .block-container {{ padding-left: .8rem; padding-right: .8rem; padding-top: .8rem; }}
  div[data-testid="stHorizontalBlock"] {{ flex-direction: column !important; }}
  div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] {{
    width: 100% !important;
    min-width: 100% !important;
  }}
  .tile-grid, .steps {{ grid-template-columns: minmax(0, 1fr); gap: 12px; }}
  .kv-grid {{ grid-template-columns: minmax(0, 1fr); }}
  .hero {{ padding: 16px; border-left-width: 3px; }}
  .hero h1 {{ font-size: 18.5px; line-height: 1.3; }}
  .hero p {{ font-size: 13.5px; }}
  .tag {{ font-size: 10px; padding: 4px 8px; }}
  .sec {{ flex-direction: column; gap: 2px; margin-top: var(--sp-3); }}
  .item {{ padding: 12px; gap: 10px; }}
  .item-body {{ font-size: 13.5px; }}
  .form-note {{ padding-top: 0; padding-bottom: 12px; }}
  table.mdg {{ display: block; overflow-x: auto; white-space: nowrap; }}
  .stTabs [data-baseweb="tab-list"] {{ overflow-x: auto; }}
  .stTabs [data-baseweb="tab"] {{ padding: 0 10px; font-size: 13px; height: 40px; }}
}}

/* respect the user's motion preference */
@media (prefers-reduced-motion: reduce) {{
  * {{ transition: none !important; animation: none !important; }}
  .card:hover, .stat:hover, .stButton > button:hover {{ transform: none !important; }}
}}

/* =======================================================================
   PRINT / SAVE AS PDF

   The dashboard may be running in the dark theme, but paper is white. It is
   not enough to whiten the page background: the card surfaces and the text
   colour both come from the theme tokens, so a partial override leaves dark
   cards and near-white headings on a white sheet — every section title
   invisible. The whole token set is therefore restated here in ink-on-paper
   values, and printing is forced into the single-column layout so nothing is
   split awkwardly across a page break.
   ======================================================================= */

@media print {{
  :root {{
    --surface: #FFFFFF;
    --surface-2: #F4F7FB;
    --border: #B9C4D2;
    --border-strong: #8D9CB0;
    --text: #10203A;
    --muted: #3F4E64;
    --faint: #5A6A80;
    --accent: #0A5BB0;
    --accent-soft: #E8F0FA;
    --success: #0B6B34;
    --success-soft: #E7F1EB;
    --warning: #8A4A00;
    --warning-soft: #F6EFE6;
    --danger: #A80000;
    --danger-soft: #F8E9E9;
    --shadow: none;
    --shadow-hover: none;
  }}

  /* print backgrounds and badge fills, not just text */
  * {{
    -webkit-print-color-adjust: exact !important;
    print-color-adjust: exact !important;
  }}

  .stApp {{ background: #FFFFFF !important; }}
  .block-container {{
    max-width: 100% !important;
    padding: 0 !important;
  }}

  /* chrome and controls carry no information on paper */
  section[data-testid="stSidebar"],
  header[data-testid="stHeader"],
  [data-testid="stAppDeployButton"],
  [data-testid="stMainMenu"],
  .stButton,
  .stDownloadButton,
  .stFormSubmitButton,
  .form-note {{
    display: none !important;
  }}

  h1, h2, h3, h4, h5, h6,
  p, li, span, div, td, th,
  .sec-title, .stat-value, .item-body {{
    color: var(--text) !important;
  }}
  .sec-note, .stat-label, .stat-sub, .prov, .foot, .pipe-idx {{
    color: var(--muted) !important;
  }}

  .card, .stat, .tile, .step, .item, .hero, table.mdg, .banner,
  .kv-grid, .kv-cell {{
    background: #FFFFFF !important;
    box-shadow: none !important;
    border: 1px solid var(--border) !important;
  }}
  .hero {{ border-left: 3px solid var(--accent) !important; }}
  .item {{ border-left: 3px solid var(--accent) !important; }}
  .item.warn {{ border-left-color: var(--warning) !important; }}
  .item.ok {{ border-left-color: var(--success) !important; }}
  .banner.ok {{ border-left: 3px solid var(--success) !important; }}
  .banner.warn {{ border-left: 3px solid var(--warning) !important; }}
  .banner.bad {{ border-left: 3px solid var(--danger) !important; }}
  .banner.info {{ border-left: 3px solid var(--accent) !important; }}
  table.mdg th {{ background: var(--surface-2) !important; }}

  /* Tile rows (4+ columns) become a two-track grid so the cells align.
     Two- and three-column rows are deliberately left as flex: forcing them
     to equal tracks squeezes st.columns([1, 2]) to 50/50 and the run-metadata
     table then wraps "all-MiniLM-L6-v2" over three lines. */
  div[data-testid="stHorizontalBlock"]:has(
    > div[data-testid="stColumn"]:nth-child(4)
  ) {{
    display: grid !important;
    grid-template-columns: repeat(2, minmax(0, 1fr)) !important;
    gap: 10px !important;
  }}
  div[data-testid="stHorizontalBlock"]:has(
    > div[data-testid="stColumn"]:nth-child(4)
  ) > div[data-testid="stColumn"] {{
    width: auto !important;
    min-width: 0 !important;
    flex: none !important;
  }}
  div[data-testid="stHorizontalBlock"] {{ gap: 12px !important; }}

  /* interactive-only blocks leave empty boxes on paper */
  div[data-testid="stHorizontalBlock"]:has(.stDownloadButton),
  div[data-testid="stExpander"],
  .no-print {{
    display: none !important;
  }}

  table.mdg {{ font-size: 8.5px !important; }}
  table.mdg th, table.mdg td {{ padding: 6px 8px !important; }}
  .steps {{ grid-template-columns: repeat(3, minmax(0, 1fr)) !important; }}
  .tile-grid {{ grid-template-columns: repeat(3, minmax(0, 1fr)) !important; }}
  .step-icon {{ background: var(--accent-soft) !important; }}

  /* never split a card, a finding or a table row across pages */
  .card, .stat, .tile, .step, .item, .banner, table.mdg tr, .kv-cell {{
    break-inside: avoid !important;
    page-break-inside: avoid !important;
  }}
  .sec {{
    break-after: avoid !important;
    page-break-after: avoid !important;
  }}

  a[href]:after {{ content: "" !important; }}
}}

</style>
"""


# ===========================================================================
# HELPERS
# ===========================================================================


def esc(value: Any, fallback: str = "—") -> str:
    """HTML-escape any value, with a placeholder for empty/None."""
    if value is None:
        return fallback
    text = str(value).strip()
    if not text:
        return fallback
    return html.escape(text).replace("\n", "<br>")


def as_list(value: Any) -> list[str]:
    """Normalise a field that may be a list, a string, a nested list or None.

    Defence in depth: the API normalises its own output (see
    app/services/response_normalizer.py), but the dashboard must never render
    a raw "[]" or "None" if it is pointed at an older backend. Anything that
    reduces to a placeholder is dropped.
    """
    if value is None:
        return []

    placeholders = {
        "",
        "-",
        "n/a",
        "na",
        "none",
        "null",
        "nil",
        "nan",
        "[]",
        "{}",
        "unknown",
        "not applicable",
        "not available",
    }

    def walk(item: Any, depth: int = 0):
        if item is None or depth > 5:
            return
        if isinstance(item, dict):
            for key in ("text", "value", "description", "step", "cause", "action"):
                if key in item:
                    yield from walk(item[key], depth + 1)
                    return
            for nested in item.values():
                yield from walk(nested, depth + 1)
            return
        if isinstance(item, (list, tuple, set)):
            for nested in item:
                yield from walk(nested, depth + 1)
            return
        yield item

    cleaned: list[str] = []
    seen: set[str] = set()

    for candidate in walk(value):
        text = " ".join(str(candidate).split()).strip()
        if not text or text.lower().rstrip(".") in placeholders or len(text) < 2:
            continue
        if not any(character.isalnum() for character in text):
            continue
        key = text.lower().rstrip(".")
        if key in seen:
            continue
        seen.add(key)
        cleaned.append(text)

    return cleaned


SOURCE_RE = re.compile(r"\s*\(\s*EVIDENCE\s*(\d{1,2})\s*\)\s*", re.IGNORECASE)


def split_source(text: str) -> tuple[str, str]:
    """Separate a trailing '(EVIDENCE 2)' marker from the statement itself.

    The chip label matches the [E2] references used in the exported PDF and
    the numbering of the Source incidents tab, so a reader can follow one
    statement across all three views.
    """
    matches = list(SOURCE_RE.finditer(text))
    if not matches:
        return text.strip(), ""
    last = matches[-1]
    statement = (text[: last.start()] + " " + text[last.end():]).strip()
    return " ".join(statement.split()), f"E{int(last.group(1))}"


def to_pct(value: Any, default: float = 0.0) -> float:
    """Coerce '87%', '87', 87, 0.87 -> float in 0..100."""
    if value is None:
        return default
    if isinstance(value, str):
        value = value.replace("%", "").strip()
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    if 0.0 < number <= 1.0:
        number *= 100.0
    return max(0.0, min(number, 100.0))


def pct_text(value: float, decimals: int = 1) -> str:
    """The single percentage formatter. Used everywhere so the same number
    never appears as 60.7%, 60.73% and 61% on one screen."""
    return f"{float(value):.{decimals}f}%"


def seconds_text(value: Any) -> str:
    """The single duration formatter."""
    try:
        return f"{float(value):.2f} s"
    except (TypeError, ValueError):
        return "—"


def confidence_colour(pct: float, t: dict[str, str]) -> str:
    if pct >= 80:
        return t["success"]
    if pct >= 65:
        return t["accent"]
    if pct >= 50:
        return t["warning"]
    return t["danger"]


def confidence_tier(pct: float) -> tuple[str, str]:
    """Return (label, css_class) for a similarity/confidence percentage."""
    if pct >= 80:
        return "Strong match", "ok"
    if pct >= 65:
        return "Moderate match", "info"
    if pct >= 50:
        return "Weak match", "warn"
    return "Low match", "bad"


def md(markup: str) -> None:
    st.markdown(markup, unsafe_allow_html=True)


def section(title: str, note: str = "", print_hide: bool = False) -> None:
    """Render a section heading.

    print_hide marks headings whose content is interactive-only (download
    buttons, expanders) so they do not print as an empty labelled box.
    """
    classes = "sec no-print" if print_hide else "sec"
    md(
        f'<div class="{classes}"><span class="sec-title">{esc(title)}</span>'
        f'<span class="sec-note">{esc(note, "")}</span></div>'
    )


def stat_tile(label: str, value: Any, sub: str = "", small: bool = False) -> None:
    size = " sm" if small else ""
    sub_html = f'<div class="stat-sub">{esc(sub, "")}</div>' if sub else ""
    md(
        f'<div class="stat"><div class="stat-label">{esc(label)}</div>'
        f'<div class="stat-value{size}">{esc(value)}</div>{sub_html}</div>'
    )


def item_list(
    entries: list[str],
    variant: str = "",
    empty_note: str = "The knowledge base returned no entries for this section.",
) -> None:
    """Render a numbered list of findings, pulling out evidence markers."""
    if not entries:
        md(f'<div class="banner info">{esc(empty_note)}</div>')
        return

    rows = []
    for index, entry in enumerate(entries, start=1):
        statement, source = split_source(entry)
        tag = (
            f'<span class="item-src">{esc(source)}</span>'
            if source
            else '<span class="item-src none">—</span>'
        )
        rows.append(
            f'<div class="item {variant}"><div class="item-num">{index}</div>'
            f'<div class="item-body">{esc(statement)}</div>{tag}</div>'
        )
    md("".join(rows))


# Inline SVG so the stepper needs no image assets and inherits the theme
# colour through currentColor.
STEP_ICONS = {
    "intake": '<path d="M3 7l9 6 9-6"/><rect x="3" y="5" width="18" height="14" rx="2"/>',
    "embedding": '<circle cx="6" cy="6" r="1.6"/><circle cx="12" cy="6" r="1.6"/>'
                 '<circle cx="18" cy="6" r="1.6"/><circle cx="6" cy="12" r="1.6"/>'
                 '<circle cx="12" cy="12" r="1.6"/><circle cx="18" cy="12" r="1.6"/>'
                 '<circle cx="6" cy="18" r="1.6"/><circle cx="12" cy="18" r="1.6"/>'
                 '<circle cx="18" cy="18" r="1.6"/>',
    "search": '<circle cx="11" cy="11" r="6"/><path d="M20 20l-4.3-4.3"/>',
    "records": '<rect x="3" y="4" width="18" height="5" rx="1.5"/>'
               '<rect x="3" y="11" width="18" height="5" rx="1.5"/>'
               '<path d="M6 19h12"/>',
    "llm": '<rect x="7" y="7" width="10" height="10" rx="2"/>'
           '<path d="M12 3v4M12 17v4M3 12h4M17 12h4M5.6 5.6l2.8 2.8M15.6 15.6l2.8 2.8'
           'M18.4 5.6l-2.8 2.8M8.4 15.6l-2.8 2.8"/>',
    "result": '<path d="M20 6L9 17l-5-5"/>',
}


def step_icon(name: str) -> str:
    return f'<svg viewBox="0 0 24 24" aria-hidden="true">{STEP_ICONS[name]}</svg>'


def tile_grid(
    tiles: list[tuple[str, Any]],
    sub_notes: dict[str, str] | None = None,
    large: bool = False,
) -> None:
    """Render equal tiles in a grid that reflows at any width.

    Replaces st.columns for tile rows: columns cannot equalise cell heights,
    their gap is not controllable, and a wrapped row lets the last cells
    stretch out of alignment with the row above.
    """
    sub_notes = sub_notes or {}
    size = " lg" if large else ""
    cells = []
    for label, value in tiles:
        note = sub_notes.get(label, "")
        note_html = f'<div class="tile-sub">{esc(note, "")}</div>' if note else ""
        cells.append(
            f'<div class="tile"><div class="tile-label">{esc(label)}</div>'
            f'<div class="tile-value{size}">{esc(value)}</div>{note_html}</div>'
        )
    md(f'<div class="tile-grid">{"".join(cells)}</div>')


def kv_grid_html(pairs: list[tuple[str, Any]]) -> str:
    """Return label/value pairs as a grid that reflows to the available width.

    Returns markup rather than rendering, so it can be embedded inside a card
    in a single st.markdown call. Streamlit wraps each call in its own
    container, so an opening tag in one call and its closing tag in another
    never wrap what sits between them.
    """
    cells = "".join(
        f'<div class="kv-cell"><div class="kv-key">{esc(key)}</div>'
        f'<div class="kv-val">{esc(value)}</div></div>'
        for key, value in pairs
    )
    return f'<div class="kv-grid">{cells}</div>'


def kv_grid(pairs: list[tuple[str, Any]]) -> None:
    md(kv_grid_html(pairs))


def kv_table(pairs: list[tuple[str, Any]]) -> None:
    rows = "".join(
        f'<tr><td class="k">{esc(k)}</td><td>{esc(v)}</td></tr>' for k, v in pairs
    )
    md(f'<table class="mdg">{rows}</table>')


def banner(kind: str, title: str, body: str = "") -> None:
    body_html = f"<span>{esc(body, '')}</span>" if body else ""
    md(f'<div class="banner {kind}"><b>{esc(title)}</b>{body_html}</div>')


# ===========================================================================
# SESSION STATE + THEME
# ===========================================================================

st.session_state.setdefault("theme", "dark")
st.session_state.setdefault("result", None)
st.session_state.setdefault("submitted_ticket", "")
st.session_state.setdefault("api_error", None)
st.session_state.setdefault("ticket_text", "")
st.session_state.setdefault("history", [])

THEME = THEMES[st.session_state["theme"]]
md(build_css(THEME))


@st.cache_data(ttl=20, show_spinner=False)
def check_api() -> bool:
    try:
        return requests.get(HEALTH_URL, timeout=3).status_code == 200
    except requests.RequestException:
        return False


@st.cache_data(show_spinner=False, max_entries=8)
def build_pdf(result_json: str, ticket: str) -> bytes:
    """Render the PDF once per analysis and cache the bytes.

    st.tabs executes every tab body on every rerun, so an uncached call here
    re-ran reportlab each time the user switched theme, opened a tab or
    clicked an example — a visible stall on every interaction. Keyed on the
    serialised result so a new analysis produces a new document.
    """
    payload = json.loads(result_json)
    path = report_generator.generate_pdf(
        recommendation=payload.get("recommendation") or {},
        ticket=ticket,
        similar_incidents=payload.get("similar_incidents") or [],
        response_time=payload.get("response_time", 0),
    )
    with open(path, "rb") as handle:
        return handle.read()


def call_api(ticket: str) -> None:
    """Call the backend and persist the outcome in session state."""
    st.session_state["api_error"] = None
    st.session_state["result"] = None
    try:
        response = requests.post(
            API_URL, json={"ticket": ticket}, timeout=REQUEST_TIMEOUT
        )
        response.raise_for_status()
        st.session_state["result"] = response.json()
        st.session_state["submitted_ticket"] = ticket
        st.session_state["history"].insert(
            0, {"ticket": ticket, "at": time.strftime("%H:%M:%S")}
        )
        del st.session_state["history"][5:]
    except requests.Timeout:
        st.session_state["api_error"] = (
            f"The backend did not respond within {REQUEST_TIMEOUT}s. "
            "The language model may still be loading — try again in a moment."
        )
    except requests.ConnectionError:
        st.session_state["api_error"] = (
            f"Cannot reach the API at {API_BASE}. Start it with "
            "`uvicorn app.api.app:app --reload`."
        )
    except requests.HTTPError as exc:
        st.session_state["api_error"] = f"API returned an error: {exc}"
    except ValueError:
        st.session_state["api_error"] = "The API response was not valid JSON."
    except requests.RequestException as exc:
        # catch-all for the rest of the requests hierarchy (SSLError,
        # ChunkedEncodingError, TooManyRedirects, ...)
        st.session_state["api_error"] = f"Request failed: {type(exc).__name__}: {exc}"


# ===========================================================================
# SIDEBAR
# ===========================================================================

with st.sidebar:
    md(
        '<div style="font-size:19px;font-weight:700;margin-bottom:2px;">'
        "SAP MDG&nbsp;·&nbsp;AI Assistant</div>"
        '<div style="font-size:12.5px;color:var(--muted);">RAG Support Console</div>'
    )
    st.markdown("---")

    st.radio(
        "Appearance",
        options=["dark", "light"],
        format_func=lambda v: "Dark" if v == "dark" else "Light",
        key="theme",
        horizontal=True,
    )

    st.markdown("---")
    md('<div class="stat-label">System status</div>')

    api_ok = check_api()
    has_result = st.session_state.get("result") is not None

    services = [
        ("FastAPI backend", "on" if api_ok else "off", "Online" if api_ok else "Offline"),
        ("FAISS vector index", "on" if api_ok else "idle", "Loaded" if api_ok else "Unknown"),
        ("Embedding model", "on" if api_ok else "idle", "MiniLM-L6-v2" if api_ok else "Unknown"),
        ("LLM (Llama 3.2)", "on" if has_result else "idle", "Responded" if has_result else "Idle"),
        ("PDF export", "on" if HAS_PDF else "off", "Ready" if HAS_PDF else "Unavailable"),
    ]
    md(
        "".join(
            f'<div class="srow"><span class="dot {state}"></span>'
            f'<span style="flex:1;">{esc(name)}</span>'
            f'<span style="color:var(--muted);font-size:12px;">{esc(note)}</span></div>'
            for name, state, note in services
        )
    )

    if not api_ok:
        st.markdown("")
        banner("bad", "Backend unreachable", f"Expected at {API_BASE}")

    st.markdown("---")
    md('<div class="stat-label">Recent tickets</div>')
    if st.session_state["history"]:
        md(
            "".join(
                '<div class="srow"><span style="flex:1;font-size:12.5px;">'
                + esc(
                    entry["ticket"][:44]
                    + ("…" if len(entry["ticket"]) > 44 else "")
                )
                + '</span><span style="color:var(--faint);font-size:11.5px;">'
                + esc(entry["at"])
                + "</span></div>"
                for entry in st.session_state["history"]
            )
        )
    else:
        md('<div style="font-size:12.5px;color:var(--faint);">No analyses yet.</div>')

    st.markdown("---")
    md(
        f'<div style="font-size:12.5px;color:var(--muted);line-height:1.7;">'
        f"<b>Master Thesis 2026</b><br>{esc(PROGRAMME)}<br>{esc(AUTHOR)}<br>"
        f'<span style="color:var(--faint);">Dashboard v3.1</span></div>'
    )


# ===========================================================================
# HEADER
# ===========================================================================

md(
    f"""
<div class="hero">
  <h1>{esc(APP_TITLE)}</h1>
  <p>{esc(APP_SUBTITLE)} — retrieves the closest historical incidents from the
  SAP MDG knowledge base and grounds a large language model on them to produce
  an auditable resolution recommendation.</p>
  <div class="hero-tags">
    <span class="tag">FastAPI</span>
    <span class="tag">Sentence Transformers</span>
    <span class="tag">FAISS</span>
    <span class="tag">Llama 3.2</span>
    <span class="tag">RAG</span>
  </div>
</div>
"""
)


# ===========================================================================
# INPUT
# ===========================================================================

section("Submit a support ticket", "Describe the incident in the requester's own words")

with st.form("ticket_form", clear_on_submit=False):
    ticket_input = st.text_area(
        "Ticket description",
        value=st.session_state["ticket_text"],
        height=132,
        placeholder=(
            "e.g. Vendor replication from MDG to ECC fails with an "
            "RFC connection timeout…"
        ),
        label_visibility="collapsed",
    )
    form_left, form_right = st.columns([3, 1])
    with form_left:
        md(
            '<div class="form-note">'
            "Analysis runs on local infrastructure — no ticket data leaves the host."
            "</div>"
        )
    with form_right:
        submitted = st.form_submit_button("Analyse ticket", **STRETCH)

md(
    '<div class="stat-label chips-row" style="margin-top:14px;">Try an example</div>'
)
example_cols = st.columns(len(EXAMPLE_TICKETS))
for index, (col, example) in enumerate(zip(example_cols, EXAMPLE_TICKETS)):
    with col:
        if st.button(
            example[:34] + "…",
            key=f"example_{index}",
            help=example,
            **STRETCH,
        ):
            st.session_state["ticket_text"] = example
            st.rerun()

if submitted:
    if not ticket_input.strip():
        st.session_state["result"] = None
        st.session_state["api_error"] = (
            "Please enter a ticket description before analysing."
        )
    else:
        st.session_state["ticket_text"] = ticket_input
        with st.spinner(
            "Embedding ticket · searching FAISS · generating recommendation…"
        ):
            call_api(ticket_input.strip())

        # The sidebar renders far above this point, so without a rerun it
        # would still show the PRE-call state — "LLM: Idle" and "No analyses
        # yet." next to a completed analysis, in the same screenshot.
        st.rerun()

if st.session_state["api_error"]:
    banner("bad", "Request failed", st.session_state["api_error"])

result: dict[str, Any] | None = st.session_state["result"]

# The API always returns an object, but a misconfigured MDG_API_BASE could
# point at something that returns an array or a string.
if result is not None and not isinstance(result, dict):
    st.session_state["api_error"] = (
        f"The API returned {type(result).__name__}, not a JSON object. "
        f"Check that MDG_API_BASE points at the SAP MDG backend."
    )
    st.session_state["result"] = None
    result = None


def footer() -> None:
    md(
        f'<div class="foot">{esc(APP_TITLE)} · Master Thesis 2026 · '
        f"{esc(PROGRAMME)} · {esc(AUTHOR)}</div>"
    )


if result is None:
    md(
        '<div class="banner info" style="margin-top:28px;">'
        "<b>Waiting for a ticket</b>"
        "Submit an SAP MDG incident above. The assistant retrieves the top matching "
        "knowledge-base records, then grounds the language model on them so every "
        "recommendation can be traced back to a source incident.</div>"
    )
    footer()
    st.stop()


# ===========================================================================
# BACKEND-REPORTED ERROR (the API handles its own exceptions and returns
# status="error" rather than a bare 500 traceback)
# ===========================================================================

if result.get("status") == "error":
    section("Analysis failed")
    banner(
        "bad",
        "The backend could not analyse this ticket",
        result.get("message", "No further detail was returned."),
    )
    md(
        '<div class="banner info">'
        "<b>Common causes</b>"
        "The FAISS index has not been built yet — run <code>python main.py</code> once. "
        "Or the index is out of sync with the knowledge base, which the same command "
        "fixes. Check the backend terminal for the full traceback.</div>"
    )
    footer()
    st.stop()


# ===========================================================================
# REJECTED / OUT-OF-DOMAIN TICKETS
# ===========================================================================

if result.get("status") == "rejected":
    score = to_pct(
        result.get(
            "similarity_score",
            (result.get("recommendation") or {}).get("confidence", 0),
        )
    )
    section("Out-of-scope ticket")
    banner(
        "warn",
        "This ticket does not appear to be SAP MDG related",
        result.get(
            "rejection_reason",
            "No relevant SAP MDG knowledge was retrieved for the submitted ticket.",
        ),
    )
    tile_grid(
        [
            ("Best similarity", pct_text(score)),
            ("Retrieved records", result.get("retrieved_records", 0)),
            ("Response time", seconds_text(result.get("response_time", 0))),
        ],
        sub_notes={"Best similarity": "Below the relevance threshold"},
    )
    md(
        '<div class="banner info" style="margin-top:18px;">'
        "<b>What to do next</b>"
        "Rephrase the ticket using SAP MDG terminology — business object, module, "
        "transaction code or the exact error text — and submit it again.</div>"
    )
    footer()
    st.stop()


# ===========================================================================
# SUCCESS PATH — PREPARE DATA
# ===========================================================================

recommendation: dict[str, Any] = result.get("recommendation") or {}
similar: list[dict[str, Any]] = [
    incident
    for incident in (result.get("similar_incidents") or [])
    if isinstance(incident, dict)
]

if not similar:
    banner(
        "warn",
        "No similar incidents found",
        "The knowledge base returned no comparable records for this ticket.",
    )
    footer()
    st.stop()

top = similar[0]
confidence = to_pct(recommendation.get("confidence", 0))
confidence_level = recommendation.get("confidence_level", "Unknown")
response_time = result.get("response_time", 0)
conf_colour = confidence_colour(confidence, THEME)

analytics = pd.DataFrame(similar)
for column in (
    "issue",
    "business_object",
    "module",
    "category",
    "department",
    "resolver_role",
    "similarity",
):
    if column not in analytics.columns:
        analytics[column] = "" if column != "similarity" else 0

# to_pct, not a raw clip: it also rescales a 0-1 cosine value, so the
# analytics tab and the source-incidents tab can never disagree about the
# same record.
analytics["similarity"] = analytics["similarity"].map(to_pct)
analytics["rank"] = range(1, len(analytics) + 1)
analytics["label"] = analytics["rank"].map(lambda r: f"E{r}")
analytics["issue_short"] = (
    analytics["issue"]
    .fillna("Unknown incident")
    .astype(str)
    .str.replace("\n", " ", regex=False)
    .str.slice(0, 64)
)

top_similarity = float(analytics.iloc[0]["similarity"])
mean_similarity = float(analytics["similarity"].mean())
spread = float(analytics["similarity"].max() - analytics["similarity"].min())

# ONE verdict per run. The banner, the badge and the Interpretation section
# previously derived their wording from different numbers, so a single
# analysis could read "Weak match", "Moderate" and "Low retrieval
# similarity" simultaneously. The backend derives confidence from the same
# top-1 semantic similarity, so both now agree by construction.
tier_label, tier_class = confidence_tier(confidence)

# did the language model actually contribute, or is this retrieval-only?
grounded_by_llm = "llm" in (recommendation.get("grounding") or {}).values()


# ===========================================================================
# RESULT HEADER
# ===========================================================================

section("Analysis result", f"Generated {result.get('generated_at', '')}")

# the banner colour follows the verdict — a green "success" banner reading
# "Weak match" tells the reader two different things at once
banner_kind = {"ok": "ok", "info": "info", "warn": "warn", "bad": "warn"}[tier_class]

md(
    f'<div class="banner {banner_kind}"><b>Recommendation ready</b>'
    f"Grounded on {len(similar)} retrieved SAP MDG knowledge records · "
    f"top match {pct_text(top_similarity)} · {esc(tier_label)}</div>"
)

tile_grid(
    [
        ("Business object", top.get("business_object")),
        ("SAP module", top.get("module")),
        ("Category", top.get("category")),
        ("Responsible department", top.get("department")),
        ("Resolver role", top.get("resolver_role")),
    ]
)

conf_col, meta_col = st.columns([1, 2])
with conf_col:
    md(
        f'<div class="card"><div class="stat-label">AI confidence</div>'
        f'<div style="display:flex;align-items:baseline;gap:10px;margin-bottom:14px;">'
        f'<span class="stat-value" style="color:{conf_colour};">{pct_text(confidence, 0)}</span>'
        f'<span class="badge {tier_class}">{esc(confidence_level)}</span></div>'
        f'<div class="meter-track"><div class="meter-fill" '
        f'style="width:{confidence:.1f}%;background:{conf_colour};"></div></div>'
        f'<div class="meter-row"><span>From top-1 semantic similarity</span>'
        f"<span>{pct_text(top_similarity)}</span></div></div>"
    )
with meta_col:
    md(
        '<div class="card"><div class="stat-label">Run metadata</div>'
        + kv_grid_html(
            [
                ("Retrieved records", result.get("retrieved_records")),
                ("Response time", seconds_text(response_time)),
                ("Mean similarity", pct_text(mean_similarity)),
                (
                    "Embedding model",
                    recommendation.get("embedding_model", "all-MiniLM-L6-v2"),
                ),
                ("Vector store", "FAISS · cosine"),
                ("Language model", recommendation.get("llm", "Llama 3.2")),
            ]
        )
        + "</div>"
    )


# ===========================================================================
# PIPELINE STRIP
# ===========================================================================

section("Processing pipeline")

pipeline_steps = [
    ("intake", "Ticket intake",
     f"{len(st.session_state['submitted_ticket'])} characters"),
    ("embedding", "Embedding",
     recommendation.get("embedding_model", "all-MiniLM-L6-v2")),
    ("search", "Vector search", "FAISS · cosine"),
    ("records", "Top-k retrieval", f"{len(similar)} records"),
    ("llm", "LLM grounding",
     recommendation.get("llm", "Llama 3.2") if grounded_by_llm else "Retrieval-only"),
    ("result", "Recommendation", f"{pct_text(confidence, 0)} confidence"),
]
md(
    '<div class="steps">'
    + "".join(
        f'<div class="step">'
        f'<div class="step-top"><span class="step-icon">{step_icon(icon)}</span>'
        f'<span class="step-no">{index:02d}</span></div>'
        f'<div class="step-name">{esc(name)}</div>'
        f'<div class="step-meta">{esc(meta)}</div>'
        f"</div>"
        for index, (icon, name, meta) in enumerate(pipeline_steps, start=1)
    )
    + "</div>"
)


# ===========================================================================
# TABS
# ===========================================================================

st.markdown("")
tab_rec, tab_analytics, tab_sources, tab_raw = st.tabs(
    ["Recommendation", "Retrieval analytics", "Source incidents", "Raw response"]
)


# --------------------------------------------------------------------------
# TAB 1 — RECOMMENDATION
# --------------------------------------------------------------------------

with tab_rec:
    grounding = recommendation.get("grounding") or {}

    def provenance(field: str) -> None:
        """State whether a section came from the LLM or straight from the KB.

        Required for thesis traceability: a reader must be able to tell which
        parts of the analysis the model generated and which were retrieved
        verbatim, especially when the model is offline or returned nothing.
        """
        origin = grounding.get(field)
        if origin == "llm":
            note = "Synthesised by the language model from the retrieved evidence."
        elif origin == "knowledge_base":
            note = (
                "Taken directly from the retrieved knowledge-base records — the "
                "language model returned no usable content for this section."
            )
        else:
            return
        md(f'<div class="prov">{esc(note)}</div>')

    if any(
        "EVIDENCE" in str(entry).upper()
        for field in ("root_cause", "diagnostic_steps", "recommended_resolution")
        for entry in (recommendation.get(field) or [])
    ):
        md(
            '<div class="banner info"><b>Reading the evidence references</b>'
            "Each statement below carries the record that supports it — "
            "<b>E1</b>, <b>E2</b> and so on match the numbered incidents in the "
            "Source incidents tab and the [E<i>n</i>] references in the exported "
            "PDF. References pointing outside the retrieved set are removed "
            "before display.</div>"
        )

    section("Issue summary")
    md(
        f'<div class="card" style="font-size:15px;line-height:1.7;">'
        f'{esc(recommendation.get("issue_summary"), "No summary was generated.")}</div>'
    )
    if recommendation.get("summary_source") == "knowledge_base":
        md(
            '<div class="prov">Composed from the closest retrieved incident — '
            "the language model did not return a summary.</div>"
        )

    left, right = st.columns(2)

    with left:
        section("Probable root causes", "most to least likely")
        provenance("root_cause")
        item_list(as_list(recommendation.get("root_cause")), variant="warn")

        section("Ownership and impact")
        kv_table(
            [
                ("Responsible department", recommendation.get("responsible_department")),
                ("Resolver role", recommendation.get("resolver_role")),
                ("Support team", recommendation.get("support_team")),
                ("Business process", recommendation.get("business_process")),
                ("Business impact", recommendation.get("business_impact")),
            ]
        )

    with right:
        section("Diagnostic steps", "in execution order")
        provenance("diagnostic_steps")
        item_list(as_list(recommendation.get("diagnostic_steps")))

        section("Recommended resolution", "in execution order")
        provenance("recommended_resolution")
        item_list(as_list(recommendation.get("recommended_resolution")), variant="ok")

    stripped = recommendation.get("invalid_citations") or 0
    if stripped:
        banner(
            "warn",
            f"{stripped} unverifiable citation(s) removed",
            "The language model referenced knowledge-base records that were not "
            "among those retrieved for this ticket. The statements were kept but "
            "their unsupported source claims were stripped.",
        )

    # ---------------- operational context ----------------
    section("Operational context", "from the matched knowledge-base records")

    tile_grid(
        [
            ("Priority", recommendation.get("priority")),
            ("Target SLA", recommendation.get("sla")),
            ("Escalation level", recommendation.get("escalation_level")),
            ("Est. resolution time", recommendation.get("estimated_resolution_time")),
        ]
    )

    transactions = as_list(recommendation.get("sap_transactions"))
    if transactions:
        md(
            '<div class="stat-label">SAP transactions referenced by the evidence</div>'
            + '<div style="display:flex;flex-wrap:wrap;gap:7px;margin-top:8px;">'
            + "".join(f'<span class="tag">{esc(code)}</span>' for code in transactions)
            + "</div>"
        )

    reasoning = recommendation.get("reasoning")
    if reasoning:
        section(
            "How this recommendation was produced",
            "Traceability for thesis evaluation",
            print_hide=True,
        )
        with st.expander("Show retrieval and grounding trace", expanded=False):
            md(
                f'<div style="font-size:14px;line-height:1.75;color:var(--text);">'
                f"{esc(reasoning)}</div>"
            )

    # ---------------- export ----------------
    section("Export", print_hide=True)
    export_left, export_right = st.columns(2)

    with export_left:
        if HAS_PDF:
            try:
                pdf_bytes = build_pdf(
                    json.dumps(result, sort_keys=True, default=str),
                    st.session_state["submitted_ticket"],
                )
                st.download_button(
                    "Download PDF report",
                    data=pdf_bytes,
                    file_name="SAP_MDG_AI_Report.pdf",
                    mime="application/pdf",
                    **STRETCH,
                )
            except Exception as exc:  # pragma: no cover
                banner("warn", "PDF export unavailable", str(exc))
        else:
            banner("warn", "PDF export unavailable", "reportlab is not installed.")

    with export_right:
        st.download_button(
            "Download JSON response",
            data=json.dumps(result, indent=2, ensure_ascii=False),
            file_name="SAP_MDG_AI_Report.json",
            mime="application/json",
            **STRETCH,
        )


# --------------------------------------------------------------------------
# TAB 2 — RETRIEVAL ANALYTICS
# --------------------------------------------------------------------------

with tab_analytics:
    section("Retrieval quality", "How well the knowledge base covered this ticket")

    tile_grid(
        [
            ("Top-1 similarity", pct_text(top_similarity)),
            ("Mean similarity", pct_text(mean_similarity)),
            ("Similarity spread", f"{spread:.1f} pp"),
            ("Response time", seconds_text(response_time)),
        ],
        sub_notes={
            "Top-1 similarity": tier_label,
            "Mean similarity": f"across {len(analytics)} records",
            "Similarity spread": "max − min",
            "Response time": "end-to-end",
        },
        large=True,
    )

    section("Semantic similarity by retrieved incident")

    chart_df = analytics[["label", "issue_short", "similarity"]].copy()
    order = list(chart_df["label"])

    if HAS_ALTAIR:
        base = alt.Chart(chart_df)
        bars = base.mark_bar(cornerRadiusEnd=4, size=30).encode(
            y=alt.Y(
                "label:N",
                sort=order,
                title=None,
                axis=alt.Axis(
                    labelColor=THEME["text_muted"],
                    labelFontSize=12,
                    domain=False,
                    ticks=False,
                ),
            ),
            x=alt.X(
                "similarity:Q",
                title="Similarity (%)",
                scale=alt.Scale(domain=[0, 100]),
                axis=alt.Axis(
                    grid=True,
                    gridColor=THEME["grid"],
                    labelColor=THEME["text_muted"],
                    titleColor=THEME["text_muted"],
                    domain=False,
                    ticks=False,
                ),
            ),
            color=alt.value(THEME["accent"]),
            tooltip=[
                alt.Tooltip("label:N", title="Rank"),
                alt.Tooltip("issue_short:N", title="Issue"),
                alt.Tooltip("similarity:Q", title="Similarity (%)", format=".2f"),
            ],
        )
        labels = base.mark_text(
            align="left", dx=6, fontSize=12, color=THEME["text_muted"]
        ).encode(
            y=alt.Y("label:N", sort=order),
            x=alt.X("similarity:Q"),
            text=alt.Text("similarity:Q", format=".1f"),  # matches pct_text
        )
        st.altair_chart(
            (bars + labels)
            .properties(height=max(170, 62 * len(chart_df)))
            .configure_view(strokeWidth=0)
            .configure(background="transparent"),
            **STRETCH,
        )
    else:
        st.bar_chart(chart_df.set_index("label")["similarity"])

    md(
        '<div style="font-size:12.5px;color:var(--faint);margin-top:-6px;">'
        "Higher values indicate stronger semantic alignment between the submitted "
        "ticket and the retrieved knowledge-base incident.</div>"
    )

    section("Retrieval ranking")
    ranking_rows = "".join(
        f'<tr><td><span class="badge info">E{int(row["rank"])}</span></td>'
        f'<td>{esc(row["issue_short"])}</td>'
        f'<td>{esc(row["business_object"])}</td>'
        f'<td>{esc(row["module"])}</td>'
        f'<td>{esc(row["category"])}</td>'
        f'<td><b>{pct_text(float(row["similarity"]))}</b></td></tr>'
        for _, row in analytics.iterrows()
    )
    md(
        '<table class="mdg"><tr><th>Rank</th><th>Incident</th><th>Business object</th>'
        "<th>SAP module</th><th>Category</th><th>Semantic match</th></tr>"
        f"{ranking_rows}</table>"
    )

    section("Interpretation")
    if top_similarity >= 80:
        banner(
            "ok",
            f"Strong retrieval match ({pct_text(top_similarity)})",
            "The knowledge base contains a closely comparable incident, so the "
            "recommendation is well grounded.",
        )
    elif top_similarity >= 65:
        banner(
            "info",
            f"Moderate retrieval match ({pct_text(top_similarity)})",
            "The recommendation is usable but should be reviewed against the "
            "source incidents before it is applied.",
        )
    else:
        banner(
            "warn",
            f"Low retrieval similarity ({pct_text(top_similarity)})",
            "No closely comparable incident exists in the knowledge base. Manual "
            "verification is recommended before acting on this recommendation.",
        )


# --------------------------------------------------------------------------
# TAB 3 — SOURCE INCIDENTS
# --------------------------------------------------------------------------

with tab_sources:
    section(
        "Retrieved knowledge-base incidents",
        "The evidence the language model was grounded on",
    )

    for index, incident in enumerate(similar, start=1):
        similarity = to_pct(incident.get("similarity", 0))
        label, css_class = confidence_tier(similarity)
        bar_colour = confidence_colour(similarity, THEME)

        md(
            f"""
<div class="card" style="margin-bottom:14px;">
  <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:16px;">
    <div style="flex:1;">
      <div class="stat-label">Evidence {index} · {esc(label)}</div>
      <div style="font-size:15.5px;font-weight:600;line-height:1.5;">
        {esc(incident.get("issue"), "No issue text stored for this record.")}
      </div>
    </div>
    <span class="badge {css_class}">E{index} &nbsp;·&nbsp; {pct_text(similarity)}</span>
  </div>
  <div style="margin:14px 0 12px 0;">
    <div class="meter-track"><div class="meter-fill"
      style="width:{similarity:.1f}%;background:{bar_colour};"></div></div>
  </div>
  <div class="kv-grid">
    <div class="kv-cell"><div class="kv-key">Business object</div>
      <div class="kv-val">{esc(incident.get("business_object"))}</div></div>
    <div class="kv-cell"><div class="kv-key">SAP module</div>
      <div class="kv-val">{esc(incident.get("module"))}</div></div>
    <div class="kv-cell"><div class="kv-key">Category</div>
      <div class="kv-val">{esc(incident.get("category"))}</div></div>
    <div class="kv-cell"><div class="kv-key">Responsible department</div>
      <div class="kv-val">{esc(incident.get("department"))}</div></div>
    <div class="kv-cell"><div class="kv-key">Resolver role</div>
      <div class="kv-val">{esc(incident.get("resolver_role"))}</div></div>
    <div class="kv-cell"><div class="kv-key">Semantic match</div>
      <div class="kv-val">{pct_text(similarity)}</div></div>
  </div>
</div>
"""
        )


# --------------------------------------------------------------------------
# TAB 4 — RAW RESPONSE
# --------------------------------------------------------------------------

with tab_raw:
    section("Submitted ticket")
    md(
        f'<div class="card" style="font-size:14.5px;line-height:1.7;">'
        f'{esc(st.session_state["submitted_ticket"])}</div>'
    )
    section("Full API response", "For thesis appendices and reproducibility")
    st.json(result, expanded=False)


# ===========================================================================
# FOOTER
# ===========================================================================

footer()
