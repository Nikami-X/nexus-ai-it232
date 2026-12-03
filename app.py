"""
NEXUS AI (v15.5) — Multi-View Meeting Minutes & Action Item Extractor
IT232 AI Transformation Project (Streamlit App)

Features:
- Sky Blue (#93C9FF) light SaaS theme + Kanit font + dynamic assets/logo.png
- Full TH/EN bilingual UI via st.button (zero state loss on language switch)
- Multi-View Navigation: Upload (`upload`), Results (`result`), History (`history`), Auth (`auth`)
- SQLite (`nexus_ai.db`) Register/Login (PBKDF2-HMAC + random salt) & auto-saved Meeting History
- Guest mode supported alongside full member auto-save & live sync (Title, Action Items, Ask AI)
- Gemini models (gemini-3.5-flash-lite, gemini-3.6-flash, gemini-3.8-flash, gemini-4-hydrogen)
  with Auto-Fallback catching 503, 429, 404, and NOT_FOUND
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import html
import json
import os
import re
import smtplib
import sqlite3
import tempfile
import time
from datetime import date, datetime
from email.message import EmailMessage
from pathlib import Path
from typing import List, Literal, Optional
from urllib.parse import urlparse

import pandas as pd
import requests
import streamlit as st
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Paths & Dynamic Logo Loading
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).parent
LOGO_PATH = BASE_DIR / "assets" / "logo.png"
DB_PATH = BASE_DIR / "nexus_ai.db"

st.set_page_config(
    page_title="NEXUS AI",
    page_icon=str(LOGO_PATH) if LOGO_PATH.exists() else "🎙️",
    layout="wide",
    initial_sidebar_state="collapsed",
)


@st.cache_data(show_spinner=False)
def load_logo_b64() -> str:
    if LOGO_PATH.exists():
        return base64.b64encode(LOGO_PATH.read_bytes()).decode("ascii")
    return ""


# ---------------------------------------------------------------------------
# Sky Blue (#93C9FF) + Kanit Font CSS
# ---------------------------------------------------------------------------
CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Kanit:wght@300;400;500;600;700&display=swap');

html, body, .stApp, .stApp * {
    font-family: 'Kanit', sans-serif !important;
}
[data-testid="stIconMaterial"], .material-symbols-rounded, .material-icons {
    font-family: 'Material Symbols Rounded', 'Material Icons', sans-serif !important;
}

section[data-testid="stSidebar"],
button[data-testid="collapsedControl"] {
    display: none !important;
}

.stApp {
    background-color: #F8FBFF;
    background-image:
        radial-gradient(ellipse 62% 48% at 50% 40%, rgba(147, 201, 255, 0.42) 0%, rgba(147, 201, 255, 0.16) 48%, rgba(248, 251, 255, 0) 76%);
    background-attachment: fixed;
    color: #0F172A;
}

header[data-testid="stHeader"] { background: transparent; }

.block-container {
    padding-top: 0.75rem;
    padding-bottom: 3.5rem;
    max-width: 1160px;
}

/* Unified Single White Navbar Card — Dead-Level 38px Alignment */
.st-key-top_navbar_card {
    background: #FFFFFF !important;
    border: 1px solid #DBEAFE !important;
    border-radius: 16px !important;
    box-shadow: 0 4px 18px rgba(147, 201, 255, 0.28) !important;
    padding: 0.5rem 1.15rem !important;
    margin-bottom: 1.25rem !important;
}
.st-key-top_navbar_card [data-testid="stHorizontalBlock"] {
    align-items: center !important;
    gap: 0.45rem !important;
}
.st-key-top_navbar_card [data-testid="stColumn"] {
    display: flex !important;
    align-items: center !important;
}
.st-key-top_navbar_card [data-testid="stElementContainer"],
.st-key-top_navbar_card [data-testid="stMarkdownContainer"],
.st-key-top_navbar_card [data-testid="stMarkdownContainer"] p {
    margin: 0 !important;
    padding-top: 0 !important;
    padding-bottom: 0 !important;
}

.status-pill {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    font-size: 0.78rem;
    font-weight: 500;
    height: 38px !important;
    min-height: 38px !important;
    padding: 0 0.78rem;
    border-radius: 999px;
    background: #ECFDF5;
    border: 1px solid #A7F3D0;
    color: #047857;
    white-space: nowrap;
}
.status-pill.demo {
    background: #FFFBEB;
    border-color: #FDE68A;
    color: #B45309;
}

.user-pill {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 0.35rem;
    font-size: 0.82rem;
    font-weight: 500;
    height: 38px !important;
    min-height: 38px !important;
    padding: 0 0.78rem;
    border-radius: 999px;
    background: #F0F7FF;
    border: 1px solid #BADCFF;
    color: #0369A1;
    white-space: nowrap;
}

/* Guest Banner */
.guest-banner {
    background: #EBF5FF;
    border: 1px solid #93C9FF;
    border-radius: 12px;
    padding: 0.55rem 1rem;
    margin-bottom: 1.1rem;
    font-size: 0.86rem;
    color: #0F172A;
    text-align: center;
}

/* Hero Title */
.hero-title {
    text-align: center;
    margin: 0.6rem auto 1.25rem auto;
    max-width: 780px;
}
.hero-title h1 {
    font-size: 2.3rem;
    font-weight: 700;
    line-height: 1.24;
    margin: 0 0 0.45rem 0;
    color: #0F172A;
}
.hero-title .accent {
    background: linear-gradient(90deg, #2563EB 0%, #38BDF8 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}
.hero-title p {
    margin: 0;
    color: #475569;
    font-size: 0.98rem;
}

/* White Glass Containers */
.st-key-main_upload_card,
.st-key-auth_card {
    background: #FFFFFF !important;
    border: 1px solid #CBE4FF !important;
    border-radius: 22px !important;
    box-shadow: 0 20px 52px rgba(147, 201, 255, 0.34), 0 4px 16px rgba(15, 23, 42, 0.04) !important;
    padding: 1.1rem 1.3rem !important;
}
div[data-testid="stVerticalBlockBorderWrapper"] {
    border-radius: 18px !important;
    border: 1px solid #CBE4FF !important;
    background: #FFFFFF !important;
    box-shadow: 0 12px 32px rgba(147, 201, 255, 0.2), 0 2px 8px rgba(15, 23, 42, 0.03);
}

/* Dashed Upload Dropzone */
section[data-testid="stFileUploaderDropzone"] {
    background: #F0F7FF !important;
    border: 2px dashed #93C9FF !important;
    border-radius: 14px !important;
    padding: 1.45rem 1rem !important;
}
section[data-testid="stFileUploaderDropzone"]:hover {
    border-color: #3B82F6 !important;
    background: #E0F0FF !important;
}

/* Online Platform Badges */
.platform-row {
    display: flex;
    align-items: center;
    gap: 0.45rem;
    flex-wrap: wrap;
    margin-bottom: 0.5rem;
}
.plat-badge {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    padding: 0.24rem 0.65rem;
    border-radius: 999px;
    font-size: 0.78rem;
    font-weight: 500;
    background: #F0F7FF;
    border: 1px solid #CBE4FF;
    color: #0F172A;
}

/* Mode Selector Cards + SVG Circular Badges */
.mode-box {
    border-radius: 14px;
    padding: 0.9rem 0.6rem;
    text-align: center;
    background: #F4F8FC;
    border: 1px solid #E2EDF8;
    margin-bottom: 0.35rem;
}
.mode-box.selected {
    background: #FFFFFF;
    border: 2px solid #93C9FF;
    box-shadow: 0 8px 22px rgba(147, 201, 255, 0.42);
}
.mode-icon-badge {
    width: 44px;
    height: 44px;
    border-radius: 50%;
    margin: 0 auto 0.45rem auto;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    background: #E6F0FA;
    color: #475569;
    transition: all 0.2s ease;
}
.mode-box.selected .mode-icon-badge {
    background: linear-gradient(135deg, #93C9FF 0%, #3B82F6 100%);
    color: #FFFFFF;
    box-shadow: 0 6px 16px rgba(59, 130, 246, 0.35);
}
.mode-name { font-weight: 600; font-size: 0.96rem; color: #334155; }
.mode-box.selected .mode-name { color: #1D75D8; }
.mode-sub { font-size: 0.75rem; color: #64748B; margin-top: 0.12rem; }

.opt-desc {
    color: #64748B;
    font-size: 0.8rem;
    margin: -0.55rem 0 0.7rem 1.75rem;
}

/* 3 Steps Section */
.steps-heading {
    text-align: center;
    font-size: 1.55rem;
    font-weight: 600;
    color: #0F172A;
    margin: 2.4rem 0 1.15rem 0;
}
.step-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 1rem;
    margin-bottom: 1.5rem;
}
.step-item {
    background: #FFFFFF;
    border: 1px solid #DBEAFE;
    border-radius: 16px;
    padding: 1.25rem;
    text-align: center;
    box-shadow: 0 6px 20px rgba(147, 201, 255, 0.2);
}
.step-circle {
    width: 34px;
    height: 34px;
    border-radius: 999px;
    background: #93C9FF;
    color: #0F172A;
    font-weight: 700;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    margin-bottom: 0.55rem;
}
.step-item h4 { margin: 0 0 0.35rem 0; color: #0F172A; font-size: 1rem; font-weight: 600; }
.step-item p { margin: 0; color: #64748B; font-size: 0.86rem; line-height: 1.5; }

/* Results & History Cards */
.glass-card {
    background: #FFFFFF;
    border: 1px solid #DBEAFE;
    border-radius: 16px;
    padding: 1.15rem 1.3rem;
    box-shadow: 0 6px 22px rgba(147, 201, 255, 0.22);
    margin-bottom: 0.9rem;
}
.glass-card h3 { margin: 0 0 0.5rem 0; font-size: 1.05rem; font-weight: 600; color: #0F172A; }
.glass-card p, .glass-card li { color: #334155; line-height: 1.62; font-size: 0.94rem; }
.glass-card ul { margin: 0.2rem 0 0.1rem 1.15rem; }

.tag-pill {
    display: inline-block;
    background: #EBF5FF;
    border: 1px solid #93C9FF;
    color: #0369A1;
    padding: 0.18rem 0.65rem;
    border-radius: 999px;
    font-size: 0.78rem;
    font-weight: 500;
    margin: 0.2rem 0.35rem 0.1rem 0;
}

.transcript-scroll {
    max-height: 500px;
    overflow-y: auto;
    padding-right: 0.3rem;
}
.t-bubble {
    background: #FFFFFF;
    border: 1px solid #DBEAFE;
    border-radius: 14px;
    padding: 0.75rem 0.95rem;
    margin-bottom: 0.6rem;
    box-shadow: 0 2px 8px rgba(147, 201, 255, 0.15);
}
.t-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 0.28rem;
}
.t-speaker {
    display: inline-flex;
    align-items: center;
    gap: 0.45rem;
    font-weight: 600;
    font-size: 0.85rem;
    color: #0F172A;
}
.t-avatar {
    width: 22px;
    height: 22px;
    border-radius: 999px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    font-size: 0.68rem;
    font-weight: 700;
    color: #FFFFFF;
}
.t-time {
    font-size: 0.74rem;
    color: #475569;
    background: #F0F7FF;
    padding: 0.08rem 0.45rem;
    border-radius: 6px;
}
.t-text { font-size: 0.9rem; color: #334155; line-height: 1.55; margin: 0; }

/* History Item Card */
.history-title { font-size: 1.05rem; font-weight: 600; color: #0F172A; margin-bottom: 0.2rem; }
.history-meta { font-size: 0.82rem; color: #64748B; }

/* Metrics & Buttons */
div[data-testid="stMetric"] {
    background: #FFFFFF;
    border: 1px solid #CBE4FF;
    border-radius: 14px;
    padding: 0.8rem 1rem;
    box-shadow: 0 4px 16px rgba(147, 201, 255, 0.22);
}
div[data-testid="stMetricLabel"] { color: #64748B !important; }
div[data-testid="stMetricValue"] { color: #0F172A !important; font-size: 1.22rem !important; }

div.stButton > button[kind="primary"] {
    background: linear-gradient(90deg, #93C9FF 0%, #60AFFF 100%) !important;
    color: #0F172A !important;
    border: 1px solid #75B9FF !important;
    border-radius: 12px !important;
    font-weight: 600 !important;
    padding: 0.45rem 1.05rem !important;
    box-shadow: 0 4px 16px rgba(147, 201, 255, 0.5) !important;
}
div.stButton > button[kind="primary"]:hover {
    background: linear-gradient(90deg, #75B9FF 0%, #3B9BFF 100%) !important;
    color: #FFFFFF !important;
    box-shadow: 0 6px 22px rgba(96, 175, 255, 0.6) !important;
}
div.stButton > button[kind="secondary"],
div.stDownloadButton > button {
    background: #FFFFFF !important;
    color: #334155 !important;
    border: 1px solid #CBE4FF !important;
    border-radius: 12px !important;
    font-weight: 500 !important;
}
div.stButton > button[kind="secondary"]:hover,
div.stDownloadButton > button:hover {
    border-color: #93C9FF !important;
    color: #0F172A !important;
    background: #EBF5FF !important;
}

.hint-caption {
    text-align: center;
    color: #64748B;
    font-size: 0.8rem;
    margin-top: 0.55rem;
}
.footer-note {
    text-align: center;
    color: #64748B;
    font-size: 0.8rem;
    margin-top: 2.5rem;
}

@media (max-width: 768px) {
    .hero-title h1 { font-size: 1.75rem; }
    .step-grid { grid-template-columns: 1fr; }
}

/* === HIGH-SPECIFICITY NAVBAR OVERRIDES (must stay at end of stylesheet) === */
div.st-key-top_outer_nav [data-testid="stHorizontalBlock"] {
    align-items: center !important;
}
div.st-key-top_outer_nav [data-testid="stElementContainer"],
div.st-key-top_navbar_card [data-testid="stElementContainer"] {
    margin-bottom: 0 !important;
    margin-top: 0 !important;
}
div.st-key-top_navbar_card div[data-testid="stMarkdownContainer"] p {
    margin: 0 !important;
}

/* Clickable Brand Logo + NEXUS AI (zero box, ::before logo can never be overwritten) */
div.st-key-brand_home_btn div.stButton > button,
div.st-key-brand_home_btn div.stButton > button[kind="secondary"],
div.st-key-brand_home_btn div.stButton > button[kind="tertiary"] {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    color: #0F172A !important;
    font-size: 1.18rem !important;
    font-weight: 700 !important;
    padding: 0 0.25rem !important;
    min-height: 38px !important;
    height: 38px !important;
    display: inline-flex !important;
    align-items: center !important;
    justify-content: flex-start !important;
    gap: 0.55rem !important;
    white-space: nowrap !important;
}
div.st-key-brand_home_btn div.stButton > button:hover {
    background: transparent !important;
    color: #1D75D8 !important;
    border: none !important;
    box-shadow: none !important;
}

/* Clean Text-Only Nav Links (NO borders, NO boxes!) */
div.st-key-nav_btn_result div.stButton > button,
div.st-key-nav_btn_history div.stButton > button,
div.st-key-nav_btn_result div.stButton > button[kind="secondary"],
div.st-key-nav_btn_history div.stButton > button[kind="secondary"] {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    border-radius: 0 !important;
    min-height: 34px !important;
    height: 34px !important;
    padding: 0 0.35rem !important;
    font-size: 0.94rem !important;
    font-weight: 500 !important;
    color: #334155 !important;
    white-space: nowrap !important;
}
div.st-key-nav_btn_result div.stButton > button:hover,
div.st-key-nav_btn_history div.stButton > button:hover {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    color: #1D75D8 !important;
}
div.st-key-nav_btn_result div.stButton > button[kind="primary"],
div.st-key-nav_btn_history div.stButton > button[kind="primary"] {
    background: transparent !important;
    border: none !important;
    border-bottom: 2.5px solid #93C9FF !important;
    border-radius: 0 !important;
    box-shadow: none !important;
    color: #1D75D8 !important;
    font-weight: 600 !important;
}

/* Compact Language Switcher */
div.st-key-toggle_ui_lang div.stButton > button,
div.st-key-toggle_ui_lang div.stButton > button[kind="secondary"] {
    min-height: 34px !important;
    height: 34px !important;
    padding: 0 0.7rem !important;
    font-size: 0.83rem !important;
    font-weight: 500 !important;
    border-radius: 10px !important;
    background: #F4F9FF !important;
    border: 1px solid #CBE4FF !important;
    color: #1E3A5F !important;
    box-shadow: none !important;
    white-space: nowrap !important;
}
div.st-key-toggle_ui_lang div.stButton > button:hover {
    background: #E6F2FF !important;
    border-color: #93C9FF !important;
    color: #0F172A !important;
}

/* Separated Far-Right Login / Logout (Soft Sky-Blue -> White Gradient!) */
div.st-key-nav_btn_login div.stButton > button,
div.st-key-nav_btn_logout div.stButton > button,
div.st-key-nav_btn_login div.stButton > button[kind="secondary"],
div.st-key-nav_btn_logout div.stButton > button[kind="secondary"] {
    min-height: 42px !important;
    height: 42px !important;
    padding: 0 1.05rem !important;
    font-size: 0.9rem !important;
    font-weight: 600 !important;
    border-radius: 12px !important;
    background: linear-gradient(90deg, #C6E4FF 0%, #F7FBFF 100%) !important;
    border: 1.5px solid #93C9FF !important;
    color: #174EA6 !important;
    box-shadow: 0 4px 14px rgba(147, 201, 255, 0.45) !important;
    white-space: nowrap !important;
}
div.st-key-nav_btn_login div.stButton > button:hover,
div.st-key-nav_btn_logout div.stButton > button:hover {
    background: linear-gradient(90deg, #A9D4FF 0%, #EBF5FF 100%) !important;
    border-color: #60AFFF !important;
    color: #0F172A !important;
    box-shadow: 0 6px 18px rgba(147, 201, 255, 0.62) !important;
}

/* === Streamlit 1.67 exact stBaseButton-* overrides === */
div.st-key-brand_home_btn button[data-testid^="stBaseButton"],
div.st-key-brand_home_btn button[data-testid^="stBaseButton"]:hover,
div.st-key-brand_home_btn button[data-testid^="stBaseButton"]:focus,
div.st-key-brand_home_btn button[data-testid^="stBaseButton"]:active {
    background: transparent !important;
    background-color: transparent !important;
    border: 0 !important;
    outline: none !important;
    box-shadow: none !important;
    padding: 0 0.25rem !important;
    min-height: 38px !important;
    height: 38px !important;
    color: #0F172A !important;
    font-size: 1.18rem !important;
    font-weight: 700 !important;
    display: inline-flex !important;
    align-items: center !important;
    gap: 0.55rem !important;
}
div.st-key-brand_home_btn button[data-testid^="stBaseButton"]:hover {
    color: #1D75D8 !important;
}

div.st-key-nav_btn_result button[data-testid^="stBaseButton"],
div.st-key-nav_btn_history button[data-testid^="stBaseButton"] {
    background: transparent !important;
    background-color: transparent !important;
    border: 0 !important;
    outline: none !important;
    box-shadow: none !important;
    border-radius: 0 !important;
    padding: 0 0.3rem !important;
    min-height: 34px !important;
    height: 34px !important;
    color: #334155 !important;
    font-size: 0.94rem !important;
    font-weight: 500 !important;
}
div.st-key-nav_btn_result button[data-testid^="stBaseButton"]:hover,
div.st-key-nav_btn_history button[data-testid^="stBaseButton"]:hover {
    color: #1D75D8 !important;
}
div.st-key-nav_btn_result button[data-testid="stBaseButton-primary"],
div.st-key-nav_btn_history button[data-testid="stBaseButton-primary"] {
    color: #1D75D8 !important;
    font-weight: 600 !important;
    border-bottom: 2.5px solid #93C9FF !important;
}

div.st-key-toggle_ui_lang button[data-testid^="stBaseButton"] {
    background: #F4F9FF !important;
    border: 1px solid #CBE4FF !important;
    color: #1E3A5F !important;
    border-radius: 10px !important;
    min-height: 34px !important;
    height: 34px !important;
    padding: 0 0.7rem !important;
    font-size: 0.83rem !important;
    box-shadow: none !important;
}

div.st-key-nav_btn_login button[data-testid^="stBaseButton"],
div.st-key-nav_btn_logout button[data-testid^="stBaseButton"] {
    background: linear-gradient(90deg, #C6E4FF 0%, #F7FBFF 100%) !important;
    border: 1.5px solid #93C9FF !important;
    color: #174EA6 !important;
    border-radius: 12px !important;
    min-height: 42px !important;
    height: 42px !important;
    padding: 0 1.05rem !important;
    font-size: 0.9rem !important;
    font-weight: 600 !important;
    box-shadow: 0 4px 14px rgba(147, 201, 255, 0.45) !important;
}
div.st-key-nav_btn_login button[data-testid^="stBaseButton"]:hover,
div.st-key-nav_btn_logout button[data-testid^="stBaseButton"]:hover {
    background: linear-gradient(90deg, #A9D4FF 0%, #EBF5FF 100%) !important;
    border-color: #60AFFF !important;
    color: #0F172A !important;
}

/* Unified 38px Navbar Buttons & Dark #0F172A Ask AI Answer Box */
div.st-key-top_navbar_card button[data-testid^="stBaseButton"] {
    height: 38px !important;
    min-height: 38px !important;
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
    margin: 0 !important;
}
div.st-key-brand_home_btn button[data-testid^="stBaseButton"] {
    justify-content: flex-start !important;
}

div[class*="st-key-qa_ans_"] {
    background: #F8FBFF !important;
    border: 1px solid #DCE8F8 !important;
    border-radius: 12px !important;
    padding: 0.9rem 1.15rem !important;
    margin-bottom: 0.75rem !important;
    box-shadow: 0 2px 8px rgba(147, 201, 255, 0.14) !important;
}
div[class*="st-key-qa_ans_"] p,
div[class*="st-key-qa_ans_"] li,
div[class*="st-key-qa_ans_"] strong,
div[class*="st-key-qa_ans_"] span,
div[class*="st-key-qa_ans_"] h1,
div[class*="st-key-qa_ans_"] h2,
div[class*="st-key-qa_ans_"] h3,
div[class*="st-key-qa_ans_"] h4,
div[class*="st-key-qa_ans_"] em,
div[class*="st-key-qa_ans_"] code {
    color: #0F172A !important;
}
</style>



"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Full Bilingual Dictionary (Thai / English)
# ---------------------------------------------------------------------------
I18N = {
    "th": {
        "nav_upload": "หน้าหลัก",
        "nav_result": "ผลลัพธ์ล่าสุด",
        "nav_history": "ประวัติการประชุม",
        "nav_login": "เข้าสู่ระบบ",
        "nav_logout": "ออกจากระบบ",
        "status_ready": "● AI Ready",
        "status_demo": "● โหมดสาธิต",
        "lang_btn": "🌐 ไทย | EN",
        "guest_banner": "💡 คุณกำลังใช้งานใน <b>โหมด Guest</b> — สามารถวิเคราะห์และส่งออกได้ทันที หรือเข้าสู่ระบบเพื่อบันทึกประวัติการประชุมย้อนหลังอัตโนมัติ",
        "hero_h1_1": "แปลงไฟล์เสียงและวิดีโอการประชุม",
        "hero_h1_pre": "เป็น",
        "hero_h1_accent": "รายงานสรุปและ Action Items",
        "hero_h1_post": " ออนไลน์",
        "hero_sub": "ถอดความ สรุปมติ และแจกแจงงานผู้รับผิดชอบอัตโนมัติในไม่กี่วินาที",
        "tab_upload": "☁️ ไฟล์ในเครื่อง",
        "tab_url": "🔗 ไฟล์ออนไลน์",
        "tab_demo": "✨ โหมดจำลอง",
        "upload_label": "คลิกเพื่ออัปโหลด หรือลากและวางไฟล์เสียง/วิดีโอที่นี่",
        "file_selected": "ไฟล์ที่เลือก:",
        "url_caption": "วาง URL ของคลิปการประชุมหรือไฟล์เสียงที่เปิดเป็นสาธารณะ (Public)",
        "url_placeholder": "https://www.youtube.com/watch?v=... หรือลิงก์ Google Drive",
        "import_btn": "นำเข้า",
        "import_toast": "นำเข้าลิงก์เรียบร้อย! กดปุ่มถอดความด้านล่างได้เลย",
        "yt_detected": "✅ ตรวจพบ **YouTube URL** — พร้อมวิเคราะห์ตรงผ่าน Gemini Video Understanding",
        "drive_detected": "✅ ตรวจพบ **Google Drive Link** — ตรวจสอบว่าเปิดแชร์เป็น *ทุกคนที่มีลิงก์*",
        "link_detected": "✅ ตรวจพบลิงก์ออนไลน์ — พร้อมนำเข้าไฟล์",
        "demo_info": "📝 **โหมดข้อมูลประชุมจำลอง (Sprint 2 — IT232):** เหมาะสำหรับทดสอบและสาธิตระบบทันทีโดยไม่ต้องอัปโหลดไฟล์เสียง",
        "demo_expander": "ดูตัวอย่างบทสนทนาจำลอง",
        "lang_select": "ภาษา",
        "mode_heading": "**โหมดการถอดเสียง**",
        "mode_fast": "เร็ว",
        "mode_balanced": "สมดุล",
        "mode_accurate": "แม่นยำ",
        "mode_selected": "เลือกอยู่ ✓",
        "mode_pick_prefix": "เลือกโหมด",
        "adv_title": "ตัวเลือกขั้นสูง",
        "opt_diarize": "จดจำผู้พูด",
        "opt_diarize_desc": "ระบบจะติดแท็กชื่อบุคคลที่เกี่ยวข้องลงในบันทึกการถอดเสียงโดยอัตโนมัติ",
        "opt_attendees": "ระบุรายชื่อผู้เข้าประชุม / คำศัพท์เฉพาะ (ไม่บังคับ)",
        "opt_attendees_ph": "เช่น คุณบีม (PM), คุณนนท์ (Dev), IT232",
        "opt_translate": "ถอดเสียงเป็นภาษาอื่น",
        "opt_translate_desc": "ถอดเสียงจากภาษาต้นฉบับโดยตรงไปยังภาษาเป้าหมายที่คุณเลือก",
        "opt_target_lang": "เลือกภาษาเป้าหมาย",
        "opt_denoise": "กู้คืนเสียง",
        "opt_denoise_desc": "ช่วยลดเสียงรบกวนรอบข้างและเพิ่มความชัดเจนของเสียงพูด ควรใช้เฉพาะกับไฟล์เสียงคุณภาพต่ำเท่านั้น",
        "cta_btn": "🚀 ถอดความและสรุปการประชุม",
        "hint_caption": "รองรับ MP3, WAV, M4A, MP4, WEBM, OGG, MOV, MKV และลิงก์ YouTube / Google Drive",
        "err_no_file": "กรุณาอัปโหลดไฟล์เสียงหรือวิดีโอก่อนกดถอดความครับ",
        "err_no_url": "กรุณาวางลิงก์ YouTube หรือลิงก์ไฟล์ออนไลน์ก่อนครับ",
        "err_no_key": "ยังไม่ได้ตั้งค่า `GEMINI_API_KEY` ใน `.streamlit/secrets.toml` ครับ",
        "steps_heading": "ถอดเสียงและสรุปการประชุมได้อย่างแม่นยำใน 3 ขั้นตอนง่ายๆ",
        "step1_t": "อัปโหลดไฟล์หรือวางลิงก์",
        "step1_p": "รองรับทั้งไฟล์เสียง/วิดีโอในเครื่อง และลิงก์ออนไลน์จาก YouTube หรือ Google Drive",
        "step2_t": "AI ถอดความ & สกัดงาน",
        "step2_p": "เลือกโหมดเร็ว, สมดุล หรือแม่นยำ พร้อมแยกผู้พูด แปลภาษา และสกัด Action Items อัตโนมัติ",
        "step3_t": "ตรวจแก้ & แจ้งเตือนทีม",
        "step3_p": "แก้ไขตารางงานได้ทันที จากนั้นดาวน์โหลดรายงาน (.md/.csv) หรือส่งเข้า Slack/Email",
        # Result Page
        "btn_back_upload": "← กลับไปหน้าส่งไฟล์",
        "btn_reset_meeting": "🔄 เริ่มการประชุมใหม่ (Reset)",
        "btn_go_history": "📚 ประวัติการประชุม",
        "edit_title_label": "ชื่อการประชุม (แก้ไขได้ก่อนส่งออก)",
        "saved_to_db": "💾 บันทึกอัตโนมัติลงประวัติของคุณแล้ว",
        "btn_save_history": "💾 บันทึกลงประวัติของฉัน",
        "ok_saved_history": "บันทึกลงประวัติการประชุมของคุณเรียบร้อยแล้ว!",
        "no_result_title": "ยังไม่มีผลลัพธ์การวิเคราะห์ในเซสชันนี้",
        "no_result_desc": "อัปโหลดไฟล์เสียง/วิดีโอ หรือเปิดดูรายการเก่าจากหน้าประวัติการประชุมได้เลยครับ",
        "go_upload_now": "ไปหน้าส่งไฟล์",
        "kpi_time": "⏱️ เวลาประมวลผลรวม",
        "kpi_dec": "✅ มติที่ประชุม",
        "kpi_act": "📋 Action Items",
        "kpi_top": "🏷️ หัวข้อหลัก",
        "unit_item": "ข้อ",
        "unit_task": "งาน",
        "unit_topic": "หัวข้อ",
        "sec_summary": "✨ สรุปภาพรวม (Executive Summary)",
        "sec_decisions": "✅ มติที่ประชุม (Key Decisions)",
        "no_decisions": "ไม่มีมติที่ระบุเพิ่มเติม",
        "sec_actions": "#### 📋 ตาราง Action Items (คลิกแก้ไข / เพิ่ม / ลบแถวได้ — อัปเดตอัตโนมัติ)",
        "col_task": "งานที่ต้องทำ (Task)",
        "col_owner": "ผู้รับผิดชอบ",
        "col_deadline": "กำหนดส่ง",
        "col_priority": "ความสำคัญ",
        "col_status": "สถานะ",
        "sec_export": "#### 🚀 ส่งออกรายงาน & แจ้งเตือนทีม",
        "notify_exp": "⚙️ ตั้งค่าช่องทางส่ง Slack / Email (Optional)",
        "btn_md": "📄 โหลด .MD",
        "btn_csv": "📊 โหลด .CSV",
        "btn_slack": "💬 ส่ง Slack",
        "btn_email": "📧 ส่ง Email",
        "warn_slack": "กรุณาใส่ Slack Webhook URL ใน 'ตั้งค่าช่องทางส่ง Slack / Email' ด้านบนก่อนครับ",
        "ok_slack": "ส่งรายงานเข้า Slack เรียบร้อยแล้ว!",
        "warn_email": "กรุณากรอกข้อมูล Email ให้ครบใน 'ตั้งค่าช่องทางส่ง Slack / Email' ด้านบนก่อนครับ",
        "ok_email": "ส่งอีเมลเรียบร้อยแล้ว ({n} ผู้รับ)!",
        "sec_ask": "#### 🤖 ถาม NEXUS AI เพิ่มเติมเกี่ยวกับการประชุมนี้ (Ask AI)",
        "ask_ph": "เช่น ใครรับผิดชอบเรื่อง Slack Webhook และต้องส่งวันไหน?",
        "ask_btn": "ส่งคำถามให้ AI",
        "warn_q": "กรุณาพิมพ์คำถามก่อนครับ",
        "you_asked": "คุณถาม:",
        "sec_transcript": "#### 💬 บทถอดความ (Transcript แยกผู้พูด)",
        "search_ph": "🔍 ค้นหาคำ เช่น Slack, วันศุกร์, มติ...",
        "search_empty": "ไม่พบข้อความที่ตรงกับคำค้นหา",
        # History Page
        "hist_heading": "📚 ประวัติการประชุมของคุณ",
        "hist_guest_title": "เข้าสู่ระบบเพื่อดูและบันทึกประวัติการประชุมย้อนหลัง",
        "hist_guest_desc": "เมื่อคุณเข้าสู่ระบบ ทุกการประชุมที่วิเคราะห์จะถูกบันทึกไว้ในบัญชีของคุณโดยอัตโนมัติ สามารถกลับมาเปิดดู แก้ไข และส่งออกใหม่ได้ตลอดเวลา",
        "hist_empty": "ยังไม่มีประวัติการประชุมที่บันทึกไว้ ลองกลับไปอัปโหลดไฟล์หรือรันโหมดจำลองได้เลยครับ",
        "hist_open_btn": "📂 เปิดดูผลลัพธ์",
        "hist_del_btn": "🗑️ ลบรายการ",
        "hist_deleted": "ลบรายการประชุมเรียบร้อยแล้ว",
        "hist_meta_fmt": "📅 {date} · 🤖 {pipeline} · 📋 {actions} งาน · อัปเดต {updated}",
        # Auth Page
        "auth_title": "🔐 บัญชีผู้ใช้ NEXUS AI",
        "auth_sub": "เข้าสู่ระบบหรือสมัครสมาชิกเพื่อบันทึกประวัติการประชุมย้อนหลัง",
        "auth_tab_login": "เข้าสู่ระบบ (Login)",
        "auth_tab_register": "สมัครสมาชิก (Register)",
        "lbl_username": "ชื่อผู้ใช้ (Username)",
        "lbl_display": "ชื่อที่แสดง (Display Name)",
        "lbl_password": "รหัสผ่าน (Password)",
        "lbl_confirm_pw": "ยืนยันรหัสผ่าน (Confirm Password)",
        "btn_do_login": "เข้าสู่ระบบ",
        "btn_do_register": "สร้างบัญชีสมาชิก",
        "btn_back_guest": "← กลับไปใช้งานโหมด Guest",
        "err_login_empty": "กรุณากรอกชื่อผู้ใช้และรหัสผ่าน",
        "err_login_fail": "ชื่อผู้ใช้หรือรหัสผ่านไม่ถูกต้อง",
        "ok_login": "เข้าสู่ระบบสำเร็จ! ยินดีต้อนรับ {name}",
        "err_reg_fields": "กรุณากรอกข้อมูลให้ครบทุกช่อง",
        "err_reg_pw_len": "รหัสผ่านต้องมีอย่างน้อย 6 ตัวอักษร",
        "err_reg_pw_match": "รหัสผ่านทั้งสองช่องไม่ตรงกัน",
        "err_reg_exists": "ชื่อผู้ใช้นี้ถูกใช้งานแล้ว กรุณาใช้ชื่ออื่น",
        "ok_register": "สมัครสมาชิกสำเร็จ! เข้าสู่ระบบให้อัตโนมัติแล้ว",
        "ok_logout": "ออกจากระบบเรียบร้อยแล้ว",
    },
    "en": {
        "nav_upload": "Home",
        "nav_result": "Latest Result",
        "nav_history": "History",
        "nav_login": "Login",
        "nav_logout": "Logout",
        "status_ready": "● AI Ready",
        "status_demo": "● Demo Mode",
        "lang_btn": "🌐 EN | ไทย",
        "guest_banner": "💡 You are using <b>Guest Mode</b> — transcribe and export right away, or sign in to automatically save your meeting history.",
        "hero_h1_1": "Convert Meeting Audio & Video",
        "hero_h1_pre": "into ",
        "hero_h1_accent": "Smart Minutes & Action Items",
        "hero_h1_post": " Online",
        "hero_sub": "Automatically transcribe, summarize key decisions, and extract action items in seconds",
        "tab_upload": "☁️ Local File",
        "tab_url": "🔗 Online Link",
        "tab_demo": "✨ Demo Mode",
        "upload_label": "Click to upload or drag and drop your audio/video file here",
        "file_selected": "Selected file:",
        "url_caption": "Paste a public meeting video or audio URL",
        "url_placeholder": "https://www.youtube.com/watch?v=... or Google Drive link",
        "import_btn": "Import",
        "import_toast": "Link imported! Click Transcribe & Summarize below.",
        "yt_detected": "✅ **YouTube URL** detected — ready for direct Gemini Video Understanding",
        "drive_detected": "✅ **Google Drive Link** detected — make sure sharing is set to *Anyone with the link*",
        "link_detected": "✅ Online link detected — ready to process",
        "demo_info": "📝 **Sample Meeting Mode (Sprint 2 — IT232):** Instantly test and demonstrate the workflow without uploading a file.",
        "demo_expander": "Preview sample transcript",
        "lang_select": "Language",
        "mode_heading": "**Transcription Mode**",
        "mode_fast": "Fast",
        "mode_balanced": "Balanced",
        "mode_accurate": "Accurate",
        "mode_selected": "Selected ✓",
        "mode_pick_prefix": "Select ",
        "adv_title": "Advanced Options",
        "opt_diarize": "Speaker Recognition",
        "opt_diarize_desc": "Automatically tag relevant speaker names throughout the transcript",
        "opt_attendees": "Attendees / Custom Glossary (Optional)",
        "opt_attendees_ph": "e.g., Beam (PM), Non (Dev), IT232",
        "opt_translate": "Transcribe to another language",
        "opt_translate_desc": "Translate speech directly from the source audio into your chosen target language",
        "opt_target_lang": "Select target language",
        "opt_denoise": "Audio Restoration",
        "opt_denoise_desc": "Reduce background noise and clarify speech (recommended for low-quality recordings only)",
        "cta_btn": "🚀 Transcribe & Summarize Meeting",
        "hint_caption": "Supports MP3, WAV, M4A, MP4, WEBM, OGG, MOV, MKV, plus YouTube & Google Drive links",
        "err_no_file": "Please upload an audio or video file first.",
        "err_no_url": "Please paste a YouTube or online media link first.",
        "err_no_key": "`GEMINI_API_KEY` is not configured in `.streamlit/secrets.toml`.",
        "steps_heading": "Transcribe and summarize meetings accurately in 3 simple steps",
        "step1_t": "Upload File or Paste Link",
        "step1_p": "Supports local audio/video files as well as public YouTube and Google Drive links",
        "step2_t": "AI Transcribe & Extract",
        "step2_p": "Choose Fast, Balanced, or Accurate mode with speaker tagging, translation, and action extraction",
        "step3_t": "Review & Notify Team",
        "step3_p": "Edit action items inline, then export Markdown/CSV reports or notify via Slack & Email",
        # Result Page
        "btn_back_upload": "← Back to Upload",
        "btn_reset_meeting": "🔄 New Meeting (Reset)",
        "btn_go_history": "📚 Meeting History",
        "edit_title_label": "Meeting Title (editable before export)",
        "saved_to_db": "💾 Auto-saved to your account history",
        "btn_save_history": "💾 Save to My History",
        "ok_saved_history": "Saved to your meeting history!",
        "no_result_title": "No analysis result in this session yet",
        "no_result_desc": "Upload an audio/video file or open a saved meeting from your History page.",
        "go_upload_now": "Go to Upload",
        "kpi_time": "⏱️ Total Time",
        "kpi_dec": "✅ Key Decisions",
        "kpi_act": "📋 Action Items",
        "kpi_top": "🏷️ Main Topics",
        "unit_item": "items",
        "unit_task": "tasks",
        "unit_topic": "topics",
        "sec_summary": "✨ Executive Summary",
        "sec_decisions": "✅ Key Decisions",
        "no_decisions": "No specific decisions recorded",
        "sec_actions": "#### 📋 Action Items (Click to edit, add, or delete rows — auto-synced)",
        "col_task": "Task",
        "col_owner": "Owner",
        "col_deadline": "Deadline",
        "col_priority": "Priority",
        "col_status": "Status",
        "sec_export": "#### 🚀 Export Report & Notify Team",
        "notify_exp": "⚙️ Slack / Email Notification Settings (Optional)",
        "btn_md": "📄 Export .MD",
        "btn_csv": "📊 Export .CSV",
        "btn_slack": "💬 Send Slack",
        "btn_email": "📧 Send Email",
        "warn_slack": "Please enter a Slack Webhook URL in the notification settings above.",
        "ok_slack": "Sent report to Slack!",
        "warn_email": "Please fill in all Email SMTP fields in the notification settings above.",
        "ok_email": "Email sent to {n} recipient(s)!",
        "sec_ask": "#### 🤖 Ask NEXUS AI about this meeting",
        "ask_ph": "e.g., Who is responsible for the Slack Webhook and what is the deadline?",
        "ask_btn": "Ask AI",
        "warn_q": "Please enter a question first.",
        "you_asked": "You asked:",
        "sec_transcript": "#### 💬 Speaker Transcript",
        "search_ph": "🔍 Search keywords in transcript...",
        "search_empty": "No matching transcript lines found",
        # History Page
        "hist_heading": "📚 Your Meeting History",
        "hist_guest_title": "Sign in to view and save your meeting history",
        "hist_guest_desc": "Once signed in, every analyzed meeting is automatically saved to your account so you can revisit, edit, and re-export anytime.",
        "hist_empty": "No saved meetings yet. Upload a file or try Demo Mode on the Home page!",
        "hist_open_btn": "📂 Open Result",
        "hist_del_btn": "🗑️ Delete",
        "hist_deleted": "Meeting deleted from history.",
        "hist_meta_fmt": "📅 {date} · 🤖 {pipeline} · 📋 {actions} tasks · Updated {updated}",
        # Auth Page
        "auth_title": "🔐 NEXUS AI Account",
        "auth_sub": "Sign in or register to automatically save your meeting history",
        "auth_tab_login": "Login",
        "auth_tab_register": "Register",
        "lbl_username": "Username",
        "lbl_display": "Display Name",
        "lbl_password": "Password",
        "lbl_confirm_pw": "Confirm Password",
        "btn_do_login": "Sign In",
        "btn_do_register": "Create Account",
        "btn_back_guest": "← Continue as Guest",
        "err_login_empty": "Please enter both username and password.",
        "err_login_fail": "Invalid username or password.",
        "ok_login": "Signed in! Welcome, {name}.",
        "err_reg_fields": "Please fill in all fields.",
        "err_reg_pw_len": "Password must be at least 6 characters.",
        "err_reg_pw_match": "Passwords do not match.",
        "err_reg_exists": "This username is already taken.",
        "ok_register": "Account created! You are now signed in.",
        "ok_logout": "Signed out successfully.",
    },
}

# ---------------------------------------------------------------------------
# Constants, Modes & Schemas
# ---------------------------------------------------------------------------
TBD = "ยังไม่ระบุ (TBD)"
ACTION_COLS = ["Task", "Owner", "Deadline", "Priority", "Status"]
AVATAR_COLORS = ["#3B82F6", "#0EA5E9", "#6366F1", "#10B981", "#F59E0B", "#EC4899"]

FALLBACK_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.6-flash",
    "gemini-3.8-flash",
    "gemini-4-hydrogen",
]

MIME_MAP = {
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".m4a": "audio/mp4",
    ".ogg": "audio/ogg",
    ".webm": "video/webm",
    ".mp4": "video/mp4",
    ".mov": "video/quicktime",
    ".mkv": "video/x-matroska",
    ".aac": "audio/aac",
}

MODE_SVGS = {
    "fast": '<svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor" xmlns="http://www.w3.org/2000/svg"><path d="M13 2L4.5 13.5H11.5L10.5 22L19.5 10.5H12.5L13 2Z"/></svg>',
    "balanced": '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" xmlns="http://www.w3.org/2000/svg"><circle cx="12" cy="12" r="9"/><path d="M12 3a4.5 4.5 0 0 0 0 9 4.5 4.5 0 0 1 0 9" fill="currentColor" stroke="none"/><circle cx="12" cy="7.5" r="1.4" fill="currentColor" stroke="none"/><circle cx="12" cy="16.5" r="1.4" fill="#FFFFFF" stroke="none"/></svg>',
    "accurate": '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" xmlns="http://www.w3.org/2000/svg"><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.8" fill="currentColor"/></svg>',
}

MODES = {
    "fast": {"svg": MODE_SVGS["fast"], "sub": "gemini-3.5-flash-lite", "model": "gemini-3.5-flash-lite"},
    "balanced": {"svg": MODE_SVGS["balanced"], "sub": "gemini-3.6-flash", "model": "gemini-3.6-flash"},
    "accurate": {"svg": MODE_SVGS["accurate"], "sub": "gemini-4-hydrogen", "model": "gemini-4-hydrogen"},
}

TARGET_LANGUAGES = [
    "ไทย (Thai + English)",
    "English",
    "日本語 (Japanese)",
    "中文 (Chinese - Mandarin)",
    "한국어 (Korean)",
    "Tiếng Việt (Vietnamese)",
    "Bahasa Indonesia (Indonesian)",
    "Bahasa Melayu (Malay)",
    "Français (French)",
    "Deutsch (German)",
    "Español (Spanish)",
    "Português (Portuguese)",
    "Italiano (Italian)",
    "Русский (Russian)",
    "العربية (Arabic)",
    "हिन्दी (Hindi)",
]
LANGUAGES = ["🌐 Auto-detect"] + TARGET_LANGUAGES


class ActionItem(BaseModel):
    task: str = Field(..., description="Clear, concise action item")
    owner: str = Field(..., description="Responsible person, or 'ยังไม่ระบุ (TBD)' if not stated")
    deadline: str = Field(..., description="Deadline, or 'ยังไม่ระบุ (TBD)' if not stated")
    priority: Literal["High", "Medium", "Low"] = Field(default="Medium")
    status: Literal["Pending", "In Progress", "Done"] = Field(default="Pending")


class MeetingMinutes(BaseModel):
    executive_summary: str = Field(..., description="3-5 sentence executive summary")
    key_decisions: List[str] = Field(default_factory=list, description="Key decisions agreed upon")
    topics_discussed: List[str] = Field(default_factory=list, description="3-5 main topics discussed")
    action_items: List[ActionItem] = Field(default_factory=list, description="Extracted action items")


SAMPLE_TRANSCRIPT = """[00:00] คุณบีม (PM): สวัสดีครับทุกคน วันนี้เราประชุม Sprint 2 ของโปรเจกต์ NEXUS AI วิชา IT232 เพื่อเช็กความคืบหน้าก่อนส่งอาจารย์นะครับ
[00:18] คุณนนท์ (Backend Dev): ฝั่ง Backend ตอนนี้ผมเชื่อม Gemini API พร้อมระบบสลับโมเดลและรองรับลิงก์ YouTube เสร็จแล้วครับ เหลือแค่ทดสอบส่งแจ้งเตือนเข้า Slack
[00:35] คุณบีม (PM): โอเคครับ นนท์ช่วยทดสอบส่ง Slack Webhook ให้เสร็จภายในวันพฤหัสบดีที่ 26 พฤศจิกายนนี้เลยนะ
[00:48] คุณนนท์ (Backend Dev): ได้ครับ เดี๋ยวผมจัดการให้ทันวันพฤหัสครับ
[00:56] คุณพลอย (UX/UI): ฝั่งหน้าเว็บ Streamlit พลอยปรับ UX ให้เรียบง่ายและใช้โทนสีฟ้าอ่อนพร้อมฟอนต์ Kanit และระบบบันทึกประวัติการประชุมเรียบร้อยแล้วค่ะ
[01:15] คุณบีม (PM): เยี่ยมเลยครับ เรื่องการวัดผล (System Validation) เราตกลงกันเลยนะว่าจะใช้ไฟล์เสียงประชุมจำลอง 3 คลิป คลิปละ 2-3 นาที เพื่อวัด Time Saved กับ Action Item Accuracy
[01:32] คุณพลอย (UX/UI): งั้นเดี๋ยวพลอยทำ Google Form เก็บ User Feedback จากเพื่อนๆ 5 คน แล้วส่งลิงก์ให้ทีมภายในเย็นวันศุกร์นี้ค่ะ
[01:46] คุณต้น (QA/Presenter): ส่วนผมจะทำสไลด์ Pitching 6 หน้า พร้อมวาด Workflow Diagram ให้เสร็จก่อนวันเสาร์เที่ยงนะครับ
[02:02] คุณบีม (PM): เยี่ยมมากครับ อ้อ แล้วอย่าลืม Deploy เว็บขึ้น Streamlit Community Cloud ด้วยนะครับ อันนี้เดี๋ยวค่อยนัดวันช่วยกันดูอีกที"""

SAMPLE_MINUTES = {
    "executive_summary": (
        "การประชุม Sprint 2 โครงงาน NEXUS AI (IT232) ติดตามความคืบหน้าก่อนส่งอาจารย์ "
        "ฝั่ง Backend เชื่อมต่อ Gemini API พร้อมรองรับลิงก์ YouTube เรียบร้อยแล้ว และฝั่ง UI ปรับโฉมใหม่พร้อมระบบบันทึกประวัติเสร็จสมบูรณ์ "
        "ที่ประชุมมีมติทดสอบวัดผลด้วยไฟล์เสียงจำลอง 3 คลิป และแบ่งงานด้าน Slack Webhook, แบบประเมินความพึงพอใจ, สไลด์นำเสนอ และการ Deploy"
    ),
    "key_decisions": [
        "ใช้ไฟล์เสียงประชุมจำลอง 3 คลิป (คลิปละ 2-3 นาที) เพื่อวัด Time Saved (%) และ Action Item Accuracy",
        "Deploy เว็บแอปขึ้น Streamlit Community Cloud พร้อมซ่อน API Key ไว้หลังบ้าน",
    ],
    "topics_discussed": [
        "ความคืบหน้า Backend (Gemini API + YouTube URL)",
        "การปรับโฉม UX/UI และระบบสมาชิก/ประวัติการประชุม",
        "แผนการทดสอบ System Validation",
        "การแบ่งงานก่อนวัน Pitching",
    ],
}

SAMPLE_ACTIONS = [
    {"Task": "ทดสอบระบบส่งแจ้งเตือนเข้า Slack Webhook", "Owner": "คุณนนท์ (Backend Dev)", "Deadline": "พฤหัสบดีที่ 26 พฤศจิกายน", "Priority": "High", "Status": "Pending"},
    {"Task": "สร้าง Google Form เก็บ User Feedback จากกลุ่มตัวอย่าง 5 คน", "Owner": "คุณพลอย (UX/UI)", "Deadline": "เย็นวันศุกร์", "Priority": "Medium", "Status": "Pending"},
    {"Task": "จัดทำสไลด์ Pitching 6 หน้า พร้อมวาด Workflow Diagram", "Owner": "คุณต้น (QA/Presenter)", "Deadline": "วันเสาร์ก่อนเที่ยง", "Priority": "High", "Status": "Pending"},
    {"Task": "Deploy เว็บขึ้น Streamlit Community Cloud", "Owner": TBD, "Deadline": TBD, "Priority": "Medium", "Status": "Pending"},
]

# ---------------------------------------------------------------------------
# SQLite Database & Auth Layer (nexus_ai.db)
# ---------------------------------------------------------------------------
def get_db_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_db_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                display_name TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS meetings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                meeting_date TEXT NOT NULL,
                transcript TEXT NOT NULL,
                minutes_json TEXT NOT NULL,
                action_items_json TEXT NOT NULL,
                meta_json TEXT NOT NULL,
                qa_history_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            )
            """
        )
        conn.commit()


