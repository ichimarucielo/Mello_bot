import streamlit as st


def configure_page() -> None:
    st.set_page_config(
        page_title="ValidaAI · Inteligência que valida",
        page_icon=":material/auto_awesome:",
        layout="wide",
    )

    st.markdown(
        """
        <style>
        :root {
            --va-navy: #071d3b;
            --va-blue: #0759c7;
            --va-cyan: #08b8dc;
            --va-ink: #102a43;
            --va-muted: #61758b;
            --va-border: #dce7f2;
        }
        .stApp {
            background:
                radial-gradient(ellipse at 82% 0%, rgba(12, 174, 222, .10), transparent 34rem),
                linear-gradient(180deg, #f8fbff 0%, #f1f6fc 100%);
        }
        [data-testid="stHeader"] { background: transparent; }
        [data-testid="stMainBlockContainer"] { padding-top: 2.2rem; padding-bottom: 4rem; }
        [data-testid="stSidebar"] {
            background:
                radial-gradient(ellipse at 15% 0%, rgba(11, 150, 231, .23), transparent 24rem),
                linear-gradient(175deg, #09284f 0%, #061a36 65%, #07162c 100%);
            border-right: 1px solid rgba(133, 190, 235, .18);
        }
        [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p { color: #b7cce1; }
        [data-testid="stSidebar"] [data-testid="stRadio"] label { color: #dbe9f7; }
        [data-testid="stSidebar"] [data-testid="stRadio"] label:hover { color: white; }
        [data-testid="stSidebar"] hr { border-color: rgba(179, 212, 242, .17); }
        .va-brand { display:flex; align-items:center; gap:.82rem; padding:.45rem .15rem; margin:.1rem 0 2.2rem; }
        .va-mark {
            width:2.8rem; height:2.8rem; display:grid; place-items:center;
            border:1px solid rgba(255,255,255,.55); border-radius:1rem;
            color:#fff; font-size:1.04rem; font-weight:850; letter-spacing:-.08em;
            background:linear-gradient(145deg,#36d2e8 0%,#1386e4 48%,#2554d8 100%);
            box-shadow:0 8px 26px rgba(0,157,235,.28), inset 0 1px 0 rgba(255,255,255,.4);
        }
        .va-brand-name { color:#fff; font-size:1.24rem; font-weight:800; letter-spacing:-.045em; }
        .va-brand-name span { color:#55d5ea; }
        .va-brand-subtitle { color:#9db7d2; font-size:.69rem; letter-spacing:.11em; text-transform:uppercase; margin-top:.08rem; }
        [data-testid="stSidebar"] [data-testid="stRadio"] > label { color:#7f9fbe; font-size:.7rem; font-weight:800; letter-spacing:.12em; text-transform:uppercase; }
        [data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] { gap:.28rem; }
        [data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] label {
            padding:.58rem .72rem; border-radius:.72rem; transition:background .18s ease, transform .18s ease;
        }
        [data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] label:has(input:checked) {
            background:linear-gradient(90deg,rgba(16,157,224,.24),rgba(22,99,194,.13));
            box-shadow:inset 2px 0 #32c8e4;
        }
        [data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] label:hover { background:rgba(255,255,255,.07); }
        .va-sidebar-foot { color:#7794b3; font-size:.72rem; letter-spacing:.05em; }
        .va-hero {
            position:relative; overflow:hidden; padding:2.4rem 2.6rem; margin:.15rem 0 1.65rem;
            border:1px solid rgba(255,255,255,.76); border-radius:1.6rem;
            background:
                radial-gradient(circle at 87% 45%, rgba(34,203,231,.26), transparent 14rem),
                radial-gradient(circle at 95% 0%, rgba(81,130,255,.18), transparent 22rem),
                linear-gradient(120deg,#fff 5%,#f5faff 54%,#eaf6ff 100%);
            box-shadow:0 20px 55px rgba(21,68,118,.08), inset 0 1px 0 white;
        }
        .va-hero:after {
            content:""; position:absolute; width:19rem; height:19rem; right:-3rem; top:-7rem;
            border:1px solid rgba(0,139,210,.16); border-radius:50%;
            box-shadow:0 0 0 1.8rem rgba(0,139,210,.045),0 0 0 3.6rem rgba(0,139,210,.035),
                       0 0 0 5.4rem rgba(0,139,210,.025);
        }
        .va-hero-content { position:relative; z-index:1; max-width:790px; }
        .va-eyebrow,.eyebrow {
            color:#0878bf; text-transform:uppercase; letter-spacing:.16em;
            font-size:.69rem; font-weight:800;
        }
        .va-hero h1 {
            color:var(--va-navy); font-size:clamp(2.35rem,5vw,4.35rem); line-height:1.02;
            letter-spacing:-.065em; margin:.9rem 0 .85rem; max-width:800px;
        }
        .va-hero p { color:#526d86; font-size:1.05rem; line-height:1.65; max-width:660px; margin:0; }
        .va-page-hero { margin:.25rem 0 1.6rem; padding:.15rem 0 .35rem; }
        .va-page-hero h1 { color:var(--va-navy); font-size:clamp(2rem,4vw,3rem); letter-spacing:-.055em; margin:.35rem 0 .35rem; }
        .va-page-hero p { color:var(--va-muted); font-size:.98rem; margin:0; }
        .section-kicker { color:#58718b; text-transform:uppercase; letter-spacing:.14em; font-size:.7rem; font-weight:800; margin:0 0 .8rem; }
        .va-prompt-shell,.metric-card,.project-card,.step-card {
            border:1px solid var(--va-border); border-radius:1.1rem;
            background:rgba(255,255,255,.86); box-shadow:0 10px 28px rgba(27,65,108,.045);
        }
        .va-prompt-shell { padding:1.25rem 1.35rem .7rem; }
        .metric-card { padding:1rem 1.15rem; min-height:115px; }
        .metric-label { color:#698097; font-size:.75rem; font-weight:700; letter-spacing:.04em; }
        .metric-value { color:var(--va-navy); font-size:1.85rem; font-weight:800; margin-top:.3rem; letter-spacing:-.045em; }
        .metric-note { color:#008eaa; font-size:.73rem; font-weight:650; margin-top:.25rem; }
        .step-card { padding:1.15rem; min-height:145px; }
        .step-number { color:#068bc5; font-size:.75rem; font-weight:850; letter-spacing:.12em; }
        .step-title { color:var(--va-navy); font-weight:750; margin:.7rem 0 .35rem; }
        .step-copy { color:#637b91; font-size:.84rem; line-height:1.5; }
        .project-card { padding:1.2rem; min-height:185px; margin-bottom:.75rem; }
        .project-title { color:var(--va-navy); font-size:1.05rem; font-weight:800; }
        .project-meta { color:#688097; font-size:.82rem; margin:.48rem 0 .85rem; line-height:1.45; }
        .status-dot { color:#12a98b; }
        .va-cert-hero {
            position:relative; overflow:hidden; padding:2rem 2.2rem; margin:.4rem 0 1.4rem;
            border:1px solid rgba(255,255,255,.55); border-radius:1.25rem;
            background:
                radial-gradient(circle at 88% 40%,rgba(27,198,225,.28),transparent 13rem),
                linear-gradient(115deg,#071d3b 0%,#0b3970 62%,#087bb4 100%);
            color:#fff; box-shadow:0 18px 42px rgba(7,38,77,.18);
        }
        .va-cert-hero.va-cert-review {
            background:
                radial-gradient(circle at 88% 40%,rgba(255,206,117,.25),transparent 13rem),
                linear-gradient(115deg,#071d3b 0%,#174b78 62%,#a56b20 100%);
        }
        .va-cert-hero.va-cert-rejected {
            background:
                radial-gradient(circle at 88% 40%,rgba(255,150,150,.22),transparent 13rem),
                linear-gradient(115deg,#071d3b 0%,#46334f 62%,#a33f50 100%);
        }
        .va-cert-orbit {
            position:absolute; width:15rem; height:15rem; top:-7rem; right:-2rem;
            border:1px solid rgba(255,255,255,.22); border-radius:50%;
            box-shadow:0 0 0 1.5rem rgba(255,255,255,.045),0 0 0 3rem rgba(255,255,255,.03);
        }
        .va-cert-kicker { color:#75e5f1; font-size:.68rem; font-weight:850; letter-spacing:.18em; }
        .va-cert-title { position:relative; margin:.8rem 0 .25rem; font-size:clamp(1.7rem,3vw,2.4rem); font-weight:850; letter-spacing:-.055em; }
        .va-cert-project { color:#d5e9f8; font-size:1rem; }
        .va-cert-status {
            position:absolute; top:1.4rem; right:1.5rem; display:flex; align-items:center; gap:.5rem;
            padding:.52rem .82rem; border:1px solid rgba(255,255,255,.28); border-radius:99px;
            background:rgba(255,255,255,.12); color:#fff; font-size:.76rem; font-weight:800;
        }
        .va-cert-status span { width:.48rem; height:.48rem; border-radius:50%; background:#4be0b2; box-shadow:0 0 12px rgba(75,224,178,.8); }
        .va-cert-review .va-cert-status span { background:#ffd26e; box-shadow:0 0 12px rgba(255,210,110,.75); }
        .va-cert-rejected .va-cert-status span { background:#ff8b98; box-shadow:0 0 12px rgba(255,139,152,.75); }
        [data-testid="stVerticalBlockBorderWrapper"] { border-color:var(--va-border); border-radius:1rem; background:rgba(255,255,255,.74); }
        .stButton > button,.stDownloadButton > button {
            border-radius:.75rem; font-weight:700; min-height:2.65rem;
            transition:transform .16s ease, box-shadow .16s ease;
        }
        .stButton > button:hover,.stDownloadButton > button:hover { transform:translateY(-1px); box-shadow:0 8px 20px rgba(0,93,177,.13); }
        [data-testid="stDataFrame"],[data-testid="stDataEditor"] { border:1px solid var(--va-border); border-radius:.9rem; overflow:hidden; }
        [data-testid="stFileUploader"] section { border-radius:.9rem; background:rgba(255,255,255,.72); }
        h2,h3 { color:var(--va-navy); letter-spacing:-.035em; }
        .cp-welcome { text-align:center; padding:2.7rem 1rem 1.1rem; max-width:900px; margin:auto; }
        .cp-orb { width:66px; height:66px; margin:0 auto 1.3rem; display:grid; place-items:center;
            color:white; font-weight:850; font-size:1.35rem; border-radius:22px;
            background:linear-gradient(135deg,#064ccb,#08b8dc); box-shadow:0 12px 36px #078dcc30; }
        .cp-welcome h1 { font-size:clamp(2rem,4.7vw,3.9rem); line-height:1.12; letter-spacing:-.055em; margin:.7rem 0; }
        .cp-welcome p { color:#61758b; font-size:1.08rem; line-height:1.6; margin:.6rem auto; max-width:640px; }
        .cp-kicker { color:#0878bf; text-transform:uppercase; letter-spacing:.14em; font-weight:800; font-size:.7rem; }
        .cp-section { margin:1.4rem 0 .8rem; color:#60788f; font-weight:750; font-size:.72rem; letter-spacing:.1em; text-transform:uppercase; }
        .cp-context { display:flex; align-items:center; gap:.65rem; padding:.6rem .9rem; width:fit-content;
            border:1px solid #cee5f5; border-radius:99px; background:#f0f8ff; color:#26618e; font-size:.78rem; margin:.6rem 0 1.1rem; }
        .cp-context:before { content:''; width:7px; height:7px; border-radius:50%; background:#08a6b5; }
        .cp-file { padding:.6rem 0 .3rem; }
        .cp-file-name { color:#153c5c; font-weight:750; font-size:.9rem; overflow-wrap:anywhere; }
        .cp-file-meta { color:#6a8094; font-size:.76rem; margin-top:.25rem; }
        .cp-steps { display:flex; gap:.5rem; flex-wrap:wrap; margin:1rem 0 1.7rem; }
        .cp-step { padding:.48rem .85rem; border-radius:99px; color:#7890a5; background:#edf2f7;
            border:1px solid #e0e9f2; font-size:.75rem; font-weight:700; }
        .cp-step.done { color:#087c6d; background:#e9f8f3; border-color:#beeadd; }
        .cp-step.active { color:#0759c7; background:#edf5ff; border-color:#b9d6f4; }
        [data-testid="stChatMessage"] { border:1px solid #e0eaf4; border-radius:1.1rem; background:#fff;
            box-shadow:0 6px 24px #123e6a04; padding:1.1rem 1.2rem; margin:.8rem 0; }
        [data-testid="stChatMessage"] p { line-height:1.65; }
        [data-testid="stChatInput"] { border:1px solid #c9e0f4; border-radius:1rem; box-shadow:0 6px 24px #125db20d; }
        [data-testid="stChatInput"] textarea { min-height:3.2rem; }
        [data-testid="stFileUploader"] section { border:1px dashed #bbd4eb; padding:.8rem; }
        [data-testid="stStatusWidget"] { border-radius:1rem; }
        @media (prefers-reduced-motion: reduce) { * { transition:none!important; animation:none!important; } }
        @media (max-width: 700px) {
            [data-testid="stMainBlockContainer"] { padding-top:1.2rem; }
            .va-hero { padding:1.65rem 1.35rem; border-radius:1.2rem; }
            .va-hero h1 { font-size:2.55rem; }
            .va-cert-hero { padding:1.5rem 1.25rem; }
            .va-cert-status { position:relative; top:auto; right:auto; display:inline-flex; margin-top:.85rem; }
            .cp-welcome { padding:1.5rem .25rem .8rem; }
            .cp-steps { gap:.35rem; }
            .cp-step { font-size:.68rem; padding:.4rem .6rem; }
            [data-testid="stChatMessage"] { padding:.85rem; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
