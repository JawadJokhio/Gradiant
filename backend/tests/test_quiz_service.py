import json
import unittest

from pydantic import ValidationError

from app.models.schemas import QuizGenerationRequest
from app.services.quiz_service import QuizService


class StubLLM:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def generate_response(self, system_prompt, user_prompt, **kwargs):
        self.calls.append((system_prompt, user_prompt, kwargs))
        return self.response


def generated_questions(count=2):
    return json.dumps({
        "questions": [
            {
                "prompt": f"Question {index + 1}?",
                "options": [
                    {"key": "A", "text": "First option"},
                    {"key": "B", "text": "Second option"},
                    {"key": "C", "text": "Third option"},
                    {"key": "D", "text": "Fourth option"},
                ],
                "correctOption": "B",
                "marks": 1,
            }
            for index in range(count)
        ]
    })


class QuizServiceTests(unittest.TestCase):
    def test_generates_requested_mcqs_for_subject_and_topic(self):
        llm = StubLLM(generated_questions())
        request = QuizGenerationRequest(
            subject="history",
            topic="Pakistan Movement",
            question_count=2,
            difficulty="easy",
        )

        result = QuizService(llm).generate(request)

        self.assertEqual(len(result["questions"]), 2)
        self.assertEqual(result["questions"][0]["correctOption"], "B")
        self.assertEqual([option["key"] for option in result["questions"][0]["options"]], ["A", "B", "C", "D"])
        self.assertIn("Pakistan Movement", llm.calls[0][1])
        self.assertIn("history", llm.calls[0][1])

    def test_accepts_subject_only_or_topic_only_requests(self):
        self.assertEqual(QuizGenerationRequest(subject="history").subject, "history")
        self.assertEqual(QuizGenerationRequest(topic="Forces").topic, "Forces")

    def test_requires_subject_or_topic(self):
        with self.assertRaises(ValidationError):
            QuizGenerationRequest()

    def test_rejects_wrong_question_count_and_duplicate_options(self):
        request = QuizGenerationRequest(subject="history", question_count=2)
        with self.assertRaisesRegex(ValueError, "unexpected number"):
            QuizService(StubLLM(generated_questions(count=1))).generate(request)

        response = json.loads(generated_questions())
        response["questions"][0]["options"][1]["text"] = "First option"
        with self.assertRaisesRegex(ValueError, "distinct"):
            QuizService(StubLLM(json.dumps(response))).generate(request)

    def test_reports_when_ai_providers_are_unavailable(self):
        service = QuizService(StubLLM("Intelligence engines offline: providers failed."))
        request = QuizGenerationRequest(subject="history")

        with self.assertRaisesRegex(RuntimeError, "engines offline"):
            service.generate(request)


if __name__ == "__main__":
    unittest.main()