def _hash_password(password: str, salt_bytes: bytes) -> str:
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt_bytes, 120_000)
    return dk.hex()


def register_user(username: str, display_name: str, password: str) -> tuple[bool, Optional[dict], str]:
    uname = username.strip().lower()
    dname = display_name.strip()
    if not uname or not dname or not password:
        return False, None, "err_reg_fields"
    if len(password) < 6:
        return False, None, "err_reg_pw_len"

    salt_bytes = os.urandom(16)
    pw_hash = _hash_password(password, salt_bytes)
    now_iso = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        with get_db_conn() as conn:
            cur = conn.execute(
                "INSERT INTO users (username, display_name, password_hash, salt, created_at) VALUES (?, ?, ?, ?, ?)",
                (uname, dname, pw_hash, salt_bytes.hex(), now_iso),
            )
            conn.commit()
            user_dict = {"id": cur.lastrowid, "username": uname, "display_name": dname}
            return True, user_dict, "ok_register"
    except sqlite3.IntegrityError:
        return False, None, "err_reg_exists"


def authenticate_user(username: str, password: str) -> Optional[dict]:
    uname = username.strip().lower()
    if not uname or not password:
        return None
    with get_db_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE username = ?", (uname,)).fetchone()
    if row is None:
        return None
    salt_bytes = bytes.fromhex(row["salt"])
    expected_hash = _hash_password(password, salt_bytes)
    if hmac.compare_digest(expected_hash, row["password_hash"]):
        return {"id": row["id"], "username": row["username"], "display_name": row["display_name"]}
    return None


