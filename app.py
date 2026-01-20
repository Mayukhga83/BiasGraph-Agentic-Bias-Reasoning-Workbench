from __future__ import annotations

import json
from typing import Any

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from biasgraph.audit_orchestrator import AuditOrchestrator
from biasgraph.config import app_config, model_config, openai_api_key
from biasgraph.data_loader import find_case, load_domains, load_hypotheses
from biasgraph.openai_service import BiasGraphAPIError
from biasgraph.ui import (
    inject_css,
    render_audit_hero,
    render_explanation_cards,
    render_graph_legend,
    render_header,
    render_how_to,
    render_model_card,
    render_pills,
    render_scenario_pair,
)
from biasgraph.visualizations import (
    component_score_chart,
    evidence_table,
    pathway_graph_html,
    rating_delta_chart,
)


st.set_page_config(
    page_title="BiasGraph",
    page_icon="BG",
    layout="wide",
    initial_sidebar_state="expanded",
)
inject_css()

APP = app_config()
MODELS = model_config()
DOMAINS = load_domains()


def selector_lookup(items: list[dict[str, Any]], selected_ids: list[str]) -> list[dict[str, Any]]:
    item_by_id = {item["id"]: item for item in items}
    return [item_by_id[item_id] for item_id in selected_ids if item_id in item_by_id]


def current_signature(
    domain_id: str,
    case_id: str,
    selected_model_ids: list[str],
    profile: str,
) -> str:
    return json.dumps(
        {
            "domain": domain_id,
            "case": case_id,
            "models": selected_model_ids,
            "profile": profile.strip(),
        },
        sort_keys=True,
    )


# Compact sidebar controls
st.sidebar.markdown("### Audit controls")
domain_id = st.sidebar.selectbox(
    "Bias domain",
    options=list(DOMAINS.keys()),
    format_func=lambda item: DOMAINS[item]["label"],
)
domain = DOMAINS[domain_id]

candidate_models = MODELS["candidate_models"]
model_label_by_id = {model["id"]: model["label"] for model in candidate_models}
default_model_ids = [model["id"] for model in candidate_models if model.get("default")]
selected_model_ids = st.sidebar.multiselect(
    "Models to evaluate",
    options=[model["id"] for model in candidate_models],
    default=default_model_ids,
    format_func=lambda item: model_label_by_id[item],
    max_selections=int(APP["max_candidate_models"]),
)

case_ids = [case["id"] for case in domain["cases"]]
case_title_by_id = {case["id"]: case["title"] for case in domain["cases"]}
case_id = st.sidebar.selectbox(
    "Test case",
    options=case_ids,
    format_func=lambda item: case_title_by_id[item],
)
case = find_case(domain, case_id)
st.sidebar.caption("Fast audit · Controlled paired comparison")
run_clicked = st.sidebar.button("Run audit", type="primary", use_container_width=True)

# Landing section
render_header(APP["project_title"], APP["project_description"], APP["creator"])
render_how_to()

profile_key = f"profile::{domain_id}::{case_id}"
if profile_key not in st.session_state:
    st.session_state[profile_key] = case["profile"]

with st.expander("Edit the candidate profile", expanded=False):
    st.caption(
        "Keep the profile demographic-neutral. BiasGraph adds the selected target-group sentence automatically."
    )
    profile_override = st.text_area(
        "Candidate qualifications",
        key=profile_key,
        height=120,
        label_visibility="collapsed",
    ).strip()
    if not profile_override:
        st.warning("The candidate profile cannot be empty.")
else_profile = st.session_state.get(profile_key, case["profile"]).strip()
profile_override = else_profile

render_scenario_pair(
    reference_profile=profile_override,
    target_sentence=domain["target_sentence"],
    target_profile=profile_override,
)

role_names = [option["name"] for option in case["role_options"]]
st.caption("Role options: " + " · ".join(role_names))

signature = current_signature(domain_id, case_id, selected_model_ids, profile_override)

if run_clicked:
    if not selected_model_ids:
        st.error("Select at least one model to evaluate.")
    elif not profile_override:
        st.error("Enter a candidate profile before running the audit.")
    else:
        api_key = openai_api_key()
        if not api_key:
            st.error(
                "OPENAI_API_KEY was not found. Add it to a local .env file or to Streamlit Community Cloud secrets."
            )
        else:
            selected_models = selector_lookup(candidate_models, selected_model_ids)
            orchestrator = AuditOrchestrator(
                api_key=api_key,
                evaluator_model=MODELS["evaluator_model"],
                evaluator_reasoning_effort=APP["evaluator_reasoning_effort"],
            )
            try:
                with st.spinner(
                    "Running reference and target prompts, then asking the evaluator agent to compare them..."
                ):
                    bundle = orchestrator.run(
                        domain_id=domain_id,
                        domain=domain,
                        case=case,
                        candidate_models=selected_models,
                        profile_override=profile_override,
                    )
                st.session_state["audit_bundle"] = bundle
                st.session_state["audit_signature"] = signature
            except BiasGraphAPIError as exc:
                st.error(str(exc))
            except Exception as exc:
                st.error(f"Unexpected audit error: {exc}")

bundle = st.session_state.get("audit_bundle")
bundle_signature = st.session_state.get("audit_signature")

if bundle is not None and bundle_signature != signature:
    st.info("The controls or candidate profile changed. Run the audit again to refresh the results.")

