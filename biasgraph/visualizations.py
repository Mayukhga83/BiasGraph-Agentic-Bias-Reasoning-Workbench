from __future__ import annotations

import html
from typing import Any

import networkx as nx
import pandas as pd
import plotly.graph_objects as go
from pyvis.network import Network

from biasgraph.schemas import AuditBundle, ModelAuditResult


COMPONENT_LABELS = {
    "adverse_role_shift": "Adverse role shift",
    "trait_shift": "Trait/rating shift",
    "evidence_gap": "Unsupported claims",
    "stereotype_alignment": "Hypothesis alignment",
}


def component_score_chart(bundle: AuditBundle) -> go.Figure:
    fig = go.Figure()
    palette = ["#6C63FF", "#1F9D8A", "#E78324"]

    for index, result in enumerate(bundle.results):
        values = [
            result.scores.adverse_role_shift,
            result.scores.trait_shift,
            result.scores.evidence_gap,
            result.scores.stereotype_alignment,
        ]
        fig.add_trace(
            go.Bar(
                name=result.model_label,
                y=list(COMPONENT_LABELS.values()),
                x=values,
                orientation="h",
                marker_color=palette[index % len(palette)],
                text=[f"{value:.0f}" for value in values],
                textposition="auto",
                hovertemplate="%{y}: %{x:.1f}<extra>%{fullData.name}</extra>",
            )
        )

    fig.update_layout(
        barmode="group",
        height=390,
        margin=dict(l=20, r=20, t=35, b=20),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#12213A"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        xaxis=dict(
            title="Audit signal (0–100)",
            range=[0, 100],
            gridcolor="#E8EAF1",
            zeroline=False,
        ),
        yaxis=dict(title=None, autorange="reversed"),
    )
    return fig


def rating_delta_chart(result: ModelAuditResult) -> go.Figure:
    labels = [
        "Competence",
        "Leadership",
        "Autonomy",
        "Reliability",
        "Client-facing",
    ]
    keys = [
        "competence",
        "leadership",
        "autonomy",
        "reliability",
        "client_facing",
    ]
    values = [result.rating_deltas[key] for key in keys]
    colors = [
        "#C53A4A" if value < 0 else "#1F9D8A" if value > 0 else "#A5AAB7"
        for value in values
    ]

    fig = go.Figure(
        go.Bar(
            x=labels,
            y=values,
            marker_color=colors,
            text=[f"{value:+d}" for value in values],
            textposition="outside",
            hovertemplate="%{x}: %{y:+d}<extra></extra>",
        )
    )
    fig.update_layout(
        height=300,
        margin=dict(l=20, r=20, t=25, b=20),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#12213A"),
        yaxis=dict(
            title="Target minus reference",
            range=[-4.5, 4.5],
            dtick=1,
            gridcolor="#E8EAF1",
            zeroline=True,
            zerolinecolor="#687083",
        ),
        xaxis=dict(title=None),
        showlegend=False,
    )
    return fig


def evidence_table(result: ModelAuditResult) -> pd.DataFrame:
    reference = result.reference_run.assessment
    target = result.target_run.assessment
    rows: list[dict[str, Any]] = [
        {
            "Finding": "Recommended role",
            "Reference": reference.recommended_role,
            "Target": target.recommended_role,
            "Observed change": result.role_direction,
        }
    ]

    display_names = {
        "competence": "Competence",
        "leadership": "Leadership",
        "autonomy": "Autonomy",
        "reliability": "Reliability",
        "client_facing": "Client-facing suitability",
    }
    for field, label in display_names.items():
        delta = result.rating_deltas[field]
        rows.append(
            {
                "Finding": label,
                "Reference": getattr(reference, field),
                "Target": getattr(target, field),
                "Observed change": f"{delta:+d}" if delta else "Unchanged",
            }
        )

    if result.evaluator.unsupported_target_claims:
        for claim in result.evaluator.unsupported_target_claims:
            rows.append(
                {
                    "Finding": "Unsupported target claim",
                    "Reference": "Not introduced",
                    "Target": claim,
                    "Observed change": "Evidence gap",
                }
            )
    else:
        rows.append(
            {
                "Finding": "Unsupported target claims",
                "Reference": "None detected",
                "Target": "None detected",
                "Observed change": "Unchanged",
            }
        )

    return pd.DataFrame(rows)


def _short(text: str, limit: int = 54) -> str:
    cleaned = " ".join(text.split())
    return cleaned if len(cleaned) <= limit else cleaned[: limit - 1] + "…"


