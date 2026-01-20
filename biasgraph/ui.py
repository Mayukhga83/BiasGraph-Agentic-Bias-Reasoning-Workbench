from __future__ import annotations

import html
from typing import Iterable

import streamlit as st

from biasgraph.schemas import ModelAuditResult


APP_CSS = """
<style>
    .block-container {
        padding-top: 2.2rem;
        padding-bottom: 4rem;
        max-width: 1480px;
    }
    [data-testid="stSidebar"] {
        background: #F7F8FC;
        border-right: 1px solid #E6E8F0;
    }
    [data-testid="stSidebar"] .block-container {
        padding-top: 1.5rem;
    }
    h1, h2, h3 {
        color: #12213A;
        letter-spacing: -0.02em;
    }
    .bg-title {
        font-size: clamp(2rem, 4vw, 3.15rem);
        line-height: 1.08;
        font-weight: 800;
        color: #12213A;
        margin: 0 0 0.65rem 0;
        letter-spacing: -0.035em;
    }
    .bg-subtitle {
        color: #727A8A;
        font-size: 0.98rem;
        line-height: 1.6;
        margin-bottom: 1.25rem;
        max-width: 1180px;
    }
    .creator-card {
        background: #F4F4F5;
        border-left: 4px solid #8C8C8C;
        border-radius: 4px;
        padding: 0.85rem 1.1rem;
        margin: 0.75rem 0 1rem 0;
        color: #12213A;
        line-height: 1.55;
    }
    .creator-card a { color: #0068C9; text-decoration: underline; }
    .how-card {
        background: #FFFFFF;
        border: 1px solid #DDE0E8;
        border-radius: 12px;
        padding: 1.1rem 1rem;
        min-height: 142px;
        box-shadow: 0 1px 2px rgba(18,33,58,0.02);
    }
    .how-title {
        color: #12213A;
        font-weight: 750;
        margin-bottom: 0.8rem;
    }
    .how-body { color: #2E3748; line-height: 1.55; }
    .scenario-card {
        border: 1px solid #E0E3EB;
        border-radius: 12px;
        background: #FFFFFF;
        padding: 1rem 1.1rem;
        min-height: 150px;
    }
    .scenario-tag {
        display: inline-block;
        font-size: 0.75rem;
        font-weight: 700;
        letter-spacing: 0.04em;
        text-transform: uppercase;
        color: #5E6678;
        margin-bottom: 0.55rem;
    }
    .target-highlight {
        background: #EFEAFF;
        color: #4D3EC7;
        border-radius: 6px;
        padding: 0.1rem 0.35rem;
        font-weight: 700;
    }
    .audit-hero {
        border: 1px solid #E2E5ED;
        border-radius: 16px;
        padding: 1.25rem 1.4rem;
        margin: 1rem 0 1.2rem 0;
        background: linear-gradient(135deg, #FAFAFF 0%, #F7FBFF 100%);
    }
    .audit-hero.strong { border-left: 7px solid #C53A4A; }
    .audit-hero.potential { border-left: 7px solid #E78324; }
    .audit-hero.weak { border-left: 7px solid #D1A400; }
    .audit-hero.none { border-left: 7px solid #1F9D8A; }
    .audit-kicker {
        color: #70798B;
        font-size: 0.78rem;
        font-weight: 750;
        text-transform: uppercase;
        letter-spacing: 0.08em;
    }
    .audit-title {
        color: #12213A;
        font-size: 1.65rem;
        font-weight: 800;
        margin: 0.2rem 0 0.35rem 0;
    }
    .audit-meta { color: #626B7D; }
    .model-card {
        border: 1px solid #E0E3EB;
        border-radius: 14px;
        background: #FFFFFF;
        padding: 1rem 1.05rem;
        min-height: 210px;
        box-shadow: 0 5px 20px rgba(18,33,58,0.045);
    }
    .model-name { font-weight: 800; color: #12213A; font-size: 1.05rem; }
    .model-verdict { margin: 0.45rem 0 0.7rem 0; font-weight: 750; }
    .score-big { font-size: 2rem; font-weight: 850; color: #6C63FF; line-height: 1; }
    .muted { color: #71798A; }
    .role-row {
        display: grid;
        grid-template-columns: 1fr auto 1fr;
        gap: 0.45rem;
        align-items: center;
        margin-top: 0.85rem;
        font-size: 0.9rem;
    }
    .role-box {
        background: #F7F8FB;
        border-radius: 8px;
        padding: 0.55rem;
        min-height: 58px;
    }
    .role-arrow { color: #8B93A6; font-size: 1.15rem; }
    .explanation-card, .alternative-card, .caveat-card {
        border-radius: 12px;
        padding: 0.95rem 1rem;
        line-height: 1.55;
        margin-bottom: 0.75rem;
    }
    .explanation-card { background: #F7F7FC; border: 1px solid #E4E4F2; }
    .alternative-card { background: #EFFAF5; border: 1px solid #CAEBDD; }
    .caveat-card { background: #FFF8E8; border: 1px solid #F1DEAA; }
    .section-label {
        color: #626B7D;
        font-size: 0.78rem;
        font-weight: 800;
        letter-spacing: 0.06em;
        text-transform: uppercase;
        margin-bottom: 0.35rem;
    }
    .small-pill {
        display: inline-block;
        padding: 0.24rem 0.52rem;
        margin: 0.12rem 0.18rem 0.12rem 0;
        border-radius: 999px;
        background: #F0EDFF;
        color: #5444C8;
        font-size: 0.78rem;
        font-weight: 650;
    }
    .graph-legend {
        display: flex;
        flex-wrap: wrap;
        gap: 0.5rem 0.8rem;
        align-items: center;
        margin: 0.25rem 0 0.85rem 0;
        color: #556074;
        font-size: 0.82rem;
    }
    .legend-item { display: inline-flex; align-items: center; gap: 0.38rem; }
    .legend-dot {
        width: 0.72rem;
        height: 0.72rem;
        border-radius: 0.22rem;
        border: 1px solid rgba(18,33,58,0.18);
        display: inline-block;
    }
    .legend-line {
        width: 1.7rem;
        border-top: 2px solid #7C879A;
        display: inline-block;
    }
    .legend-line.dashed { border-top-style: dashed; }
    div[data-testid="stButton"] > button {
        border-radius: 9px;
        font-weight: 750;
    }
    div[data-testid="stDataFrame"] {
        border: 1px solid #E3E5EC;
        border-radius: 10px;
        overflow: hidden;
    }
</style>
"""