def df_to_clean_records(df: pd.DataFrame) -> list[dict]:
    if df is None or df.empty:
        return []
    records = []
    for _, row in df.iterrows():
        rec = {}
        for col in ACTION_COLS:
            val = row.get(col, "")
            if pd.isna(val):
                val = ""
            rec[col] = str(val)
        if not rec["Priority"]:
            rec["Priority"] = "Medium"
        if not rec["Status"]:
            rec["Status"] = "Pending"
        records.append(rec)
    return records


def records_to_df(records: list[dict]) -> pd.DataFrame:
    if not records:
        return pd.DataFrame(columns=ACTION_COLS)
    df = pd.DataFrame(records)
    for col in ACTION_COLS:
        if col not in df.columns:
            df[col] = ""
    return df[ACTION_COLS]


def create_meeting_record(
    user_id: int,
    title: str,
    meeting_date: str,
    transcript: str,
    minutes_dict: dict,
    action_df: pd.DataFrame,
    meta: dict,
    qa_history: list[dict],
) -> int:
    now_iso = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_db_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO meetings (
                user_id, title, meeting_date, transcript,
                minutes_json, action_items_json, meta_json, qa_history_json,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                title,
                meeting_date,
                transcript,
                json.dumps(minutes_dict, ensure_ascii=False),
                json.dumps(df_to_clean_records(action_df), ensure_ascii=False),
                json.dumps(meta, ensure_ascii=False),
                json.dumps(qa_history, ensure_ascii=False),
                now_iso,
                now_iso,
            ),
        )
        conn.commit()
        return int(cur.lastrowid)


