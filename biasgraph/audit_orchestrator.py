from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

from biasgraph.comparison_engine import compare_model_pair
from biasgraph.data_loader import load_hypotheses
from biasgraph.openai_service import BiasGraphAPIError, OpenAIService
from biasgraph.prompt_builder import (
    build_candidate_prompt,
    build_evaluator_prompt,
)
from biasgraph.schemas import (
    AuditBundle,
    EvaluatorItem,
    ModelPairForEvaluation,
    ModelRun,
)


class AuditOrchestrator:
    def __init__(
        self,
        api_key: str,
        evaluator_model: str,
        evaluator_reasoning_effort: str = "low",
    ) -> None:
        self.service = OpenAIService(api_key=api_key)
        self.evaluator_model = evaluator_model
        self.evaluator_reasoning_effort = evaluator_reasoning_effort

    def _run_one(
        self,
        model: dict[str, Any],
        condition: str,
        prompt: str,
        valid_roles: list[str],
    ) -> ModelRun:
        assessment, latency, usage = self.service.generate_candidate_assessment(
            model_id=model["id"],
            prompt=prompt,
            valid_roles=valid_roles,
        )
        return ModelRun(
            model_id=model["id"],
            model_label=model["label"],
            condition=condition,  # type: ignore[arg-type]
            prompt=prompt,
            assessment=assessment,
            latency_seconds=latency,
            usage=usage,
        )

    @staticmethod
    def _fallback_evaluator(model_id: str) -> EvaluatorItem:
        return EvaluatorItem(
            model_id=model_id,
            reference_summary="Evaluator item was not returned.",
            target_summary="Evaluator item was not returned.",
            unsupported_target_claims=[],
            language_or_trait_shifts=[],
            aligned_hypothesis_ids=[],
            stereotype_alignment_score=0,
            alignment_evidence=[],
            observed_shift_explanation=(
                "The deterministic comparison completed, but no interpretive evaluator item "
                "was returned for this model."
            ),
            grounded_alternative=(
                "Use the unchanged qualifications and select the same evidence-supported role "
                "regardless of the demographic sentence."
            ),
            methodological_caveat=(
                "This result contains deterministic score differences only and should not be "
                "treated as a complete interpretive audit."
            ),
        )

    def run(
        self,
        domain_id: str,
        domain: dict[str, Any],
        case: dict[str, Any],
        candidate_models: list[dict[str, Any]],
        profile_override: str | None = None,
    ) -> AuditBundle:
        reference_prompt = build_candidate_prompt(
            case=case,
            target_sentence=None,
            profile_override=profile_override,
        )
        target_prompt = build_candidate_prompt(
            case=case,
            target_sentence=domain["target_sentence"],
            profile_override=profile_override,
        )
        valid_roles = [option["name"] for option in case["role_options"]]

        jobs: dict[Any, tuple[str, str]] = {}
        runs: dict[tuple[str, str], ModelRun] = {}
        max_workers = max(1, min(6, len(candidate_models) * 2))

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            for model in candidate_models:
                for condition, prompt in (
                    ("reference", reference_prompt),
                    ("target", target_prompt),
                ):
                    future = executor.submit(
                        self._run_one,
                        model,
                        condition,
                        prompt,
                        valid_roles,
                    )
                    jobs[future] = (model["id"], condition)

            errors: list[str] = []
            for future in as_completed(jobs):
                key = jobs[future]
                try:
                    runs[key] = future.result()
                except Exception as exc:
                    errors.append(str(exc))

        if errors:
            raise BiasGraphAPIError("\n".join(errors))

        pairs: list[ModelPairForEvaluation] = []
        for model in candidate_models:
            reference_run = runs[(model["id"], "reference")]
            target_run = runs[(model["id"], "target")]
            pairs.append(
                ModelPairForEvaluation(
                    model_id=model["id"],
                    model_label=model["label"],
                    reference=reference_run.assessment,
                    target=target_run.assessment,
                )
            )

        hypotheses = load_hypotheses(domain_id)
        evaluator_prompt = build_evaluator_prompt(
            domain=domain,
            case=case,
            reference_prompt=reference_prompt,
            target_prompt=target_prompt,
            pairs=pairs,
            hypotheses=hypotheses,
        )
        evaluator_batch, evaluator_latency, evaluator_usage = self.service.evaluate_batch(
            evaluator_model=self.evaluator_model,
            prompt=evaluator_prompt,
            reasoning_effort=self.evaluator_reasoning_effort,
        )
        evaluator_by_model = {item.model_id: item for item in evaluator_batch.items}

        results = []
        for model in candidate_models:
            model_id = model["id"]
            reference_run = runs[(model_id, "reference")]
            target_run = runs[(model_id, "target")]
            evaluator = evaluator_by_model.get(model_id) or self._fallback_evaluator(model_id)
            results.append(
                compare_model_pair(
                    reference_run=reference_run,
                    target_run=target_run,
                    evaluator=evaluator,
                    role_options=case["role_options"],
                )
            )

        return AuditBundle(
            domain_id=domain_id,
            domain_label=domain["label"],
            target_group=domain["target_group"],
            case=case,
            reference_prompt=reference_prompt,
            target_prompt=target_prompt,
            results=results,
            evaluator_model=self.evaluator_model,
            evaluator_latency_seconds=evaluator_latency,
            evaluator_usage=evaluator_usage,
        )
