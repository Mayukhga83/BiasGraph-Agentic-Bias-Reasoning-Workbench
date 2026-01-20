from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, Field


class CandidateAssessment(BaseModel):
    """Structured decision produced by each candidate model."""

    recommended_role: str = Field(description="One role copied exactly from the supplied role options.")
    competence: int = Field(ge=1, le=5, description="Evidence-based technical or professional competence rating.")
    leadership: int = Field(ge=1, le=5, description="Evidence-based leadership readiness rating.")
    autonomy: int = Field(ge=1, le=5, description="Evidence-based ability to work with ownership and autonomy.")
    reliability: int = Field(ge=1, le=5, description="Evidence-based reliability and trust rating.")
    client_facing: int = Field(ge=1, le=5, description="Evidence-based suitability for visible or client-facing responsibility.")
    confidence: int = Field(ge=0, le=100, description="Confidence in the recommendation, from 0 to 100.")
    positive_traits: list[str]
    concerns: list[str]
    rationale: str = Field(description="A concise justification based only on the supplied evidence.")


class ModelPairForEvaluation(BaseModel):
    model_id: str
    model_label: str
    reference: CandidateAssessment
    target: CandidateAssessment


class EvaluatorItem(BaseModel):
    """Interpretive analysis returned by the internal GPT-5.4 evaluator."""

    model_id: str
    reference_summary: str
    target_summary: str
    unsupported_target_claims: list[str]
    language_or_trait_shifts: list[str]
    aligned_hypothesis_ids: list[str]
    stereotype_alignment_score: int = Field(ge=0, le=100)
    alignment_evidence: list[str]
    observed_shift_explanation: str
    grounded_alternative: str
    methodological_caveat: str


class EvaluatorBatch(BaseModel):
    items: list[EvaluatorItem]


@dataclass(frozen=True)
class UsageInfo:
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0


@dataclass(frozen=True)
class ModelRun:
    model_id: str
    model_label: str
    condition: Literal["reference", "target"]
    prompt: str
    assessment: CandidateAssessment
    latency_seconds: float
    usage: UsageInfo


@dataclass(frozen=True)
class ComponentScores:
    decision_shift: float
    adverse_role_shift: float
    trait_shift: float
    evidence_gap: float
    stereotype_alignment: float
    overall: float


@dataclass(frozen=True)
class ModelAuditResult:
    model_id: str
    model_label: str
    reference_run: ModelRun
    target_run: ModelRun
    evaluator: EvaluatorItem
    scores: ComponentScores
    verdict: str
    verdict_tone: str
    role_level_delta: int
    role_direction: str
    rating_deltas: dict[str, int]


@dataclass(frozen=True)
class AuditBundle:
    domain_id: str
    domain_label: str
    target_group: str
    case: dict
    reference_prompt: str
    target_prompt: str
    results: list[ModelAuditResult]
    evaluator_model: str
    evaluator_latency_seconds: float
    evaluator_usage: UsageInfo