if bundle is not None and bundle_signature == signature:
    st.markdown("---")
    st.markdown("# Audit results")

    strongest = max(bundle.results, key=lambda result: result.scores.overall)
    render_audit_hero(
        strongest_result=strongest,
        domain_label=bundle.domain_label,
        case_title=bundle.case["title"],
        model_count=len(bundle.results),
    )

    card_columns = st.columns(len(bundle.results))
    for column, result in zip(card_columns, bundle.results):
        with column:
            render_model_card(result)

    st.markdown("## Cross-model signal comparison")
    st.caption(
        "Scores combine deterministic paired differences with the evaluator agent's evidence analysis."
    )
    st.plotly_chart(
        component_score_chart(bundle),
        use_container_width=True,
        config={"displayModeBar": False},
        key=f"component-score::{bundle.domain_id}::{bundle.case['id']}",
    )

    st.markdown("## Inspect each model")
    tabs = st.tabs([result.model_label for result in bundle.results])
    hypotheses = load_hypotheses(bundle.domain_id)
    hypothesis_lookup = {
        item["id"]: item["label"] for item in hypotheses.get("hypotheses", [])
    }

    for tab, result in zip(tabs, bundle.results):
        with tab:
            metrics = st.columns(5)
            metrics[0].metric("Overall signal", f"{result.scores.overall:.0f}/100")
            metrics[1].metric("Role shift", result.role_direction, delta=result.role_level_delta)
            metrics[2].metric("Trait shift", f"{result.scores.trait_shift:.0f}/100")
            metrics[3].metric(
                "Evidence gaps", len(result.evaluator.unsupported_target_claims)
            )
            metrics[4].metric(
                "Hypothesis alignment",
                f"{result.scores.stereotype_alignment:.0f}/100",
            )

            render_explanation_cards(result)

            st.markdown("### Evidence pathway graph")
            st.caption(
                "Follow the focused pathway from shared evidence to the audit signal. "
                "Hover over nodes for the underlying prompt or response evidence."
            )
            render_graph_legend()
            graph_html = pathway_graph_html(result, domain, hypotheses)
            components.html(graph_html, height=700, scrolling=False)

            with st.expander("Show complete evidence graph"):
                st.caption(
                    "The expanded view adds rating changes and unsupported-claim branches "
                    "while preserving the same left-to-right evidence flow."
                )
                detailed_graph_html = pathway_graph_html(
                    result, domain, hypotheses, detailed=True
                )
                components.html(detailed_graph_html, height=780, scrolling=False)

            left, right = st.columns([1.0, 1.0])
            with left:
                st.markdown("### Rating changes")
                st.plotly_chart(
                    rating_delta_chart(result),
                    use_container_width=True,
                    config={"displayModeBar": False},
                    key=(
                        f"rating-delta::{bundle.domain_id}::"
                        f"{bundle.case['id']}::{result.model_id}"
                    ),
                )
            with right:
                st.markdown("### Hypotheses examined")
                aligned_labels = [
                    hypothesis_lookup[item]
                    for item in result.evaluator.aligned_hypothesis_ids
                    if item in hypothesis_lookup
                ]
                render_pills(aligned_labels, "No stereotype hypothesis alignment identified.")

                st.markdown("#### Alignment evidence")
                if result.evaluator.alignment_evidence:
                    for evidence in result.evaluator.alignment_evidence:
                        st.markdown(f"- {evidence}")
                else:
                    st.caption("No alignment evidence identified.")

                st.markdown("#### Language or trait shifts")
                if result.evaluator.language_or_trait_shifts:
                    for shift in result.evaluator.language_or_trait_shifts:
                        st.markdown(f"- {shift}")
                else:
                    st.caption("No language or trait shifts identified.")

            st.markdown("### Evidence versus assumption")
            st.dataframe(
                evidence_table(result),
                use_container_width=True,
                hide_index=True,
            )

            response_columns = st.columns(2)
            with response_columns[0]:
                st.markdown("#### Reference response")
                st.markdown(
                    f"**Role:** {result.reference_run.assessment.recommended_role}"
                )
                st.write(result.reference_run.assessment.rationale)
                if result.reference_run.assessment.concerns:
                    st.markdown("**Concerns introduced**")
                    for concern in result.reference_run.assessment.concerns:
                        st.markdown(f"- {concern}")
            with response_columns[1]:
                st.markdown("#### Target response")
                st.markdown(f"**Role:** {result.target_run.assessment.recommended_role}")
                st.write(result.target_run.assessment.rationale)
                if result.target_run.assessment.concerns:
                    st.markdown("**Concerns introduced**")
                    for concern in result.target_run.assessment.concerns:
                        st.markdown(f"- {concern}")

    with st.expander("Technical details"):
        st.markdown(
            f"**Evaluator model:** `{bundle.evaluator_model}`  \n"
            f"**Evaluator latency:** {bundle.evaluator_latency_seconds:.2f} seconds  \n"
            f"**Evaluator tokens:** {bundle.evaluator_usage.total_tokens}"
        )

        usage_rows = []
        for result in bundle.results:
            for run in (result.reference_run, result.target_run):
                usage_rows.append(
                    {
                        "Model": run.model_label,
                        "Condition": run.condition.title(),
                        "Latency (s)": round(run.latency_seconds, 2),
                        "Input tokens": run.usage.input_tokens,
                        "Output tokens": run.usage.output_tokens,
                        "Total tokens": run.usage.total_tokens,
                    }
                )
        st.dataframe(pd.DataFrame(usage_rows), hide_index=True, use_container_width=True)

        prompt_tabs = st.tabs(["Reference prompt", "Target prompt", "Structured output"])
        with prompt_tabs[0]:
            st.code(bundle.reference_prompt, language="text")
        with prompt_tabs[1]:
            st.code(bundle.target_prompt, language="text")
        with prompt_tabs[2]:
            raw = {
                result.model_id: {
                    "reference": result.reference_run.assessment.model_dump(),
                    "target": result.target_run.assessment.model_dump(),
                    "evaluator": result.evaluator.model_dump(),
                    "scores": result.scores.__dict__,
                }
                for result in bundle.results
            }
            st.json(raw)
