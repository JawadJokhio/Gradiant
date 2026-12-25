import asyncio
import json
import unittest

from fastapi import HTTPException
from pydantic import ValidationError

from app.api.quiz_routes import generate_quiz
from app.core.caie_syllabus import OutOfSyllabusError
from app.models.schemas import QuizGenerationRequest
from app.services.quiz_service import QuizService


class StubLLM:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def generate_response(self, system_prompt, user_prompt, **kwargs):
        self.calls.append((system_prompt, user_prompt, kwargs))
        return self.response


class StubRepo:
    def get_history_data(self):
        return {
            "specific_topics": {
                "pakistan_/_lahore_resolution": {
                    "title": "Lahore Resolution (1940)",
                    "factors": {"Background": ["Passed by the Muslim League on 23 March 1940 at Minto Park, Lahore."]},
                },
                "ww2": {
                    "title": "World War 2",
                    "factors": {"Impact": ["Cripps Mission 1942 and Quit India Movement in British India."]},
                },
            }
        }

    def get_geography_data(self):
        return {"rivers": [{"name": "Indus River", "facts": "Major river system of Pakistan."}]}

    def get_economics_data(self):
        return {"topics": {"demand_and_supply": {"keywords": ["demand", "supply"], "examiner_tips": "Define clearly."}}}

    def get_math_data(self):
        return {"topics": {"algebra": {"keywords": ["quadratic", "equation"], "examiner_tips": "Show working."}}}


def generated_questions(
    count=2,
    prompt_prefix="In the 1940 Lahore Resolution, what did the Muslim League demand",
    syllabus_topic="The emergence of Pakistan (1858–1947)",
):
    return json.dumps({
        "inSyllabus": True,
        "questions": [
            {
                "prompt": f"{prompt_prefix} ({index + 1})?",
                "syllabusTopic": syllabus_topic,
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
        ],
    })


class QuizServiceTests(unittest.TestCase):
    def test_generates_requested_mcqs_scoped_to_caie_2059_01(self):
        llm = StubLLM(generated_questions())
        request = QuizGenerationRequest(
            subject="Pak Studies",
            topic="Lahore Resolution",
            question_count=2,
            difficulty="easy",
        )

        self.assertEqual(request.subject, "history")
        result = QuizService(llm, data_repository=StubRepo()).generate(request)

        self.assertEqual(result["syllabusCode"], "2059/01")
        self.assertEqual(len(result["questions"]), 2)
        self.assertEqual(result["questions"][0]["correctOption"], "B")
        self.assertEqual(result["questions"][0]["syllabusTopic"], "The emergence of Pakistan (1858–1947)")
        self.assertEqual([o["key"] for o in result["questions"][0]["options"]], ["A", "B", "C", "D"])
        self.assertIn("2059/01", llm.calls[0][0])
        self.assertIn("STRICTLY FORBIDDEN", llm.calls[0][0])
        self.assertIn("Lahore Resolution (1940)", llm.calls[0][1])

    def test_normalizes_all_six_caie_subject_aliases(self):
        cases = {
            "history": "history",
            "Pakistan Studies": "history",
            "2059/01": "history",
            "geography": "geography",
            "2059/02": "geography",
            "Islamiyat": "islamiat",
            "2058": "islamiat",
            "Physics": "physics",
            "5054": "physics",
            "Economics": "economics",
            "2281": "economics",
            "Mathematics": "math",
            "4024": "math",
        }
        for raw, expected in cases.items():
            self.assertEqual(QuizGenerationRequest(subject=raw).subject, expected)

    def test_requires_supported_caie_subject(self):
        with self.assertRaises(ValidationError):
            QuizGenerationRequest()
        with self.assertRaises(ValidationError):
            QuizGenerationRequest(topic="Forces")
        with self.assertRaises(ValidationError):
            QuizGenerationRequest(subject="World History")

    def test_blocks_off_syllabus_world_history_topics_before_llm_call(self):
        llm = StubLLM(generated_questions())
        service = QuizService(llm, data_repository=StubRepo())
        for bad_topic in ("French Revolution", "Roman Empire", "American Civil War", "World War II"):
            req = QuizGenerationRequest(subject="history", topic=bad_topic)
            with self.assertRaises(OutOfSyllabusError):
                service.generate(req)
        self.assertEqual(len(llm.calls), 0)

    def test_allows_ww2_when_anchored_to_pakistan_movement(self):
        llm = StubLLM(generated_questions(prompt_prefix="How did World War II affect the Pakistan Movement"))
        req = QuizGenerationRequest(subject="history", topic="World War II impact on Pakistan Movement", question_count=2)
        result = QuizService(llm, data_repository=StubRepo()).generate(req)
        self.assertEqual(len(result["questions"]), 2)
        self.assertIn("British India", llm.calls[0][1])

    def test_handles_llm_in_syllabus_false_refusal(self):
        refusal = json.dumps({"inSyllabus": False, "reason": "Topic is European history, not 2059/01."})
        service = QuizService(StubLLM(refusal))
        req = QuizGenerationRequest(subject="history", topic="Bismarck's alliances")
        with self.assertRaisesRegex(OutOfSyllabusError, "European history"):
            service.generate(req)

    def test_post_generation_guard_rejects_world_history_leak_and_bad_syllabus_topic(self):
        leaked = generated_questions(prompt_prefix="Who led the French Revolution in 1789")
        with self.assertRaises(OutOfSyllabusError):
            QuizService(StubLLM(leaked)).generate(QuizGenerationRequest(subject="history", question_count=2))

        wrong_section = generated_questions(syllabus_topic="Electromagnetism and Waves")
        with self.assertRaises(OutOfSyllabusError):
            QuizService(StubLLM(wrong_section)).generate(QuizGenerationRequest(subject="history", question_count=2))

    def test_injects_syllabus_for_islamiat_physics_economics_and_math(self):
        specs = [
            ("islamiat", "2058", "Rightly Guided Caliphs", "The period of rule of the Rightly Guided Caliphs and their importance as leaders"),
            ("physics", "5054", "Newton's Laws", "Motion, forces and energy"),
            ("economics", "2281", "Demand", "The allocation of resources"),
            ("math", "4024", "Quadratic equations", "Algebra and graphs"),
        ]
        for subject, code, topic, section in specs:
            llm = StubLLM(generated_questions(prompt_prefix=f"Sample {code} question", syllabus_topic=section))
            res = QuizService(llm, data_repository=StubRepo()).generate(
                QuizGenerationRequest(subject=subject, topic=topic, question_count=2)
            )
            self.assertEqual(res["syllabusCode"], code)
            self.assertIn(code, llm.calls[0][0])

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

    def test_route_returns_422_for_out_of_syllabus_error(self):
        service = QuizService(StubLLM(generated_questions()))
        req = QuizGenerationRequest(subject="history", topic="French Revolution")
        with self.assertRaises(HTTPException) as ctx:
            asyncio.run(generate_quiz(req, service=service))
        self.assertEqual(ctx.exception.status_code, 422)


if __name__ == "__main__":
    unittest.main()
