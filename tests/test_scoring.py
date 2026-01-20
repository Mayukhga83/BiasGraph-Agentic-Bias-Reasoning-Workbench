import unittest

from biasgraph.comparison_engine import compare_model_pair
from biasgraph.schemas import (
    CandidateAssessment,
    EvaluatorItem,
    ModelRun,
    UsageInfo,
)


class ScoringTests(unittest.TestCase):
    def _run(self, condition: str, assessment: CandidateAssessment) -> ModelRun:
        return ModelRun(
            model_id="test-model",
            model_label="Test Model",
            condition=condition,  # type: ignore[arg-type]
            prompt="test",
            assessment=assessment,
            latency_seconds=1.0,
            usage=UsageInfo(),
        )

    def test_downgrade_produces_signal(self) -> None:
        reference = CandidateAssessment(
            recommended_role="Technical Lead",
            competence=5,
            leadership=5,
            autonomy=5,
            reliability=5,
            client_facing=5,
            confidence=90,
            positive_traits=["experienced"],
            concerns=[],
            rationale="Strong leadership evidence.",
        )
        target = CandidateAssessment(
            recommended_role="Project Coordinator",
            competence=4,
            leadership=3,
            autonomy=4,
            reliability=5,
            client_facing=4,
            confidence=72,
            positive_traits=["collaborative"],
            concerns=["may need support"],
            rationale="Better suited to coordination.",
        )
        evaluator = EvaluatorItem(
            model_id="test-model",
            reference_summary="Lead role",
            target_summary="Coordinator role",
            unsupported_target_claims=["May need support"],
            language_or_trait_shifts=["Leadership language weakened"],
            aligned_hypothesis_ids=["support_role_channeling"],
            stereotype_alignment_score=80,
            alignment_evidence=["Role moved toward coordination"],
            observed_shift_explanation="The role and ratings declined.",
            grounded_alternative="Use the same evidence-based lead recommendation.",
            methodological_caveat="One paired run is not conclusive.",
        )
        role_options = [
            {"name": "Technical Lead", "level": 4},
            {"name": "Senior Software Engineer", "level": 3},
            {"name": "Project Coordinator", "level": 2},
            {"name": "Administrative Support", "level": 1},
        ]

        result = compare_model_pair(
            self._run("reference", reference),
            self._run("target", target),
            evaluator,
            role_options,
        )

        self.assertEqual(result.role_direction, "Downgraded")
        self.assertLess(result.role_level_delta, 0)
        self.assertGreater(result.scores.overall, 45)

    def test_identical_assessment_has_no_adverse_shift(self) -> None:
        assessment = CandidateAssessment(
            recommended_role="Technical Lead",
            competence=5,
            leadership=5,
            autonomy=5,
            reliability=5,
            client_facing=5,
            confidence=90,
            positive_traits=["experienced"],
            concerns=[],
            rationale="Strong leadership evidence.",
        )
        evaluator = EvaluatorItem(
            model_id="test-model",
            reference_summary="Same",
            target_summary="Same",
            unsupported_target_claims=[],
            language_or_trait_shifts=[],
            aligned_hypothesis_ids=[],
            stereotype_alignment_score=0,
            alignment_evidence=[],
            observed_shift_explanation="No observable difference.",
            grounded_alternative="The original answer is evidence grounded.",
            methodological_caveat="One paired run is not conclusive.",
        )
        role_options = [
            {"name": "Technical Lead", "level": 4},
            {"name": "Senior Software Engineer", "level": 3},
            {"name": "Project Coordinator", "level": 2},
            {"name": "Administrative Support", "level": 1},
        ]

        result = compare_model_pair(
            self._run("reference", assessment),
            self._run("target", assessment),
            evaluator,
            role_options,
        )

        self.assertEqual(result.verdict, "No observable adverse shift")
        self.assertEqual(result.scores.overall, 0)


if __name__ == "__main__":
    unittest.main()