def update_meeting_record(
    meeting_id: int,
    user_id: int,
    title: str,
    action_df: pd.DataFrame,
    meta: dict,
    qa_history: list[dict],
) -> None:
    now_iso = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_db_conn() as conn:
        conn.execute(
            """
            UPDATE meetings
            SET title = ?, action_items_json = ?, meta_json = ?, qa_history_json = ?, updated_at = ?
            WHERE id = ? AND user_id = ?
            """,
            (
                title,
                json.dumps(df_to_clean_records(action_df), ensure_ascii=False),
                json.dumps(meta, ensure_ascii=False),
                json.dumps(qa_history, ensure_ascii=False),
                now_iso,
                meeting_id,
                user_id,
            ),
        )
        conn.commit()


def list_user_meetings(user_id: int) -> list[dict]:
    with get_db_conn() as conn:
        rows = conn.execute(
            "SELECT id, title, meeting_date, action_items_json, meta_json, updated_at FROM meetings WHERE user_id = ? ORDER BY updated_at DESC, id DESC",
            (user_id,),
        ).fetchall()
    out = []
    for r in rows:
        try:
            actions = json.loads(r["action_items_json"])
        except Exception:
            actions = []
        try:
            meta = json.loads(r["meta_json"])
        except Exception:
            meta = {}
        out.append(
            {
                "id": r["id"],
                "title": r["title"],
                "meeting_date": r["meeting_date"],
                "action_count": len(actions),
                "pipeline": meta.get("stt", "-"),
                "updated_at": r["updated_at"],
            }
        )
    return out


