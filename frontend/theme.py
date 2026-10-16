import streamlit as st

def configure_page():
    st.set_page_config(
        page_title="MELLO BOT · Automation intelligence",
        page_icon=":material/auto_awesome:",
        layout="wide",
    )

    st.markdown(
        """
        <style>
        .stApp { background: radial-gradient(circle at 78% -10%, #123c5c 0, #07131f 34rem); }
        [data-testid="stSidebar"] { background: #06101a; border-right: 1px solid #17344a; }
        [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p { color: #9ab4c8; }
        .mello-mark { display:flex; align-items:center; gap:.7rem; margin:.4rem 0 2.4rem; }
        .mello-mark-icon { width:2.25rem; height:2.25rem; display:grid; place-items:center; border-radius:.7rem; background:linear-gradient(135deg,#2f9bff,#49c5b6); color:#04111c; font-weight:800; }
        .mello-mark-title { color:#f2f8fc; font-weight:750; letter-spacing:.02em; font-size:1.1rem; }
        .mello-mark-subtitle { color:#6f8da5; font-size:.72rem; }
        .hero { padding: 3.6rem 0 2.2rem; max-width: 900px; }
        .eyebrow { color:#63b7ff; text-transform:uppercase; letter-spacing:.16em; font-size:.72rem; font-weight:700; }
        .hero h1 { font-size:clamp(2.8rem, 7vw, 5.7rem); line-height:.98; margin:.7rem 0 1rem; color:#f5fbff; letter-spacing:-.04em; }
        .hero p { color:#9ab4c8; font-size:1.15rem; max-width:650px; line-height:1.55; }
        .section-kicker { color:#6f8da5; text-transform:uppercase; letter-spacing:.12em; font-size:.72rem; font-weight:700; }
        .metric-card { padding:1.05rem 1.1rem; min-height:112px; border:1px solid #1c3b52; border-radius:12px; background:linear-gradient(145deg,#0d2435,#0a1a28); }
        .metric-label { color:#7f9bb0; font-size:.78rem; }
        .metric-value { color:#f5fbff; font-size:1.75rem; font-weight:700; margin-top:.35rem; }
        .metric-note { color:#55c4ae; font-size:.75rem; margin-top:.35rem; }
        .step-card { padding:1.1rem; min-height:150px; border:1px solid #1c3b52; border-radius:12px; background:#0a1a28; }
        .step-number { color:#2f9bff; font-size:.78rem; font-weight:800; }
        .step-title { color:#eff8ff; font-weight:700; margin:.7rem 0 .35rem; }
        .step-copy { color:#7894a8; font-size:.86rem; line-height:1.4; }
        .project-card { padding:1.2rem; border:1px solid #1c3b52; border-radius:12px; background:linear-gradient(145deg,#0d2435,#0a1a28); min-height:190px; }
        .project-title { color:#f2f8fc; font-size:1.05rem; font-weight:700; }
        .project-meta { color:#7894a8; font-size:.82rem; margin:.45rem 0 1rem; }
        .status-dot { color:#55c4ae; }
        @media (max-width: 700px) { .hero { padding-top:2rem; } .hero h1 { font-size:3rem; } }
        </style>
        """,
        unsafe_allow_html=True,
    )
