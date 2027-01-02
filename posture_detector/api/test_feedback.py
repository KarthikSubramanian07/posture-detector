"""Run from this folder with: python -m unittest test_feedback

Letta is never contacted: its replies are fixed objects.
"""
import unittest
from unittest import mock

import ai_feedback
from posture_rules import build_prompt, fallback_feedback, find_problems


class AdviceTest(unittest.TestCase):
    def test_bad_posture_is_never_praised(self):
        for metrics in (
            {"posture": 0},
            {"posture": 0, "depth_diff": -3, "chest_roll": 22, "neck_strain": 6},
        ):
            self.assertNotIn("Great", fallback_feedback(metrics))

    def test_advice_names_what_was_measured(self):
        advice = fallback_feedback({"posture": 0, "eye_strain": 8, "chest_roll": 3, "depth_diff": 1})
        self.assertIn("close to the screen", advice)
        self.assertNotIn("torso", advice)

    def test_worst_problem_comes_first(self):
        self.assertEqual(find_problems({"eye_strain": 6, "chest_roll": 40}), ["chest_roll", "eye_strain"])

    def test_prompt_accepts_hidden_body_parts(self):
        prompt = build_prompt({"posture": 0, "eye_strain": 8.0, "chest_roll": None})
        self.assertIn("eye_strain: 8.0", prompt)
        self.assertIn("chest_roll: not visible", prompt)


class LettaTest(unittest.TestCase):
    METRICS = {"posture": 0, "eye_strain": 8.0}

    def ask(self, messages):
        reply = mock.Mock(status_code=200)
        reply.json.return_value = {"messages": messages}
        with mock.patch.object(ai_feedback, "letta_configured", True), \
                mock.patch.object(ai_feedback.requests, "post", return_value=reply) as post:
            return ai_feedback.generate_posture_feedback(self.METRICS), post.call_args.kwargs

    def test_speaks_only_the_assistant_message(self):
        for content in ("Sit back.", [{"type": "text", "text": "Sit back."}]):
            feedback, sent = self.ask([
                {"message_type": "assistant_message", "content": content},
                {"message_type": "reasoning_message", "reasoning": "The user is too close"},
            ])
            self.assertEqual(feedback, "Sit back.")
            self.assertEqual(list(sent["json"]["messages"][0]), ["role", "content"])
            self.assertTrue(sent.get("verify", True))
            self.assertGreater(sent["timeout"], 0)

    def test_falls_back_when_there_is_no_assistant_message(self):
        feedback, _ = self.ask([{"message_type": "reasoning_message", "reasoning": "hidden"}])
        self.assertEqual(feedback, fallback_feedback(self.METRICS))


if __name__ == "__main__":
    unittest.main()