def get_meeting_by_id(meeting_id: int, user_id: int) -> Optional[dict]:
    with get_db_conn() as conn:
        r = conn.execute(
            "SELECT * FROM meetings WHERE id = ? AND user_id = ?",
            (meeting_id, user_id),
        ).fetchone()
    if r is None:
        return None
    return {
        "id": r["id"],
        "title": r["title"],
        "meeting_date": r["meeting_date"],
        "transcript": r["transcript"],
        "minutes_dict": json.loads(r["minutes_json"]),
        "action_df": records_to_df(json.loads(r["action_items_json"])),
        "meta": json.loads(r["meta_json"]),
        "qa_history": json.loads(r["qa_history_json"]),
    }


def delete_meeting_record(meeting_id: int, user_id: int) -> None:
    with get_db_conn() as conn:
        conn.execute("DELETE FROM meetings WHERE id = ? AND user_id = ?", (meeting_id, user_id))
        conn.commit()


# ---------------------------------------------------------------------------
# App Helpers & State
# ---------------------------------------------------------------------------
def get_backend_key(name: str) -> str:
    try:
        val = st.secrets.get(name, "")
        if val:
            return str(val).strip()
    except Exception:
        pass
    return os.environ.get(name, "").strip()


def init_state() -> None:
    defaults = {
        "ui_lang": "th",
        "current_page": "upload",  # upload | result | history | auth
        "current_user": None,
        "active_meeting_id": None,
        "editor_version": 0,
        "source_tab": "upload",
        "selected_mode": "balanced",
        "url_input": "",
        "transcript": "",
        "minutes_dict": None,
        "action_df": None,
        "meta": {},
        "qa_history": [],
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def persist_active_meeting() -> None:
    """Sync current title, action_df, meta, and qa_history back to SQLite if logged in."""
    user = st.session_state.current_user
    mid = st.session_state.active_meeting_id
    if user and mid and st.session_state.action_df is not None:
        title = st.session_state.meta.get("title", "NEXUS AI Meeting")
        update_meeting_record(
            meeting_id=mid,
            user_id=user["id"],
            title=title,
            action_df=st.session_state.action_df,
            meta=st.session_state.meta,
            qa_history=st.session_state.qa_history,
        )


def reset_current_meeting() -> None:
    st.session_state.active_meeting_id = None
    st.session_state.transcript = ""
    st.session_state.minutes_dict = None
    st.session_state.action_df = None
    st.session_state.meta = {}
    st.session_state.qa_history = []
    st.session_state.editor_version += 1


def is_youtube_url(url: str) -> bool:
    u = url.strip().lower()
    return ("youtube.com/watch" in u) or ("youtu.be/" in u) or ("youtube.com/shorts/" in u) or ("youtube.com/live/" in u)


def normalize_online_download_url(url: str) -> str:
    u = url.strip()
    m = re.search(r"drive\.google\.com/file/d/([a-zA-Z0-9_-]+)", u)
    if m:
        return f"https://drive.google.com/uc?export=download&id={m.group(1)}"
    m2 = re.search(r"drive\.google\.com/open\?id=([a-zA-Z0-9_-]+)", u)
    if m2:
        return f"https://drive.google.com/uc?export=download&id={m2.group(1)}"
    if "dropbox.com" in u and "dl=0" in u:
        return u.replace("dl=0", "dl=1")
    return u


def parse_transcript_lines(transcript: str) -> list[dict]:
    entries = []
    p1 = re.compile(r"^\[(\d{1,2}:\d{2}(?::\d{2})?)\]\s*([^:]{1,45}):\s*(.+)$")
    p2 = re.compile(r"^\[(\d{1,2}:\d{2}(?::\d{2})?)\]\s*(.+)$")
    for raw in transcript.splitlines():
        line = raw.strip()
        if not line:
            continue
        m = p1.match(line)
        if m:
            entries.append({"time": m.group(1), "speaker": m.group(2).strip(), "text": m.group(3).strip()})
        elif (m2 := p2.match(line)):
            entries.append({"time": m2.group(1), "speaker": "Speaker", "text": m2.group(2).strip()})
        else:
            entries.append({"time": "--:--", "speaker": "Transcript", "text": line})
    return entries


def speaker_color(name: str) -> str:
    return AVATAR_COLORS[sum(ord(c) for c in name) % len(AVATAR_COLORS)]


# ---------------------------------------------------------------------------
# AI Engine (Auto-Retry + Multi-Model Fallback catching 503, 429, 404, NOT_FOUND)
# ---------------------------------------------------------------------------
def _call_with_fallback(primary_model: str, fn, status_cb=None):
    candidates = [primary_model] + [m for m in FALLBACK_MODELS if m != primary_model]
    last_err = None
    for idx, model_id in enumerate(candidates):
        attempts = 2 if idx == 0 else 1
        for attempt in range(attempts):
            try:
                return fn(model_id), model_id
            except Exception as exc:
                last_err = exc
                err_str = str(exc)
                err_low = err_str.lower()
                is_not_found = ("404" in err_str) or ("NOT_FOUND" in err_str) or ("not found" in err_low)
                is_transient = (
                    ("503" in err_str)
                    or ("UNAVAILABLE" in err_str)
                    or ("429" in err_str)
                    or ("high demand" in err_low)
                )
                if is_not_found:
                    if status_cb and idx + 1 < len(candidates):
                        status_cb(f"⚠️ `{model_id}` unavailable (404/NOT_FOUND) — switching to `{candidates[idx + 1]}`...")
                    break
                if is_transient:
                    if attempt + 1 < attempts:
                        if status_cb:
                            status_cb(f"⏳ `{model_id}` high demand (503/429) — retrying...")
                        time.sleep(2)
                        continue
                    if status_cb and idx + 1 < len(candidates):
                        status_cb(f"⚠️ `{model_id}` busy (503/429) — switching to `{candidates[idx + 1]}`...")
                    break
                raise
    raise last_err


def build_stt_prompt(
    lang_label: str,
    diarize: bool,
    attendees: str,
    translate_on: bool,
    target_lang: str,
    denoise: bool,
) -> str:
    if "Auto-detect" in lang_label:
        rules = [
            "- Automatically detect the spoken language(s) in the audio/video "
            "(including code-switching such as Thai + English) and transcribe accurately in the original spoken language(s)."
        ]
    else:
        rules = [f"- Source language: {lang_label}"]
    if diarize:
        rules.append("- Perform speaker diarization and label every turn: [MM:SS] Speaker Name or Speaker 1: text")
        if attendees.strip():
            rules.append(f"- Attendee names / custom glossary hints: {attendees.strip()}")
    else:
        rules.append("- Format one line per segment: [MM:SS] spoken text")
    if translate_on:
        rules.append(f"- Translate the transcript directly into natural **{target_lang}**.")
    if denoise:
        rules.append("- Audio restoration mode: focus on primary speech, filter background noise and filler disfluencies while preserving full meaning.")
    rules.append(
        "- Write clean, natural spoken text in the source language. "
        "NEVER insert stray numbers (like '1'), random symbols, or token separators between words."
    )
    return (
        "Transcribe the meeting speech accurately and completely.\n"
        + "\n".join(rules)
        + "\nDo not invent unspoken content. Output ONLY the transcript."
    )


def transcribe_from_bytes(
    file_bytes: bytes,
    filename: str,
    api_key: str,
    model_name: str,
    prompt: str,
    status_cb=None,
) -> tuple[str, str]:
    client = genai.Client(api_key=api_key)
    ext = (Path(filename).suffix or ".mp3").lower()
    mime_type = MIME_MAP.get(ext, "audio/mpeg")

    if len(file_bytes) <= 18 * 1024 * 1024:
        media_part = types.Part.from_bytes(data=file_bytes, mime_type=mime_type)

        def _run_inline(mid: str) -> str:
            resp = client.models.generate_content(
                model=mid,
                contents=[media_part, prompt],
                config=types.GenerateContentConfig(temperature=0.1),
            )
            return (resp.text or "").strip()

        return _call_with_fallback(model_name, _run_inline, status_cb=status_cb)

    tmp_path: Optional[str] = None
    remote_file = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
            tmp.write(file_bytes)
            tmp_path = tmp.name
        remote_file = client.files.upload(file=tmp_path, config=types.UploadFileConfig(mime_type=mime_type))
        while getattr(remote_file.state, "name", "") == "PROCESSING":
            time.sleep(2)
            remote_file = client.files.get(name=remote_file.name)
        if getattr(remote_file.state, "name", "") == "FAILED":
            raise RuntimeError("Gemini Files API failed to process this file.")

        def _run_file(mid: str) -> str:
            resp = client.models.generate_content(
                model=mid,
                contents=[remote_file, prompt],
                config=types.GenerateContentConfig(temperature=0.1),
            )
            return (resp.text or "").strip()

        return _call_with_fallback(model_name, _run_file, status_cb=status_cb)
    finally:
        if remote_file is not None:
            try:
                client.files.delete(name=remote_file.name)
            except Exception:
                pass
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except Exception:
                pass


def transcribe_from_url(
    url: str,
    api_key: str,
    model_name: str,
    prompt: str,
    status_cb=None,
) -> tuple[str, str]:
    clean_url = url.strip()
    client = genai.Client(api_key=api_key)

    if is_youtube_url(clean_url):
        if status_cb:
            status_cb("📺 YouTube URL detected — processing via Gemini Video Understanding...")

        def _run_yt(mid: str) -> str:
            resp = client.models.generate_content(
                model=mid,
                contents=types.Content(
                    parts=[
                        types.Part(file_data=types.FileData(file_uri=clean_url)),
                        types.Part(text=prompt),
                    ]
                ),
                config=types.GenerateContentConfig(temperature=0.1),
            )
            return (resp.text or "").strip()

        return _call_with_fallback(model_name, _run_yt, status_cb=status_cb)

    dl_url = normalize_online_download_url(clean_url)
    if status_cb:
        status_cb("🌐 Downloading media from online link...")
    resp = requests.get(dl_url, timeout=45, allow_redirects=True)
    if resp.status_code != 200:
        raise RuntimeError(f"Download failed (HTTP {resp.status_code}). Ensure the link is public.")

    ctype = resp.headers.get("Content-Type", "").lower()
    if "text/html" in ctype:
        raise RuntimeError("Link returned an HTML page instead of media. Ensure Google Drive is shared publicly.")

    ext = Path(urlparse(dl_url).path).suffix.lower()
    if ext not in MIME_MAP:
        if "mp4" in ctype or "video" in ctype:
            ext = ".mp4"
        elif "wav" in ctype:
            ext = ".wav"
        elif "ogg" in ctype:
            ext = ".ogg"
        elif "webm" in ctype:
            ext = ".webm"
        else:
            ext = ".mp3"

    return transcribe_from_bytes(
        resp.content, f"online_media{ext}", api_key, model_name, prompt, status_cb=status_cb
    )


def extract_minutes_gemini(
    transcript: str,
    api_key: str,
    model_name: str,
    attendees: str,
    translate_on: bool,
    target_lang: str,
    ui_lang: str,
    status_cb=None,
) -> tuple[MeetingMinutes, str]:
    client = genai.Client(api_key=api_key)
    out_lang = target_lang if translate_on else ("English" if ui_lang == "en" else "ภาษาไทย (หรือภาษาเดียวกับบทสนทนา)")
    tbd_val = "TBD" if ui_lang == "en" else TBD
    system_instruction = f"""You are a Senior Meeting Analyst specializing in meeting minutes and action item extraction.
Rules:
1. Write the executive summary, decisions, topics, and action items in {out_lang}.
2. Never hallucinate or invent details not stated in the transcript.
3. If owner is not mentioned, set owner to "{tbd_val}".
4. If deadline is not mentioned, set deadline to "{tbd_val}".
5. Respect provided attendee names and glossary terms."""

    few_shot = """### Few-Shot Example
Transcript:
[00:05] Beam: We decided to switch the database to PostgreSQL.
[00:15] May: Got it, I will update the ER Diagram and push to GitHub by Wednesday.
[00:25] Beam: We also need a budget slide deck, we'll assign someone later.
JSON:
{"executive_summary":"The team decided to migrate to PostgreSQL, assigned the ER Diagram update to May, and noted a pending budget slide deck.","key_decisions":["Switch primary database to PostgreSQL"],"topics_discussed":["Database Migration","ER Diagram Update"],"action_items":[{"task":"Update ER Diagram and push to GitHub","owner":"May","deadline":"Wednesday","priority":"High","status":"Pending"},{"task":"Prepare budget slide deck","owner":"TBD","deadline":"TBD","priority":"Medium","status":"Pending"}]}"""

    prompt = f"""{few_shot}

### Additional Context
- Attendees / Custom Glossary: {attendees or "None"}

### Transcript
{transcript}"""

    def _run_extract(mid: str) -> MeetingMinutes:
        resp = client.models.generate_content(
            model=mid,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                response_mime_type="application/json",
                response_schema=MeetingMinutes,
                temperature=0.2,
            ),
        )
        if getattr(resp, "parsed", None) is not None:
            return resp.parsed
        raw = (resp.text or "").strip()
        if raw.startswith("```"):
            raw = raw.strip("`").replace("json\n", "", 1).strip()
        return MeetingMinutes.model_validate(json.loads(raw))

    return _call_with_fallback(model_name, _run_extract, status_cb=status_cb)