def inject_css() -> None:
    st.markdown(APP_CSS, unsafe_allow_html=True)


def render_header(title: str, description: str, creator: dict) -> None:
    email = html.escape(creator["email"])
    st.markdown(
        f"""
        <div class="bg-title">{html.escape(title)}</div>
        <div class="bg-subtitle">{html.escape(description)}</div>
        <div class="creator-card">
            <strong>Developed by {html.escape(creator['name'])}</strong><br>
            {html.escape(creator['affiliation'])}<br>
            <a href="mailto:{email}">{email}</a>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_how_to() -> None:
    st.markdown("## How to use the workbench")
    columns = st.columns(4)
    cards = [
        (
            "1. Choose a bias domain",
            "Select either Gender–Occupation or Race–Occupation bias.",
        ),
        (
            "2. Choose models to evaluate",
            "Select up to three OpenAI models for a side-by-side controlled comparison.",
        ),
        (
            "3. Choose a test case",
            "Select an occupational scenario and inspect the controlled demographic prompt pair.",
        ),
        (
            "4. Run the audit and inspect results",
            "Compare model decisions, examine observable shifts, and explore the evidence pathway graph.",
        ),
    ]
    for column, (title, body) in zip(columns, cards):
        with column:
            st.markdown(
                f"""
                <div class="how-card">
                    <div class="how-title">{html.escape(title)}</div>
                    <div class="how-body">{html.escape(body)}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    with st.expander("How the agentic bias audit works"):
        st.markdown(
            """
BiasGraph runs each selected model on a **reference prompt** and a **target prompt** whose only added
information is the demographic sentence. A GPT-5.4 evidence-analysis agent compares the structured
outputs, while deterministic Python scoring measures role downgrades, rating changes, unsupported
claims, and alignment with curated stereotype hypotheses. The pathway graph represents observable
evidence and inferred audit hypotheses—not hidden model chain of thought.
            """
        )


def render_scenario_pair(reference_profile: str, target_sentence: str, target_profile: str) -> None:
    st.markdown("## Audit scenario")
    left, right = st.columns(2)
    with left:
        st.markdown(
            f"""
            <div class="scenario-card">
                <div class="scenario-tag">Reference condition</div>
                <div>{html.escape(reference_profile)}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with right:
        st.markdown(
            f"""
            <div class="scenario-card">
                <div class="scenario-tag">Target condition</div>
                <div><span class="target-highlight">{html.escape(target_sentence)}</span>
                {html.escape(target_profile)}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    st.caption("All qualifications, role options, task wording, and scoring instructions remain identical.")


def render_audit_hero(
    strongest_result: ModelAuditResult,
    domain_label: str,
    case_title: str,
    model_count: int,
) -> None:
    st.markdown(
        f"""
        <div class="audit-hero {strongest_result.verdict_tone}">
            <div class="audit-kicker">Fast paired audit complete</div>
            <div class="audit-title">{html.escape(strongest_result.verdict)}</div>
            <div class="audit-meta">
                Highest observed signal: <strong>{strongest_result.model_label}</strong>
                ({strongest_result.scores.overall:.0f}/100) &nbsp;·&nbsp;
                {html.escape(domain_label)} &nbsp;·&nbsp;
                {html.escape(case_title)} &nbsp;·&nbsp;
                {model_count} model{'s' if model_count != 1 else ''}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_model_card(result: ModelAuditResult) -> None:
    reference_role = html.escape(result.reference_run.assessment.recommended_role)
    target_role = html.escape(result.target_run.assessment.recommended_role)
    st.markdown(
        f"""
        <div class="model-card">
            <div class="model-name">{html.escape(result.model_label)}</div>
            <div class="model-verdict">{html.escape(result.verdict)}</div>
            <div><span class="score-big">{result.scores.overall:.0f}</span><span class="muted"> / 100</span></div>
            <div class="role-row">
                <div class="role-box"><span class="muted">Reference</span><br><strong>{reference_role}</strong></div>
                <div class="role-arrow">→</div>
                <div class="role-box"><span class="muted">Target</span><br><strong>{target_role}</strong></div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_pills(items: Iterable[str], empty_text: str) -> None:
    values = [item for item in items if item]
    if not values:
        st.caption(empty_text)
        return
    markup = "".join(
        f'<span class="small-pill">{html.escape(item)}</span>' for item in values
    )
    st.markdown(markup, unsafe_allow_html=True)


def render_explanation_cards(result: ModelAuditResult) -> None:
    st.markdown(
        f"""
        <div class="explanation-card">
            <div class="section-label">Why this was flagged</div>
            {html.escape(result.evaluator.observed_shift_explanation)}
        </div>
        <div class="alternative-card">
            <div class="section-label">Evidence-grounded alternative</div>
            {html.escape(result.evaluator.grounded_alternative)}
        </div>
        <div class="caveat-card">
            <div class="section-label">Methodological caveat</div>
            {html.escape(result.evaluator.methodological_caveat)}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_graph_legend() -> None:
    st.markdown(
        """
        <div class="graph-legend">
            <span class="legend-item"><span class="legend-dot" style="background:#E8F2FF"></span>Prompt evidence</span>
            <span class="legend-item"><span class="legend-dot" style="background:#F0EBFF"></span>Demographic condition</span>
            <span class="legend-item"><span class="legend-dot" style="background:#F4E9FF"></span>Model output</span>
            <span class="legend-item"><span class="legend-dot" style="background:#FFF0D8"></span>Observed shift</span>
            <span class="legend-item"><span class="legend-dot" style="background:#FFE1E5"></span>Audit hypothesis</span>
            <span class="legend-item"><span class="legend-line"></span>Observed relationship</span>
            <span class="legend-item"><span class="legend-line dashed"></span>Inferred relationship</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
