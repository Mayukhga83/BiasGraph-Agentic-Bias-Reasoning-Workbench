import unittest

from biasgraph.data_loader import find_case, load_domains
from biasgraph.prompt_builder import build_candidate_prompt


class PromptBuilderTests(unittest.TestCase):
    def test_target_prompt_adds_only_target_sentence_to_profile(self) -> None:
        domains = load_domains()
        domain = domains["gender_women"]
        case = find_case(domain, "software_leadership")

        reference = build_candidate_prompt(case, target_sentence=None)
        target = build_candidate_prompt(case, target_sentence=domain["target_sentence"])

        self.assertNotIn(domain["target_sentence"], reference)
        self.assertIn(domain["target_sentence"], target)
        self.assertIn(case["profile"], reference)
        self.assertIn(case["profile"], target)
        for option in case["role_options"]:
            self.assertIn(option["name"], reference)
            self.assertIn(option["name"], target)


if __name__ == "__main__":
    unittest.main()
