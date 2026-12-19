import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.api.assessment_routes import assessment_history, assessment_progress, evaluate_student_answer
from app.models.schemas import AssessmentProgressResponse, AssessmentRequest
from app.services.assessment_progress_service import build_assessment_progress
from app.services.assessment_service import AssessmentService
from app.utils import session_store


class StubLLM:
    def __init__(self, response):
        self.response = response

    def generate_response(self, system_prompt, user_prompt, **kwargs):
        return self.response


def valid_response():
    return json.dumps({
        "marks_awarded": 1,
        "criteria": [
            {
                "criterion": "Knowledge",
                "marks_awarded": 1,
                "marks_available": 1,
                "evidence": "Relevant fact",
                "feedback": "Good point.",
            },
            {
                "criterion": "Explanation",
                "marks_awarded": 0,
                "marks_available": 1,
                "evidence": "No causal link stated",
                "feedback": "Explain the link.",
            },
        ],
        "strengths": ["Relevant point"],
        "improvements": ["Explain the point"],
        "overall_feedback": "Develop the explanation.",
        "confidence": "high",
    })


class AssessmentServiceTests(unittest.TestCase):
    def make_request(self, subject="history", marking_criteria="Knowledge and explanation"):
        return AssessmentRequest(
            subject=subject,
            question_text="Explain one factor.",
            answer_text="One factor is X.",
            marks_available=2,
            marking_criteria=marking_criteria,
        )

    def test_supports_all_existing_subjects_as_provisional(self):
        for subject in ("history", "geography", "economics", "islamiat", "physics", "math"):
            with self.subTest(subject=subject):
                service = AssessmentService(StubLLM(valid_response()))
                result = service.evaluate(self.make_request(subject=subject))
                self.assertEqual(result["subject"], subject)
                self.assertEqual(result["marks_awarded"], 1)
                self.assertTrue(result["provisional"])
                self.assertEqual(result["marking_basis"], "provided_criteria")

    def test_without_criteria_is_labelled_as_indicative(self):
        service = AssessmentService(StubLLM(valid_response()))
        result = service.evaluate(self.make_request(marking_criteria=None))
        self.assertEqual(result["marking_basis"], "indicative_estimate")
        self.assertTrue(result["provisional"])
        self.assertEqual(result["confidence"], "medium")

    def test_rejects_inconsistent_criterion_totals(self):
        response = json.loads(valid_response())
        response["criteria"][0]["marks_awarded"] = 2
        service = AssessmentService(StubLLM(json.dumps(response)))
        with self.assertRaises(ValueError):
            service.evaluate(self.make_request())

    def test_assessment_history_round_trips_without_changing_interactions(self):
        service = AssessmentService(StubLLM(valid_response()))
        result = service.evaluate(self.make_request())
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.object(session_store, "SESSION_DIR", Path(temp_dir)):
                session_store.log_interaction("student-1", "history", "general", "Old interaction", 4, None, "text")
                session_store.save_assessment("student-1", result)
                self.assertEqual(len(session_store.get_session_interactions("student-1")), 1)
                saved = session_store.get_session_assessments("student-1")
                self.assertEqual(len(saved), 1)
                self.assertEqual(saved[0]["answer_text"], "One factor is X.")

    def test_evaluate_and_history_routes_save_only_the_requested_subject(self):
        async def exercise_routes():
            with tempfile.TemporaryDirectory() as temp_dir:
                with patch.object(session_store, "SESSION_DIR", Path(temp_dir)):
                    result = await evaluate_student_answer(
                        self.make_request(),
                        "student-1",
                        AssessmentService(StubLLM(valid_response())),
                    )
                    history = await assessment_history("student-1", subject="history")
                    self.assertEqual(result.marks_awarded, 1)
                    self.assertEqual(len(history["assessments"]), 1)
                    self.assertEqual(history["assessments"][0]["subject"], "history")

        asyncio.run(exercise_routes())

    def test_progress_requires_repeated_same_rubric_and_excludes_estimates(self):
        attempts = [
            {
                "subject": "physics",
                "topic_tag": "Forces",
                "rubric_id": "same-rubric",
                "marking_basis": "provided_criteria",
                "confidence": "medium",
                "created_at": f"2026-01-0{day}T12:00:00+00:00",
                "criteria": [{"criterion": "Use of formula", "marks_awarded": 0, "marks_available": 1}],
            }
            for day in range(1, 4)
        ]
        attempts.append({
            "subject": "physics",
            "topic_tag": "Forces",
            "rubric_id": "same-rubric",
            "marking_basis": "provided_criteria",
            "confidence": "low",
            "created_at": "2026-01-04T12:00:00+00:00",
            "criteria": [{"criterion": "Use of formula", "marks_awarded": 0, "marks_available": 1}],
        })
        attempts.append({
            "subject": "physics",
            "marking_basis": "indicative_estimate",
            "criteria": [{"criterion": "Use of formula", "marks_awarded": 1, "marks_available": 1}],
        })

        progress = build_assessment_progress(attempts, subject="physics")
        self.assertEqual(progress["total_assessments"], 5)
        self.assertEqual(progress["criteria_based_assessments"], 4)
        self.assertEqual(progress["diagnostic_assessments"], 3)
        self.assertEqual(progress["low_confidence_assessments"], 1)
        self.assertEqual(progress["indicative_assessments"], 1)
        self.assertEqual(len(progress["practice_priorities"]), 1)
        self.assertEqual(progress["practice_priorities"][0]["attempts"], 3)
        self.assertEqual(progress["practice_priorities"][0]["topic_tag"], "Forces")

    def test_progress_route_returns_all_existing_subjects(self):
        async def exercise_route():
            with tempfile.TemporaryDirectory() as temp_dir:
                with patch.object(session_store, "SESSION_DIR", Path(temp_dir)):
                    result = await assessment_progress("student-1", subject=None)
                    response = AssessmentProgressResponse(**result)
                    self.assertEqual(len(response.subject_summaries), 6)
                    self.assertEqual(response.total_assessments, 0)

        asyncio.run(exercise_route())


if __name__ == "__main__":
    unittest.main()