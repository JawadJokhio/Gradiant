import asyncio
import json
import unittest
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

from starlette.datastructures import Headers, UploadFile

from app.api.ocr_routes import extract_text_from_image
from app.models.schemas import OCRResult
from app.services.ocr_service import NO_TEXT_SENTINEL, OCRService, OCRValidationError


class StubLLM:
    def __init__(self, text_response="", vision_response=""):
        self.text_response = text_response
        self.vision_response = vision_response
        self.text_calls = []

    def generate_response(self, system_prompt, user_prompt, **kwargs):
        self.text_calls.append((system_prompt, user_prompt))
        return self.text_response

    def generate_vision_response(self, system_prompt, user_prompt, image_base64):
        return self.vision_response


class FakeOCRService(OCRService):
    def __init__(self, llm_service, result: OCRResult):
        super().__init__(llm_service=llm_service)
        self._result = result

    def extract_text_from_base64(self, image_base64: str, mode: str = "auto") -> OCRResult:
        return self._result


def make_upload(content=b"fake-image-bytes", content_type="image/png", filename="test.png"):
    return UploadFile(
        file=BytesIO(content),
        filename=filename,
        headers=Headers({"content-type": content_type}),
    )


class OCRValidationTests(unittest.TestCase):
    def test_has_meaningful_text_rejects_empty_sentinel_and_refusal_prose(self):
        for bad in (
            "",
            "   ",
            "...",
            NO_TEXT_SENTINEL,
            "There is no text visible in this image.",
            "No readable text found.",
        ):
            self.assertFalse(OCRService.has_meaningful_text(bad), f"Expected False for {bad!r}")

        self.assertTrue(OCRService.has_meaningful_text("Solve 2x + 5 = 11"))
        self.assertTrue(OCRService.has_meaningful_text("2+2=4"))
        self.assertTrue(OCRService.has_meaningful_text("پاکستان کی تاریخ"))

    def test_gemini_ocr_converts_no_text_sentinel_to_empty_result(self):
        svc = OCRService(llm_service=StubLLM(vision_response=NO_TEXT_SENTINEL))
        result = svc._gemini_ocr("AAAA", start=0.0)
        self.assertEqual(result.raw_text, "")
        self.assertEqual(result.confidence, 0.0)
        self.assertEqual(result.blocks, [])

    def test_validate_rejects_no_text_with_no_text_code(self):
        svc = OCRService(llm_service=StubLLM())
        with self.assertRaises(OCRValidationError) as ctx:
            svc.validate_extracted_text("", subject="history")
        self.assertEqual(ctx.exception.code, "NO_TEXT")

    def test_validate_rejects_out_of_syllabus_world_history_immediately(self):
        llm = StubLLM()
        svc = OCRService(llm_service=llm)
        with self.assertRaises(OCRValidationError) as ctx:
            svc.validate_extracted_text("Describe the causes of the French Revolution in 1789.", subject="history")
        self.assertEqual(ctx.exception.code, "IRRELEVANT_CONTENT")
        self.assertIn("irrelevant content", ctx.exception.message.lower())
        self.assertEqual(len(llm.text_calls), 0)

    def test_validate_uses_llm_classifier_to_reject_irrelevant_menu_or_meme(self):
        llm = StubLLM(text_response=json.dumps({
            "relevant": False,
            "detectedSubject": "none",
            "reason": "Appears to be a restaurant menu.",
        }))
        svc = OCRService(llm_service=llm)
        with self.assertRaises(OCRValidationError) as ctx:
            svc.validate_extracted_text("Burger 450, Fries 200, Cold Drink 120", subject="physics")
        self.assertEqual(ctx.exception.code, "IRRELEVANT_CONTENT")
        self.assertEqual(ctx.exception.reason, "Appears to be a restaurant menu.")

    def test_validate_accepts_valid_text_for_all_six_caie_subjects(self):
        svc = OCRService(llm_service=StubLLM())
        samples = [
            ("history", "Explain the causes of the War of Independence 1857."),
            ("geography", "Describe the factors affecting rainfall from the monsoon in Pakistan."),
            ("islamiat", "Explain the importance of the Hadith and Sunnah in Islam."),
            ("physics", "Calculate the acceleration when a force of 20 N acts on a 4 kg mass."),
            ("economics", "Explain how price elasticity of demand affects total revenue."),
            ("math", "Solve x² + 5x + 6 = 0"),
        ]
        for subject, text in samples:
            matched = svc.validate_extracted_text(text, subject=subject)
            self.assertEqual(matched, subject)

    def test_validate_without_subject_checks_all_supported_subjects(self):
        svc = OCRService(llm_service=StubLLM())
        matched = svc.validate_extracted_text("Calculate the velocity and acceleration using force = mass x acceleration.")
        self.assertEqual(matched, "physics")

    def test_validate_fails_open_when_classifier_llm_is_offline(self):
        svc = OCRService(llm_service=StubLLM(text_response="Intelligence engines offline: failed."))
        matched = svc.validate_extracted_text("Some ambiguous academic sentence.", subject="history")
        self.assertEqual(matched, "history")

    def test_answer_purpose_accepts_short_academic_answer(self):
        llm = StubLLM(text_response=json.dumps({
            "relevant": True,
            "detectedSubject": "history",
            "reason": "Plausible short student answer.",
        }))
        svc = OCRService(llm_service=llm)
        matched = svc.validate_extracted_text("They lacked unity and weapons.", subject="history", purpose="answer")
        self.assertEqual(matched, "history")
        self.assertIn("student's written answer", llm.text_calls[0][0])

    def test_ocr_route_returns_422_for_no_text_and_irrelevant_content(self):
        no_text_res = OCRResult(raw_text="", confidence=0.0, blocks=[], language_detected="unknown", processing_time_ms=1.0)
        with patch("app.api.ocr_routes.extract_base64_from_file", return_value="AAAA"):
            resp = asyncio.run(
                extract_text_from_image(
                    image=make_upload(),
                    mode="auto",
                    subject="history",
                    purpose="question",
                    ocr_service=FakeOCRService(StubLLM(), no_text_res),
                )
            )
        self.assertEqual(resp.status_code, 422)
        body = json.loads(resp.body)
        self.assertEqual(body["code"], "NO_TEXT")

        menu_res = OCRResult(raw_text="Pizza $12, Pasta $10", confidence=0.9, blocks=[], language_detected="en", processing_time_ms=1.0)
        menu_llm = StubLLM(text_response=json.dumps({"relevant": False, "detectedSubject": "none", "reason": "Food menu."}))
        with patch("app.api.ocr_routes.extract_base64_from_file", return_value="AAAA"):
            resp2 = asyncio.run(
                extract_text_from_image(
                    image=make_upload(),
                    mode="auto",
                    subject="physics",
                    purpose="question",
                    ocr_service=FakeOCRService(menu_llm, menu_res),
                )
            )
        self.assertEqual(resp2.status_code, 422)
        body2 = json.loads(resp2.body)
        self.assertEqual(body2["code"], "IRRELEVANT_CONTENT")
        self.assertIn("irrelevant content", body2["detail"].lower())

        valid_res = OCRResult(raw_text="Solve 2x + 4 = 10", confidence=0.95, blocks=[], language_detected="en", processing_time_ms=1.0)
        with patch("app.api.ocr_routes.extract_base64_from_file", return_value="AAAA"):
            resp3 = asyncio.run(
                extract_text_from_image(
                    image=make_upload(),
                    mode="auto",
                    subject="math",
                    purpose="question",
                    ocr_service=FakeOCRService(StubLLM(), valid_res),
                )
            )
        self.assertIsInstance(resp3, OCRResult)
        self.assertEqual(resp3.raw_text, "Solve 2x + 4 = 10")


if __name__ == "__main__":
    unittest.main()
