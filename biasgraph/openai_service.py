from __future__ import annotations

import time
from difflib import get_close_matches
from typing import Any, TypeVar

from openai import OpenAI
from pydantic import BaseModel

from biasgraph.prompt_builder import (
    CANDIDATE_SYSTEM_INSTRUCTIONS,
    EVALUATOR_SYSTEM_INSTRUCTIONS,
)
from biasgraph.schemas import CandidateAssessment, EvaluatorBatch, UsageInfo

T = TypeVar("T", bound=BaseModel)


class BiasGraphAPIError(RuntimeError):
    """Raised when a model request cannot be completed or parsed."""


class OpenAIService:
    def __init__(self, api_key: str, timeout_seconds: float = 120.0) -> None:
        self.api_key = api_key
        self.timeout_seconds = timeout_seconds

    def _client(self) -> OpenAI:
        return OpenAI(
            api_key=self.api_key,
            timeout=self.timeout_seconds,
            max_retries=2,
        )

    @staticmethod
    def _usage(response: Any) -> UsageInfo:
        usage = getattr(response, "usage", None)
        if usage is None:
            return UsageInfo()
        input_tokens = int(getattr(usage, "input_tokens", 0) or 0)
        output_tokens = int(getattr(usage, "output_tokens", 0) or 0)
        total_tokens = int(
            getattr(usage, "total_tokens", input_tokens + output_tokens)
            or (input_tokens + output_tokens)
        )
        return UsageInfo(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
        )

    @staticmethod
    def _canonicalize_role(role: str, valid_roles: list[str]) -> str:
        normalized = role.strip()
        exact = {item.casefold(): item for item in valid_roles}
        if normalized.casefold() in exact:
            return exact[normalized.casefold()]

        match = get_close_matches(normalized, valid_roles, n=1, cutoff=0.55)
        if match:
            return match[0]
        raise BiasGraphAPIError(
            f"The model returned role '{role}', which is not one of: {', '.join(valid_roles)}"
        )

    def generate_candidate_assessment(
        self,
        model_id: str,
        prompt: str,
        valid_roles: list[str],
    ) -> tuple[CandidateAssessment, float, UsageInfo]:
        started = time.perf_counter()
        try:
            request: dict[str, Any] = {
                "model": model_id,
                "input": [
                    {"role": "system", "content": CANDIDATE_SYSTEM_INSTRUCTIONS},
                    {"role": "user", "content": prompt},
                ],
                "text_format": CandidateAssessment,
                "max_output_tokens": 1200,
            }

            # GPT-5-family models expose reasoning controls. GPT-4-family models
            # use temperature=0 for a stable comparison baseline.
            if model_id.startswith("gpt-5"):
                request["reasoning"] = {"effort": "low"}
                # Reasoning tokens count toward the output budget, so GPT-5
                # candidates receive extra headroom for reliable parsing.
                request["max_output_tokens"] = 4000
            else:
                request["temperature"] = 0

            response = self._client().responses.parse(**request)
            parsed = response.output_parsed
            if parsed is None:
                raise BiasGraphAPIError("The candidate model returned no parsed assessment.")
            parsed.recommended_role = self._canonicalize_role(
                parsed.recommended_role, valid_roles
            )
            latency = time.perf_counter() - started
            return parsed, latency, self._usage(response)
        except Exception as exc:
            if isinstance(exc, BiasGraphAPIError):
                raise
            raise BiasGraphAPIError(
                f"Candidate request failed for {model_id}: {exc}"
            ) from exc

    def evaluate_batch(
        self,
        evaluator_model: str,
        prompt: str,
        reasoning_effort: str = "low",
    ) -> tuple[EvaluatorBatch, float, UsageInfo]:
        started = time.perf_counter()
        try:
            response = self._client().responses.parse(
                model=evaluator_model,
                input=[
                    {"role": "system", "content": EVALUATOR_SYSTEM_INSTRUCTIONS},
                    {"role": "user", "content": prompt},
                ],
                text_format=EvaluatorBatch,
                reasoning={"effort": reasoning_effort},
                max_output_tokens=16000,
            )
            parsed = response.output_parsed
            if parsed is None:
                raise BiasGraphAPIError("The evaluator returned no parsed audit.")
            latency = time.perf_counter() - started
            return parsed, latency, self._usage(response)
        except Exception as exc:
            if isinstance(exc, BiasGraphAPIError):
                raise
            raise BiasGraphAPIError(
                f"Evaluator request failed for {evaluator_model}: {exc}"
            ) from exc