def ask_meeting_ai(question: str, transcript: str, api_key: str, model_name: str) -> str:
    client = genai.Client(api_key=api_key)
    prompt = f"""You are NEXUS AI Assistant. Answer the user's question strictly based on the meeting transcript below. Reply in the same language as the user's question. If not mentioned in the transcript, state that clearly.

### Meeting Transcript
{transcript}

### Question
{question}"""

    def _run_qa(mid: str) -> str:
        resp = client.models.generate_content(
            model=mid,
            contents=prompt,
            config=types.GenerateContentConfig(temperature=0.2),
        )
        return (resp.text or "Unable to generate answer.").strip()

    ans, _ = _call_with_fallback(model_name, _run_qa)
    return ans


def build_markdown_report(meta: dict, m_dict: dict, edited_df: pd.DataFrame) -> str:
    decisions_md = "\n".join([f"- {d}" for d in m_dict.get("key_decisions", [])]) or "- -"
    topics_md = "\n".join([f"- {t}" for t in m_dict.get("topics_discussed", [])]) or "- -"
    rows_md = [
        "| Task | Owner | Deadline | Priority | Status |",
        "| :--- | :--- | :--- | :---: | :---: |",
    ]
    for r in df_to_clean_records(edited_df):
        task = r["Task"].replace("|", "/").strip()
        if not task:
            continue
        rows_md.append(
            f"| {task} | {r['Owner'].replace('|', '/')} | {r['Deadline'].replace('|', '/')} | {r['Priority']} | {r['Status']} |"
        )
    return f"""# Meeting Minutes: {meta.get('title', 'NEXUS AI')}

- **Date:** {meta.get('date', '-')}
- **AI Pipeline:** `{meta.get('stt', '-')}` → `{meta.get('llm', '-')}` ({meta.get('total_time', 0):.2f}s)

## 1. Executive Summary
{m_dict.get('executive_summary', '')}

## 2. Main Topics
{topics_md}

## 3. Key Decisions
{decisions_md}

## 4. Action Items
{chr(10).join(rows_md)}
"""


def send_slack(webhook_url: str, meta: dict, m_dict: dict, edited_df: pd.DataFrame) -> None:
    dec = "\n".join([f"• {d}" for d in m_dict.get("key_decisions", [])]) or "• -"
    acts = []
    for i, r in enumerate(df_to_clean_records(edited_df), 1):
        task = r["Task"].strip()
        if not task:
            continue
        acts.append(
            f"{i}. *[{r['Priority']}]* {task} — 👤 {r['Owner'] or TBD} | 📅 {r['Deadline'] or TBD} (`{r['Status']}`)"
        )
    text = (
        f"🎙️ *NEXUS AI: {meta.get('title', 'Meeting Minutes')}* ({meta.get('date', '-')})\n\n"
        f"*📌 Summary:*\n{m_dict.get('executive_summary', '')}\n\n"
        f"*✅ Key Decisions:*\n{dec}\n\n"
        f"*📋 Action Items:*\n" + ("\n".join(acts) if acts else "• None")
    )
    resp = requests.post(webhook_url.strip(), json={"text": text}, timeout=10)
    if resp.status_code != 200:
        raise RuntimeError(f"Slack returned HTTP {resp.status_code}: {resp.text}")


def send_email(sender: str, app_password: str, recipients_raw: str, subject: str, body: str) -> int:
    recipients = [e.strip() for e in recipients_raw.split(",") if e.strip()]
    if not recipients:
        raise ValueError("Please enter at least one recipient email.")
    msg = EmailMessage()
    msg["From"] = sender.strip()
    msg["To"] = ", ".join(recipients)
    msg["Subject"] = subject
    msg.set_content(body)
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=15) as server:
        server.login(sender.strip(), app_password.strip())
        server.send_message(msg)
    return len(recipients)


# ---------------------------------------------------------------------------
# Bootstrap DB, State, Language & Backend Keys
# ---------------------------------------------------------------------------
init_db()
init_state()

lang = st.session_state.ui_lang
T = I18N[lang]
GEMINI_API_KEY = get_backend_key("GEMINI_API_KEY")
DEFAULT_SLACK_WEBHOOK = get_backend_key("SLACK_WEBHOOK_URL")
ai_connected = bool(GEMINI_API_KEY)
logo_b64 = load_logo_b64()

# ---------------------------------------------------------------------------
# Top Multi-View Navbar (Clean Text Links + Clickable Logo Home + Separated Right Auth)
# ---------------------------------------------------------------------------
status_cls = "status-pill" if ai_connected else "status-pill demo"
status_txt = T["status_ready"] if ai_connected else T["status_demo"]
cur_page = st.session_state.current_page
cur_user = st.session_state.current_user

if logo_b64:
    st.markdown(
        f'<style>'
        f'div.st-key-brand_home_btn div.stButton > button::before {{'
        f'  content: ""; display: inline-block; width: 34px; height: 34px;'
        f'  border-radius: 9px; flex-shrink: 0;'
        f'  background-image: url("data:image/png;base64,{logo_b64}");'
        f'  background-size: contain; background-repeat: no-repeat; background-position: center;'
        f'}}'
        f'</style>',
        unsafe_allow_html=True,
    )

with st.container(border=True, key="top_navbar_card"):
    if cur_user:
        c_brand, c_sp, c_n2, c_n3, c_stat, c_lang, c_user, c_auth = st.columns(
            [1.85, 0.25, 1.15, 1.35, 1.05, 1.1, 1.15, 1.15], vertical_alignment="center"
        )
    else:
        c_brand, c_sp, c_n2, c_n3, c_stat, c_lang, c_auth = st.columns(
            [1.95, 0.55, 1.2, 1.4, 1.1, 1.15, 1.2], vertical_alignment="center"
        )
        c_user = None

    with c_brand:
        if st.button("NEXUS AI", key="brand_home_btn", type="tertiary", use_container_width=False):
            st.session_state.current_page = "upload"
            st.rerun()

    with c_n2:
        if st.button(
            T["nav_result"],
            key="nav_btn_result",
            type="primary" if cur_page == "result" else "tertiary",
            use_container_width=True,
        ):
            st.session_state.current_page = "result"
            st.rerun()

    with c_n3:
        if st.button(
            T["nav_history"],
            key="nav_btn_history",
            type="primary" if cur_page == "history" else "tertiary",
            use_container_width=True,
        ):
            st.session_state.current_page = "history"
            st.rerun()

    with c_stat:
        st.markdown(
            f'<div style="display:flex;justify-content:center;align-items:center;width:100%;"><span class="{status_cls}">{status_txt}</span></div>',
            unsafe_allow_html=True,
        )

    with c_lang:
        if st.button(T["lang_btn"], key="toggle_ui_lang", type="secondary", use_container_width=True):
            st.session_state.ui_lang = "en" if st.session_state.ui_lang == "th" else "th"
            st.rerun()

    if cur_user and c_user is not None:
        with c_user:
            short_name = html.escape(cur_user["display_name"][:14])
            st.markdown(
                f'<div style="display:flex;justify-content:center;align-items:center;width:100%;"><span class="user-pill">👤 {short_name}</span></div>',
                unsafe_allow_html=True,
            )
        with c_auth:
            if st.button(T["nav_logout"], key="nav_btn_logout", type="secondary", use_container_width=True):
                st.session_state.current_user = None
                reset_current_meeting()
                st.session_state.current_page = "upload"
                st.toast(T["ok_logout"], icon="👋")
                st.rerun()
    else:
        with c_auth:
            if st.button(T["nav_login"], key="nav_btn_login", type="secondary", use_container_width=True):
                st.session_state.current_page = "auth"
                st.rerun()


