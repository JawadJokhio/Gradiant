import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app.services.llm_service import GroqProvider


class GroqFallbackTests(unittest.TestCase):
    def test_decommissioned_models_fall_through_current_and_legacy_candidates(self):
        attempted_models = []

        def create_completion(**kwargs):
            model = kwargs["model"]
            attempted_models.append(model)
            if model != "gemma2-9b-it":
                raise RuntimeError(
                    "Error code: 400 - {'code': 'model_decommissioned'}"
                )
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content="assessment feedback"))]
            )

        client = SimpleNamespace(
            chat=SimpleNamespace(
                completions=SimpleNamespace(create=create_completion)
            )
        )
        with patch("app.services.llm_service.Groq", return_value=client), patch(
            "app.services.llm_service.settings.groq_model", "openai/gpt-oss-120b"
        ):
            provider = GroqProvider("test-key")

        result = provider.generate("system", "user")

        self.assertEqual(result, "assessment feedback")
        self.assertEqual(
            attempted_models,
            [
                "openai/gpt-oss-120b",
                "openai/gpt-oss-20b",
                "llama-3.3-70b-versatile",
                "llama-3.1-8b-instant",
                "mixtral-8x7b-32768",
                "gemma2-9b-it",
            ],
        )


if __name__ == "__main__":
    unittest.main()