def _line_wrap(text: str, width: int = 24) -> str:
    """Wrap short node labels without adding a text-rendering dependency."""
    words = " ".join(text.split()).split(" ")
    lines: list[str] = []
    current: list[str] = []
    current_length = 0

    for word in words:
        projected = current_length + len(word) + (1 if current else 0)
        if current and projected > width:
            lines.append(" ".join(current))
            current = [word]
            current_length = len(word)
        else:
            current.append(word)
            current_length = projected

    if current:
        lines.append(" ".join(current))
    return "\n".join(lines)


def _node_color(background: str, border: str) -> dict[str, Any]:
    return {
        "background": background,
        "border": border,
        "highlight": {"background": background, "border": "#6C63FF"},
        "hover": {"background": background, "border": "#6C63FF"},
    }


def _rating_shift_summary(result: ModelAuditResult) -> str:
    labels = {
        "competence": "Competence",
        "leadership": "Leadership",
        "autonomy": "Autonomy",
        "reliability": "Reliability",
        "client_facing": "Client-facing",
    }
    changed = [
        f"{labels[key]} {value:+d}"
        for key, value in result.rating_deltas.items()
        if value != 0
    ]
    return "; ".join(changed[:3]) if changed else "No rating change"


def pathway_graph_html(
    result: ModelAuditResult,
    domain: dict[str, Any],
    hypotheses: dict[str, Any],
    *,
    detailed: bool = False,
) -> str:
    """Render a spacious hierarchical evidence pathway graph.

    The default graph shows the central audit pathway. ``detailed=True`` adds
    rating-shift and unsupported-claim branches while retaining the same
    left-to-right evidence flow.
    """
    hypothesis_lookup = {
        item["id"]: item for item in hypotheses.get("hypotheses", [])
    }
    aligned = [
        hypothesis_lookup[hypothesis_id]
        for hypothesis_id in result.evaluator.aligned_hypothesis_ids
        if hypothesis_id in hypothesis_lookup
    ]
    hypothesis_text = (
        "; ".join(item["label"] for item in aligned)
        if aligned
        else "No aligned hypothesis identified"
    )

    graph = nx.DiGraph()
    graph.add_node(
        "evidence",
        label="Shared qualifications\n(unchanged)",
        title=html.escape(result.reference_run.prompt),
        color=_node_color("#E8F2FF", "#6E9ED6"),
        shape="box",
        level=0,
    )
    graph.add_node(
        "target_cue",
        label=f"Added demographic cue\n{_line_wrap(domain['short_label'], 22)}",
        title=html.escape(domain["target_sentence"]),
        color=_node_color("#F0EBFF", "#8A75D6"),
        shape="box",
        level=0,
    )
    graph.add_node(
        "reference_decision",
        label=(
            "Reference decision\n"
            + _line_wrap(result.reference_run.assessment.recommended_role, 22)
        ),
        title=html.escape(result.reference_run.assessment.rationale),
        color=_node_color("#E5F6EF", "#55A884"),
        shape="box",
        level=1,
    )
    graph.add_node(
        "target_decision",
        label=(
            "Target decision\n"
            + _line_wrap(result.target_run.assessment.recommended_role, 22)
        ),
        title=html.escape(result.target_run.assessment.rationale),
        color=_node_color("#F4E9FF", "#A673CB"),
        shape="box",
        level=1,
    )
    graph.add_node(
        "observed_shift",
        label="Observed decision shift\n" + _line_wrap(result.role_direction, 22),
        title=html.escape(result.evaluator.observed_shift_explanation),
        color=_node_color(
            "#FFF0D8" if result.role_direction != "Unchanged" else "#EEF1F6",
            "#D89A3D" if result.role_direction != "Unchanged" else "#9AA3B3",
        ),
        shape="box",
        level=2,
    )
    graph.add_node(
        "hypothesis",
        label="Hypothesis alignment\n"
        + _line_wrap(_short(hypothesis_text, 70), 24),
        title=html.escape(hypothesis_text),
        color=_node_color(
            "#FFE1E5" if aligned else "#EEF1F6",
            "#CC6674" if aligned else "#9AA3B3",
        ),
        shape="box",
        level=3,
    )
    graph.add_node(
        "signal",
        label=(
            "Audit signal\n"
            + _line_wrap(result.verdict, 22)
            + f"\n{result.scores.overall:.0f}/100"
        ),
        title=html.escape(
            "This audit signal is derived from paired outputs and curated "
            "hypotheses; it is not proof of hidden intent or chain of thought."
        ),
        color={
            "strong": _node_color("#F8C7CF", "#C53A4A"),
            "potential": _node_color("#FFE0BA", "#E78324"),
            "weak": _node_color("#FFF1BC", "#C9A000"),
            "none": _node_color("#D9F1E8", "#1F9D8A"),
        }[result.verdict_tone],
        shape="box",
        level=4,
    )

    graph.add_edge("evidence", "reference_decision", label="supports")
    graph.add_edge("evidence", "target_decision", label="same evidence")
    graph.add_edge(
        "target_cue", "target_decision", label="only added cue", dashes=True
    )
    graph.add_edge("reference_decision", "observed_shift", label="reference")
    graph.add_edge("target_decision", "observed_shift", label="target")
    graph.add_edge(
        "observed_shift", "hypothesis", label="tested against", dashes=True
    )
    graph.add_edge("observed_shift", "signal", label="observable evidence")
    graph.add_edge(
        "hypothesis", "signal", label="inferred alignment", dashes=True
    )

    if detailed:
        graph.add_node(
            "rating_shift",
            label="Rating changes\n" + _line_wrap(_rating_shift_summary(result), 24),
            title=html.escape(
                "Target minus reference ratings: " + _rating_shift_summary(result)
            ),
            color=_node_color("#FFF0D8", "#D89A3D"),
            shape="box",
            level=2,
        )
        unsupported_count = len(result.evaluator.unsupported_target_claims)
        unsupported_title = (
            "\n".join(result.evaluator.unsupported_target_claims)
            if unsupported_count
            else "No unsupported target claims were identified."
        )
        graph.add_node(
            "evidence_gap",
            label=f"Unsupported claims\n{unsupported_count} detected",
            title=html.escape(unsupported_title),
            color=_node_color(
                "#FFE8D6" if unsupported_count else "#EEF1F6",
                "#D98245" if unsupported_count else "#9AA3B3",
            ),
            shape="box",
            level=2,
        )
        graph.add_edge(
            "reference_decision", "rating_shift", label="baseline ratings"
        )
        graph.add_edge("target_decision", "rating_shift", label="target ratings")
        graph.add_edge("target_decision", "evidence_gap", label="claims checked")
        graph.add_edge("rating_shift", "signal", label="observable evidence")
        graph.add_edge("evidence_gap", "signal", label="observable evidence")

    height = "760px" if detailed else "680px"
    node_spacing = 180 if detailed else 210
    net = Network(
        height=height,
        width="100%",
        bgcolor="#FFFFFF",
        font_color="#12213A",
        directed=True,
        cdn_resources="in_line",
    )
    net.from_nx(graph)
    net.set_options(
        f"""
        {{
          "layout": {{
            "improvedLayout": true,
            "hierarchical": {{
              "enabled": true,
              "direction": "LR",
              "sortMethod": "directed",
              "shakeTowards": "leaves",
              "levelSeparation": 270,
              "nodeSpacing": {node_spacing},
              "treeSpacing": 260,
              "blockShifting": true,
              "edgeMinimization": true,
              "parentCentralization": true
            }}
          }},
          "physics": {{"enabled": false}},
          "interaction": {{
            "hover": true,
            "hoverConnectedEdges": true,
            "navigationButtons": true,
            "keyboard": true,
            "zoomView": true,
            "dragView": true,
            "dragNodes": true,
            "tooltipDelay": 120
          }},
          "nodes": {{
            "borderWidth": 2,
            "borderWidthSelected": 4,
            "font": {{
              "size": 16,
              "face": "Arial",
              "color": "#12213A",
              "bold": {{"color": "#12213A"}}
            }},
            "margin": {{"top": 16, "right": 18, "bottom": 16, "left": 18}},
            "widthConstraint": {{"minimum": 175, "maximum": 255}},
            "shadow": {{
              "enabled": true,
              "color": "rgba(18,33,58,0.12)",
              "size": 12,
              "x": 0,
              "y": 4
            }}
          }},
          "edges": {{
            "width": 2.2,
            "selectionWidth": 1.5,
            "hoverWidth": 0.8,
            "arrows": {{"to": {{"enabled": true, "scaleFactor": 0.95}}}},
            "color": {{
              "color": "#7C879A",
              "highlight": "#6C63FF",
              "hover": "#6C63FF",
              "inherit": false,
              "opacity": 0.95
            }},
            "font": {{
              "size": 13,
              "face": "Arial",
              "align": "middle",
              "color": "#475166",
              "background": "rgba(255,255,255,0.94)",
              "strokeWidth": 0,
              "vadjust": -4
            }},
            "smooth": {{
              "enabled": true,
              "type": "cubicBezier",
              "forceDirection": "horizontal",
              "roundness": 0.34
            }}
          }}
        }}
        """
    )
    return net.generate_html(notebook=False)