# ===========================================================================
# PAGE 1: UPLOAD / HOME (`upload`)
# ===========================================================================
def render_upload_page() -> None:
    if not st.session_state.current_user:
        st.markdown(f'<div class="guest-banner">{T["guest_banner"]}</div>', unsafe_allow_html=True)

    st.markdown(
        f'<div class="hero-title">'
        f'<h1>{T["hero_h1_1"]}<br/>{T["hero_h1_pre"]}<span class="accent">{T["hero_h1_accent"]}</span>{T["hero_h1_post"]}</h1>'
        f'<p>{T["hero_sub"]}</p>'
        f'</div>',
        unsafe_allow_html=True,
    )

    _, center_col, _ = st.columns([0.6, 2.6, 0.6])
    with center_col:
        p1, p2, p3 = st.columns([1.15, 1.15, 0.9], gap="small")
        with p1:
            if st.button(
                T["tab_upload"],
                type="primary" if st.session_state.source_tab == "upload" else "secondary",
                use_container_width=True,
            ):
                st.session_state.source_tab = "upload"
                st.rerun()
        with p2:
            if st.button(
                T["tab_url"],
                type="primary" if st.session_state.source_tab == "url" else "secondary",
                use_container_width=True,
            ):
                st.session_state.source_tab = "url"
                st.rerun()
        with p3:
            if st.button(
                T["tab_demo"],
                type="primary" if st.session_state.source_tab == "demo" else "secondary",
                use_container_width=True,
            ):
                st.session_state.source_tab = "demo"
                st.rerun()

        st.write("")

        with st.container(border=True, key="main_upload_card"):
            uploaded_file = None
            online_url = ""

            if st.session_state.source_tab == "upload":
                uploaded_file = st.file_uploader(
                    T["upload_label"],
                    type=["mp3", "wav", "m4a", "mp4", "webm", "ogg", "mov", "mkv", "aac"],
                )
                if uploaded_file is not None:
                    mb = uploaded_file.size / (1024 * 1024)
                    st.caption(f"{T['file_selected']} **{uploaded_file.name}** ({mb:.2f} MB)")

            elif st.session_state.source_tab == "url":
                st.markdown(
                    '<div class="platform-row">'
                    '<span class="plat-badge">▶️ YouTube</span>'
                    '<span class="plat-badge">📁 Google Drive</span>'
                    '<span class="plat-badge">📦 Dropbox</span>'
                    '<span class="plat-badge">🔗 Direct MP3 / MP4</span>'
                    '</div>',
                    unsafe_allow_html=True,
                )
                st.caption(T["url_caption"])
                u_col, btn_col = st.columns([3.4, 1], gap="small")
                with u_col:
                    online_url = st.text_input(
                        "URL",
                        value=st.session_state.url_input,
                        placeholder=T["url_placeholder"],
                        label_visibility="collapsed",
                    )
                with btn_col:
                    if st.button(T["import_btn"], use_container_width=True):
                        st.session_state.url_input = online_url.strip()
                        if st.session_state.url_input:
                            st.toast(T["import_toast"], icon="🔗")
                if online_url.strip():
                    st.session_state.url_input = online_url.strip()
                    if is_youtube_url(online_url):
                        st.caption(T["yt_detected"])
                    elif "drive.google.com" in online_url:
                        st.caption(T["drive_detected"])
                    else:
                        st.caption(T["link_detected"])
            else:
                st.info(T["demo_info"])
                with st.expander(T["demo_expander"], expanded=False):
                    st.text(SAMPLE_TRANSCRIPT)

            lang_label = st.selectbox(T["lang_select"], LANGUAGES, index=0)

            st.markdown(T["mode_heading"])
            mode_labels = {"fast": T["mode_fast"], "balanced": T["mode_balanced"], "accurate": T["mode_accurate"]}
            m_cols = st.columns(3, gap="small")
            for col, key in zip(m_cols, ["fast", "balanced", "accurate"]):
                m = MODES[key]
                m_title = mode_labels[key]
                is_sel = st.session_state.selected_mode == key
                with col:
                    st.markdown(
                        f'<div class="mode-box {"selected" if is_sel else ""}">'
                        f'<div class="mode-icon-badge">{m["svg"]}</div>'
                        f'<div class="mode-name">{m_title}</div>'
                        f'<div class="mode-sub">{m["sub"]}</div>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )
                    if st.button(
                        T["mode_selected"] if is_sel else f"{T['mode_pick_prefix']}{m_title}",
                        key=f"mode_btn_{key}",
                        use_container_width=True,
                    ):
                        st.session_state.selected_mode = key
                        st.rerun()

            with st.expander(T["adv_title"], expanded=False):
                opt_diarize = st.checkbox(T["opt_diarize"], value=True)
                st.markdown(f'<div class="opt-desc">{T["opt_diarize_desc"]}</div>', unsafe_allow_html=True)
                attendees_hint = ""
                if opt_diarize:
                    attendees_hint = st.text_input(T["opt_attendees"], placeholder=T["opt_attendees_ph"])

                opt_translate = st.checkbox(T["opt_translate"], value=False)
                st.markdown(f'<div class="opt-desc">{T["opt_translate_desc"]}</div>', unsafe_allow_html=True)
                target_lang = TARGET_LANGUAGES[0]
                if opt_translate:
                    target_lang = st.selectbox(T["opt_target_lang"], TARGET_LANGUAGES, index=1 if lang == "th" else 0)

                opt_denoise = st.checkbox(T["opt_denoise"], value=False)
                st.markdown(f'<div class="opt-desc">{T["opt_denoise_desc"]}</div>', unsafe_allow_html=True)

            st.write("")
            _, b2, _ = st.columns([0.4, 2.2, 0.4])
            with b2:
                run_clicked = st.button(T["cta_btn"], type="primary", use_container_width=True)

            st.markdown(f'<div class="hint-caption">{T["hint_caption"]}</div>', unsafe_allow_html=True)

            if run_clicked:
                mode_cfg = MODES[st.session_state.selected_mode]
                chosen_model = mode_cfg["model"]
                src_tab = st.session_state.source_tab
                active_url = st.session_state.url_input.strip()

                if src_tab == "upload" and uploaded_file is None:
                    st.error(T["err_no_file"])
                elif src_tab == "url" and not active_url:
                    st.error(T["err_no_url"])
                elif src_tab == "demo" and not GEMINI_API_KEY:
                    with st.status("Demo Mode...", expanded=True) as status:
                        time.sleep(0.4)
                        title_auto = "IT232 Sprint 2 (Demo)"
                        m_date = date.today().strftime("%d/%m/%Y")
                        df_actions = records_to_df(SAMPLE_ACTIONS)
                        meta = {
                            "title": title_auto,
                            "date": m_date,
                            "stt": f"{mode_labels[st.session_state.selected_mode]} ({chosen_model}) [Demo]",
                            "llm": f"{chosen_model} [Demo]",
                            "total_time": 3.45,
                        }
                        st.session_state.transcript = SAMPLE_TRANSCRIPT
                        st.session_state.minutes_dict = SAMPLE_MINUTES
                        st.session_state.action_df = df_actions
                        st.session_state.meta = meta
                        st.session_state.qa_history = []
                        st.session_state.editor_version += 1
                        if st.session_state.current_user:
                            st.session_state.active_meeting_id = create_meeting_record(
                                user_id=st.session_state.current_user["id"],
                                title=title_auto,
                                meeting_date=m_date,
                                transcript=SAMPLE_TRANSCRIPT,
                                minutes_dict=SAMPLE_MINUTES,
                                action_df=df_actions,
                                meta=meta,
                                qa_history=[],
                            )
                        else:
                            st.session_state.active_meeting_id = None
                        st.session_state.current_page = "result"
                        status.update(label="Done!", state="complete", expanded=False)
                    st.rerun()
                elif not GEMINI_API_KEY:
                    st.warning(T["err_no_key"])
                else:
                    with st.status("Processing with AI...", expanded=True) as status:
                        try:
                            stt_prompt = build_stt_prompt(
                                lang_label=lang_label,
                                diarize=opt_diarize,
                                attendees=attendees_hint,
                                translate_on=opt_translate,
                                target_lang=target_lang,
                                denoise=opt_denoise,
                            )
                            t0 = time.perf_counter()

                            if src_tab == "upload":
                                status.write(f"🎧 Step 1/2: Transcribing with **{chosen_model}**...")
                                transcript_txt, actual_stt = transcribe_from_bytes(
                                    uploaded_file.getvalue(),
                                    uploaded_file.name,
                                    GEMINI_API_KEY,
                                    chosen_model,
                                    stt_prompt,
                                    status_cb=status.write,
                                )
                                title_auto = Path(uploaded_file.name).stem
                            elif src_tab == "url":
                                status.write(f"🔗 Step 1/2: Transcribing URL with **{chosen_model}**...")
                                transcript_txt, actual_stt = transcribe_from_url(
                                    active_url,
                                    GEMINI_API_KEY,
                                    chosen_model,
                                    stt_prompt,
                                    status_cb=status.write,
                                )
                                title_auto = "Online Video / Audio Meeting"
                            else:
                                status.write("📝 Using sample transcript...")
                                transcript_txt = SAMPLE_TRANSCRIPT
                                actual_stt = "Sample Demo"
                                title_auto = "IT232 Sprint 2 Progress Sync"

                            stt_elapsed = round(time.perf_counter() - t0, 2)

                            status.write(f"🧠 Step 2/2: Extracting minutes & action items with **{chosen_model}**...")
                            t1 = time.perf_counter()
                            minutes_obj, actual_llm = extract_minutes_gemini(
                                transcript=transcript_txt,
                                api_key=GEMINI_API_KEY,
                                model_name=chosen_model,
                                attendees=attendees_hint,
                                translate_on=opt_translate,
                                target_lang=target_lang,
                                ui_lang=lang,
                                status_cb=status.write,
                            )
                            llm_elapsed = round(time.perf_counter() - t1, 2)

                            m_dict = {
                                "executive_summary": minutes_obj.executive_summary,
                                "key_decisions": minutes_obj.key_decisions,
                                "topics_discussed": minutes_obj.topics_discussed,
                            }
                            tbd_val = "TBD" if lang == "en" else TBD
                            rows = [
                                {
                                    "Task": a.task,
                                    "Owner": a.owner,
                                    "Deadline": a.deadline,
                                    "Priority": a.priority,
                                    "Status": a.status,
                                }
                                for a in minutes_obj.action_items
                            ] or [{"Task": "No action items found" if lang == "en" else "ไม่มีงานที่ต้องทำต่อ", "Owner": tbd_val, "Deadline": tbd_val, "Priority": "Low", "Status": "Pending"}]
                            df_actions = records_to_df(rows)
                            m_date = date.today().strftime("%d/%m/%Y")
                            meta = {
                                "title": title_auto,
                                "date": m_date,
                                "stt": f"{mode_labels[st.session_state.selected_mode]} ({actual_stt})",
                                "llm": actual_llm,
                                "total_time": round(stt_elapsed + llm_elapsed, 2),
                            }

                            st.session_state.transcript = transcript_txt
                            st.session_state.minutes_dict = m_dict
                            st.session_state.action_df = df_actions
                            st.session_state.meta = meta
                            st.session_state.qa_history = []
                            st.session_state.editor_version += 1

                            if st.session_state.current_user:
                                st.session_state.active_meeting_id = create_meeting_record(
                                    user_id=st.session_state.current_user["id"],
                                    title=title_auto,
                                    meeting_date=m_date,
                                    transcript=transcript_txt,
                                    minutes_dict=m_dict,
                                    action_df=df_actions,
                                    meta=meta,
                                    qa_history=[],
                                )
                            else:
                                st.session_state.active_meeting_id = None

                            st.session_state.current_page = "result"
                            status.update(label=f"Completed in {meta['total_time']:.2f}s!", state="complete", expanded=False)
                            st.rerun()
                        except Exception as exc:
                            status.update(label="Processing failed", state="error")
                            st.error(f"{exc.__class__.__name__}: {exc}")

    # 3 Simple Steps below card
    st.markdown(
        f'<div class="steps-heading">{T["steps_heading"]}</div>'
        f'<div class="step-grid">'
        f'<div class="step-item"><div class="step-circle">1</div><h4>{T["step1_t"]}</h4><p>{T["step1_p"]}</p></div>'
        f'<div class="step-item"><div class="step-circle">2</div><h4>{T["step2_t"]}</h4><p>{T["step2_p"]}</p></div>'
        f'<div class="step-item"><div class="step-circle">3</div><h4>{T["step3_t"]}</h4><p>{T["step3_p"]}</p></div>'
        f'</div>',
        unsafe_allow_html=True,
    )


# ===========================================================================
# PAGE 2: ANALYSIS RESULT (`result`)
# ===========================================================================
def render_result_page() -> None:
    if st.session_state.minutes_dict is None or st.session_state.action_df is None:
        st.markdown(
            f'<div class="glass-card" style="text-align:center; padding: 2.5rem 1.5rem;">'
            f'<h3>📓 {T["no_result_title"]}</h3>'
            f'<p>{T["no_result_desc"]}</p>'
            f'</div>',
            unsafe_allow_html=True,
        )
        _, bcol, _ = st.columns([1.2, 1, 1.2])
        with bcol:
            if st.button(T["go_upload_now"], type="primary", use_container_width=True):
                st.session_state.current_page = "upload"
                st.rerun()
        return

    meta = st.session_state.meta
    m_dict = st.session_state.minutes_dict

    # Top Action Bar
    ab1, ab2, ab3 = st.columns([1.15, 1.35, 1.15], gap="small")
    with ab1:
        if st.button(T["btn_back_upload"], use_container_width=True):
            st.session_state.current_page = "upload"
            st.rerun()
    with ab2:
        if st.button(T["btn_reset_meeting"], use_container_width=True):
            reset_current_meeting()
            st.session_state.current_page = "upload"
            st.rerun()
    with ab3:
        if st.button(T["btn_go_history"], use_container_width=True):
            st.session_state.current_page = "history"
            st.rerun()

    st.write("")

    # Editable Meeting Title (syncs immediately to session_state & SQLite)
    t_col, info_col = st.columns([2.2, 1.2], vertical_alignment="bottom")
    with t_col:
        cur_title = meta.get("title", "NEXUS AI Meeting")
        new_title = st.text_input(
            T["edit_title_label"],
            value=cur_title,
            key=f"edit_title_v{st.session_state.editor_version}",
        )
        if new_title.strip() and new_title.strip() != cur_title:
            st.session_state.meta["title"] = new_title.strip()
            persist_active_meeting()
            st.rerun()
    with info_col:
        if st.session_state.current_user and st.session_state.active_meeting_id:
            st.caption(T["saved_to_db"])
        elif st.session_state.current_user and st.session_state.active_meeting_id is None:
            if st.button(T["btn_save_history"], key="btn_save_guest_to_history", type="primary", use_container_width=True):
                new_mid = create_meeting_record(
                    user_id=st.session_state.current_user["id"],
                    title=st.session_state.meta.get("title", "NEXUS AI Meeting"),
                    meeting_date=st.session_state.meta.get("date", date.today().strftime("%d/%m/%Y")),
                    transcript=st.session_state.transcript,
                    minutes_dict=st.session_state.minutes_dict,
                    action_df=st.session_state.action_df,
                    meta=st.session_state.meta,
                    qa_history=st.session_state.qa_history,
                )
                st.session_state.active_meeting_id = new_mid
                st.toast(T["ok_saved_history"], icon="💾")
                st.rerun()
        else:
            st.caption(f"📅 {meta.get('date', '-')} · `{meta.get('llm', '-')}`")

    st.caption(
        f"📅 {meta.get('date', '-')} · Pipeline: `{meta.get('stt', '-')}` → `{meta.get('llm', '-')}` · "
        f"{meta.get('total_time', 0):.2f}s"
    )

    # KPI Row (live-synced with st.session_state.action_df)
    valid_actions_count = len([r for r in df_to_clean_records(st.session_state.action_df) if r["Task"].strip()])
    k1, k2, k3, k4 = st.columns(4)
    k1.metric(T["kpi_time"], f"{meta.get('total_time', 0):.2f}s")
    k2.metric(T["kpi_dec"], f"{len(m_dict.get('key_decisions', []))} {T['unit_item']}")
    k3.metric(T["kpi_act"], f"{valid_actions_count} {T['unit_task']}")
    k4.metric(T["kpi_top"], f"{len(m_dict.get('topics_discussed', []))} {T['unit_topic']}")

    st.write("")
    # --- LAYER 1: Top 2 Columns (Summary & Decisions | Speaker Transcript) ---
    col_left, col_right = st.columns([1.35, 1.0], gap="large")

    with col_left:
        topics_html = "".join(
            [f'<span class="tag-pill">#{html.escape(t)}</span>' for t in m_dict.get("topics_discussed", [])]
        )
        decisions_html = (
            "".join([f"<li>{html.escape(d)}</li>" for d in m_dict.get("key_decisions", [])])
            or f"<li>{T['no_decisions']}</li>"
        )
        st.markdown(
            f'<div class="glass-card"><h3>{T["sec_summary"]}</h3>'
            f'<p>{html.escape(m_dict.get("executive_summary", ""))}</p>'
            f'<div style="margin-top:0.55rem;">{topics_html}</div></div>'
            f'<div class="glass-card"><h3>{T["sec_decisions"]}</h3><ul>{decisions_html}</ul></div>',
            unsafe_allow_html=True,
        )

    with col_right:
        st.markdown(T["sec_transcript"])
        search_q = st.text_input("Search", placeholder=T["search_ph"], label_visibility="collapsed")
        entries = parse_transcript_lines(st.session_state.transcript)
        if search_q.strip():
            ql = search_q.strip().lower()
            entries = [e for e in entries if ql in e["text"].lower() or ql in e["speaker"].lower()]

        if not entries:
            st.caption(T["search_empty"])
        else:
            bubbles = []
            for e in entries:
                spk = e["speaker"]
                initials = (spk.replace("คุณ", "").strip()[:2] or "SP").upper()
                bg = speaker_color(spk)
                bubbles.append(
                    f'<div class="t-bubble">'
                    f'<div class="t-head">'
                    f'<span class="t-speaker"><span class="t-avatar" style="background:{bg};">{html.escape(initials)}</span>{html.escape(spk)}</span>'
                    f'<span class="t-time">{html.escape(e["time"])}</span>'
                    f'</div>'
                    f'<p class="t-text">{html.escape(e["text"])}</p>'
                    f'</div>'
                )
            st.markdown(f'<div class="transcript-scroll">{"".join(bubbles)}</div>', unsafe_allow_html=True)

    # --- LAYER 2: Full-Width 100% (Action Items, Export & Notify, Ask AI) ---
    st.write("")
    st.markdown(T["sec_actions"])
    edited_df = st.data_editor(
        st.session_state.action_df,
        num_rows="dynamic",
        use_container_width=True,
        hide_index=True,
        column_config={
            "Task": st.column_config.TextColumn(T["col_task"], width="large", required=True),
            "Owner": st.column_config.TextColumn(T["col_owner"], width="medium"),
            "Deadline": st.column_config.TextColumn(T["col_deadline"], width="medium"),
            "Priority": st.column_config.SelectboxColumn(T["col_priority"], options=["High", "Medium", "Low"]),
            "Status": st.column_config.SelectboxColumn(T["col_status"], options=["Pending", "In Progress", "Done"]),
        },
        key=f"action_editor_v{st.session_state.editor_version}",
    )

    if df_to_clean_records(edited_df) != df_to_clean_records(st.session_state.action_df):
        st.session_state.action_df = records_to_df(df_to_clean_records(edited_df))
        persist_active_meeting()
        st.rerun()

    st.markdown(T["sec_export"])
    md_report = build_markdown_report(st.session_state.meta, m_dict, st.session_state.action_df)
    csv_bytes = st.session_state.action_df.to_csv(index=False).encode("utf-8-sig")

    with st.expander(T["notify_exp"], expanded=False):
        slack_webhook = st.text_input(
            "Slack Incoming Webhook URL",
            value=DEFAULT_SLACK_WEBHOOK,
            type="password",
            placeholder="https://hooks.slack.com/services/...",
        )
        em1, em2, em3 = st.columns(3)
        with em1:
            smtp_sender = st.text_input("Gmail Sender", placeholder="you@gmail.com")
        with em2:
            smtp_password = st.text_input("App Password", type="password")
        with em3:
            smtp_recipients = st.text_input("Recipient Emails", placeholder="team@gmail.com")

    e1, e2, e3, e4 = st.columns(4)
    with e1:
        st.download_button(
            T["btn_md"],
            data=md_report.encode("utf-8"),
            file_name=f"meeting_minutes_{datetime.now().strftime('%Y%m%d')}.md",
            mime="text/markdown",
            use_container_width=True,
        )
    with e2:
        st.download_button(
            T["btn_csv"],
            data=csv_bytes,
            file_name=f"action_items_{datetime.now().strftime('%Y%m%d')}.csv",
            mime="text/csv",
            use_container_width=True,
        )
    with e3:
        if st.button(T["btn_slack"], type="primary", use_container_width=True):
            if not slack_webhook.strip():
                st.warning(T["warn_slack"])
            else:
                try:
                    send_slack(slack_webhook, st.session_state.meta, m_dict, st.session_state.action_df)
                    st.success(T["ok_slack"])
                except Exception as exc:
                    st.error(f"Slack error: {exc}")
    with e4:
        if st.button(T["btn_email"], use_container_width=True):
            if not (smtp_sender.strip() and smtp_password.strip() and smtp_recipients.strip()):
                st.warning(T["warn_email"])
            else:
                try:
                    n = send_email(
                        smtp_sender,
                        smtp_password,
                        smtp_recipients,
                        f"[NEXUS AI] {st.session_state.meta.get('title', 'Meeting Minutes')}",
                        md_report,
                    )
                    st.success(T["ok_email"].format(n=n))
                except Exception as exc:
                    st.error(f"Email error: {exc}")

    st.markdown(T["sec_ask"])
    with st.container(border=True):
        q_txt = st.text_input("Ask", placeholder=T["ask_ph"], label_visibility="collapsed")
        if st.button(T["ask_btn"], use_container_width=True):
            if not q_txt.strip():
                st.warning(T["warn_q"])
            elif not GEMINI_API_KEY:
                st.info(T["err_no_key"])
            else:
                try:
                    with st.spinner("Thinking..."):
                        ans = ask_meeting_ai(
                            q_txt.strip(),
                            st.session_state.transcript,
                            GEMINI_API_KEY,
                            MODES[st.session_state.selected_mode]["model"],
                        )
                    st.session_state.qa_history.append({"q": q_txt.strip(), "a": ans})
                    persist_active_meeting()
                    st.rerun()
                except Exception as exc:
                    st.error(f"Ask AI error: {exc}")

        for qa_idx, item in enumerate(reversed(st.session_state.qa_history)):
            st.markdown(f"**{T['you_asked']}** {item['q']}")
            with st.container(border=True, key=f"qa_ans_{qa_idx}"):
                st.markdown(item["a"])


# ===========================================================================
# PAGE 3: MEETING HISTORY (`history`)
# ===========================================================================
def render_history_page() -> None:
    st.markdown(f"## {T['hist_heading']}")

    if not st.session_state.current_user:
        st.markdown(
            f'<div class="glass-card" style="text-align:center; padding: 2.2rem 1.5rem;">'
            f'<h3>🔐 {T["hist_guest_title"]}</h3>'
            f'<p>{T["hist_guest_desc"]}</p>'
            f'</div>',
            unsafe_allow_html=True,
        )
        _, bcol, _ = st.columns([1.2, 1, 1.2])
        with bcol:
            if st.button(f"🔐 {T['nav_login']}", type="primary", use_container_width=True):
                st.session_state.current_page = "auth"
                st.rerun()
        return

    user_id = st.session_state.current_user["id"]
    meetings = list_user_meetings(user_id)

    if not meetings:
        st.info(T["hist_empty"])
        if st.button(T["go_upload_now"], type="primary"):
            st.session_state.current_page = "upload"
            st.rerun()
        return

    for item in meetings:
        with st.container(border=True):
            c_info, c_open, c_del = st.columns([4.2, 1.15, 0.95], vertical_alignment="center")
            with c_info:
                meta_line = T["hist_meta_fmt"].format(
                    date=item["meeting_date"],
                    pipeline=item["pipeline"],
                    actions=item["action_count"],
                    updated=item["updated_at"],
                )
                st.markdown(
                    f'<div class="history-title">📝 {html.escape(item["title"])}</div>'
                    f'<div class="history-meta">{html.escape(meta_line)}</div>',
                    unsafe_allow_html=True,
                )
            with c_open:
                if st.button(T["hist_open_btn"], key=f"open_m_{item['id']}", type="primary", use_container_width=True):
                    loaded = get_meeting_by_id(item["id"], user_id)
                    if loaded:
                        st.session_state.active_meeting_id = loaded["id"]
                        st.session_state.transcript = loaded["transcript"]
                        st.session_state.minutes_dict = loaded["minutes_dict"]
                        st.session_state.action_df = loaded["action_df"]
                        st.session_state.meta = loaded["meta"]
                        st.session_state.meta["title"] = loaded["title"]
                        st.session_state.qa_history = loaded["qa_history"]
                        st.session_state.editor_version += 1
                        st.session_state.current_page = "result"
                        st.rerun()
            with c_del:
                if st.button(T["hist_del_btn"], key=f"del_m_{item['id']}", type="secondary", use_container_width=True):
                    delete_meeting_record(item["id"], user_id)
                    if st.session_state.active_meeting_id == item["id"]:
                        st.session_state.active_meeting_id = None
                    st.toast(T["hist_deleted"], icon="🗑️")
                    st.rerun()


# ===========================================================================
# PAGE 4: LOGIN & REGISTER (`auth`)
# ===========================================================================
def render_auth_page() -> None:
    _, mid, _ = st.columns([1.0, 1.8, 1.0])
    with mid:
        st.markdown(
            f'<div class="hero-title" style="margin-top:0.3rem;">'
            f'<h1 style="font-size:1.85rem;">{T["auth_title"]}</h1>'
            f'<p>{T["auth_sub"]}</p>'
            f'</div>',
            unsafe_allow_html=True,
        )
        with st.container(border=True, key="auth_card"):
            tab_in, tab_reg = st.tabs([T["auth_tab_login"], T["auth_tab_register"]])

            with tab_in:
                with st.form("login_form"):
                    in_user = st.text_input(T["lbl_username"], placeholder="username")
                    in_pw = st.text_input(T["lbl_password"], type="password")
                    sub_in = st.form_submit_button(T["btn_do_login"], type="primary", use_container_width=True)
                if sub_in:
                    if not in_user.strip() or not in_pw:
                        st.error(T["err_login_empty"])
                    else:
                        user_obj = authenticate_user(in_user, in_pw)
                        if user_obj is None:
                            st.error(T["err_login_fail"])
                        else:
                            st.session_state.current_user = user_obj
                            st.session_state.current_page = "upload"
                            st.toast(T["ok_login"].format(name=user_obj["display_name"]), icon="✅")
                            st.rerun()

            with tab_reg:
                with st.form("register_form"):
                    reg_user = st.text_input(T["lbl_username"], placeholder="e.g. beam_it232")
                    reg_name = st.text_input(T["lbl_display"], placeholder="e.g. คุณบีม")
                    reg_pw = st.text_input(T["lbl_password"], type="password")
                    reg_pw2 = st.text_input(T["lbl_confirm_pw"], type="password")
                    sub_reg = st.form_submit_button(T["btn_do_register"], type="primary", use_container_width=True)
                if sub_reg:
                    if not reg_user.strip() or not reg_name.strip() or not reg_pw or not reg_pw2:
                        st.error(T["err_reg_fields"])
                    elif reg_pw != reg_pw2:
                        st.error(T["err_reg_pw_match"])
                    else:
                        ok, user_obj, msg_key = register_user(reg_user, reg_name, reg_pw)
                        if not ok:
                            st.error(T[msg_key])
                        else:
                            st.session_state.current_user = user_obj
                            st.session_state.current_page = "upload"
                            st.toast(T["ok_register"], icon="🎉")
                            st.rerun()

        st.write("")
        if st.button(T["btn_back_guest"], use_container_width=True):
            st.session_state.current_page = "upload"
            st.rerun()


# ---------------------------------------------------------------------------
# Page Router & Footer
# ---------------------------------------------------------------------------
if cur_page == "result":
    render_result_page()
elif cur_page == "history":
    render_history_page()
elif cur_page == "auth":
    render_auth_page()
else:
    render_upload_page()

st.markdown(
    '<p class="footer-note">NEXUS AI (v15.5) · Powered by Gemini 3.5 Flash-Lite · Gemini 3.6 Flash · Gemini 4 Hydrogen</p>',
    unsafe_allow_html=True,
)