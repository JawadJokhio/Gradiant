import base64
import json
import requests
from google import genai
from google.genai import types
from abc import ABC, abstractmethod
from groq import Groq
from huggingface_hub import InferenceClient
from app.core.config import settings
from app.core.exceptions import LLMProviderError

class BaseLLMProvider(ABC):
    @abstractmethod
    def generate(self, system_prompt: str, user_prompt: str, max_tokens: int = 2500, temperature: float = 0.3) -> str:
        """Generate response from LLM."""
        pass

class GroqProvider(BaseLLMProvider):
    def __init__(self, api_key: str):
        if not api_key:
            raise ValueError("Groq API key is missing")
        self.client = Groq(api_key=api_key)
        self.model = getattr(settings, "groq_model", "openai/gpt-oss-120b")
        self.fallback_models = [
            self.model,
            "openai/gpt-oss-120b",
            "openai/gpt-oss-20b",
            "llama-3.3-70b-versatile",
            "llama-3.1-8b-instant",
            "mixtral-8x7b-32768",
            "gemma2-9b-it",
        ]

    def generate(self, system_prompt: str, user_prompt: str, max_tokens: int = 2500, temperature: float = 0.3) -> str:
        last_error = None
        tried = set()
        for model_name in self.fallback_models:
            if not model_name or model_name in tried:
                continue
            tried.add(model_name)
            try:
                completion = self.client.chat.completions.create(
                    model=model_name,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt}
                    ],
                    temperature=temperature,
                    max_tokens=max_tokens
                )
                return completion.choices[0].message.content
            except Exception as e:
                last_error = e
                err_str = str(e).lower()
                if any(marker in err_str for marker in ("model_not_found", "decommissioned", "404", "does not exist")):
                    continue
                raise LLMProviderError(f"Groq generation failed: {str(e)}")
        raise LLMProviderError(f"Groq generation failed: {str(last_error)}")

class GroqVisionProvider(BaseLLMProvider):
    def __init__(self, api_key: str):
        if not api_key:
            raise ValueError("Groq API key is missing")
        self.client = Groq(api_key=api_key)
        self.model = "llama-3.2-11b-vision-preview"

    def generate(self, system_prompt: str, user_prompt: str, image_base64: str = None, max_tokens: int = 1500, temperature: float = 0.3) -> str:
        try:
            full_prompt = f"{system_prompt}\n\nUSER REQUEST: {user_prompt}"
            content = [{"type": "text", "text": full_prompt}]
            if image_base64:
                content.append({
                    "type": "image_url",
                    "image_url": {"url": f"data:image/jpeg;base64,{image_base64}"}
                })

            completion = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": content}],
                temperature=temperature,
                max_tokens=max_tokens
            )
            return completion.choices[0].message.content
        except Exception as e:
            raise LLMProviderError(f"Groq vision failed: {str(e)}")

class GeminiProvider(BaseLLMProvider):
    def __init__(self, api_key: str):
        if not api_key:
            raise ValueError("Gemini API key missing")
        # Initialize the new Google GenAI client
        self.client = genai.Client(api_key=api_key)
        self.model_id = getattr(settings, "gemini_model", "gemini-3.5-flash-lite")

    def generate(self, system_prompt: str, user_prompt: str, max_tokens: int = 2000, temperature: float = 0.3) -> str:
        try:
            prompt = f"{system_prompt}\n\nUSER REQUEST: {user_prompt}"
            response = self.client.models.generate_content(
                model=self.model_id,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=temperature,
                    max_output_tokens=max_tokens
                )
            )
            return response.text or ""
        except Exception as e:
            raise LLMProviderError(f"Gemini text failed: {str(e)}")

class GeminiVisionProvider(BaseLLMProvider):
    def __init__(self, api_key: str):
        if not api_key:
            raise ValueError("Gemini API key missing")
        # Initialize the new Google GenAI client
        self.client = genai.Client(api_key=api_key)
        self.model_id = getattr(settings, "gemini_model", "gemini-3.5-flash-lite")

    def generate(self, system_prompt: str, user_prompt: str, image_base64: str = None, max_tokens: int = 1500, temperature: float = 0.3) -> str:
        try:
            prompt = f"{system_prompt}\n\nUSER REQUEST: {user_prompt}"
            
            contents = [prompt]
            if image_base64:
                # Use the new Part.from_bytes for the new SDK
                image_bytes = base64.b64decode(image_base64)
                contents.append(
                    types.Part.from_bytes(data=image_bytes, mime_type="image/jpeg")
                )
            
            response = self.client.models.generate_content(
                model=self.model_id,
                contents=contents,
                config=types.GenerateContentConfig(
                    temperature=temperature,
                    max_output_tokens=max_tokens
                )
            )
            return response.text or ""
        except Exception as e:
            raise LLMProviderError(f"Gemini vision failed: {str(e)}")

class OpenRouterProvider(BaseLLMProvider):
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.url = "https://openrouter.ai/api/v1/chat/completions"

    def generate(self, system_prompt: str, user_prompt: str, max_tokens: int = 2000, temperature: float = 0.3) -> str:
        try:
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            data = {
                "model": "meta-llama/llama-3.1-8b-instruct:free",
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                "temperature": temperature,
                "max_tokens": max_tokens
            }
            res = requests.post(self.url, headers=headers, json=data, timeout=30)
            res.raise_for_status()
            return res.json()["choices"][0]["message"]["content"]
        except Exception as e:
            raise LLMProviderError(f"OpenRouter failed: {str(e)}")

class OpenRouterVisionProvider(BaseLLMProvider):
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.url = "https://openrouter.ai/api/v1/chat/completions"
        self.model = "meta-llama/llama-3.2-11b-vision-instruct:free"

    def generate(self, system_prompt: str, user_prompt: str, image_base64: str = None, max_tokens: int = 1500, temperature: float = 0.3) -> str:
        try:
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            full_prompt = f"{system_prompt}\n\nUSER REQUEST: {user_prompt}"
            content = [{"type": "text", "text": full_prompt}]
            if image_base64:
                content.append({
                    "type": "image_url",
                    "image_url": {"url": f"data:image/jpeg;base64,{image_base64}"}
                })
            data = {
                "model": self.model,
                "messages": [{"role": "user", "content": content}],
                "max_tokens": max_tokens,
                "temperature": temperature
            }
            res = requests.post(self.url, headers=headers, json=data, timeout=60)
            if res.status_code != 200:
                raise Exception(f"OpenRouter Vision API error: {res.text}")
            return res.json()["choices"][0]["message"]["content"]
        except Exception as e:
            raise LLMProviderError(f"OpenRouter Vision failed: {str(e)}")

class HFVisionProvider(BaseLLMProvider):
    def __init__(self, client: InferenceClient):
        self.client = client
        self.model = "llava-hf/llava-1.5-7b-hf"

    def generate(self, system_prompt: str, user_prompt: str, image_base64: str = None, max_tokens: int = 1500, temperature: float = 0.3) -> str:
        try:
            full_prompt = f"{system_prompt}\n\nUSER REQUEST: {user_prompt}"
            content = [{"type": "text", "text": full_prompt}]
            if image_base64:
                content.append({
                    "type": "image_url",
                    "image_url": {"url": f"data:image/jpeg;base64,{image_base64}"}
                })
            response = self.client.chat_completion(
                model=self.model,
                messages=[{"role": "user", "content": content}],
                max_tokens=max_tokens,
                temperature=temperature
            )
            return response.choices[0].message.content
        except Exception as e:
            raise LLMProviderError(f"HF Vision generation failed: {str(e)}")

class HFProvider(BaseLLMProvider):
    def __init__(self, client: InferenceClient):
        self.client = client
        self.model = "Qwen/Qwen2.5-72B-Instruct"

    def generate(self, system_prompt: str, user_prompt: str, max_tokens: int = 2000, temperature: float = 0.3) -> str:
        try:
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ]
            response = self.client.chat_completion(
                messages=messages,
                model=self.model,
                max_tokens=max_tokens,
                temperature=temperature
            )
            return response.choices[0].message.content
        except Exception as e:
            raise LLMProviderError(f"HF generation failed: {str(e)}")

class LLMProviderFactory:
    """Factory Pattern to instantiate available LLM providers based on configuration."""
    
    @staticmethod
    def create_text_providers() -> list[BaseLLMProvider]:
        providers = []
        if settings.groq_api_key:
            if settings.groq_api_key.startswith("gsk_"):
                providers.append(GroqProvider(settings.groq_api_key))
            else:
                print("DEBUG: GROQ_API_KEY format looks invalid for Groq (expected prefix: gsk_)")
                
        if settings.gemini_api_key:
            providers.append(GeminiProvider(settings.gemini_api_key))

        if settings.openrouter_api_key:
            if settings.openrouter_api_key.startswith("sk-or-v1-"):
                providers.append(OpenRouterProvider(settings.openrouter_api_key))
            else:
                print("DEBUG: OPENROUTER_API_KEY format looks invalid (expected prefix: sk-or-v1-)")

        if settings.hf_api_key and settings.hf_api_key != "your_huggingface_api_key_here":
            hf_client = InferenceClient(token=settings.hf_api_key, base_url="https://router.huggingface.co/v1")
            providers.append(HFProvider(hf_client))
            
        return providers

    @staticmethod
    def create_vision_providers() -> list[BaseLLMProvider]:
        providers = []
        # Ordered by fallback priority - Gemini provides native multimodal vision
        if settings.gemini_api_key:
            providers.append(GeminiVisionProvider(settings.gemini_api_key))

        if settings.groq_api_key and settings.groq_api_key.startswith("gsk_"):
            providers.append(GroqVisionProvider(settings.groq_api_key))
            
        if settings.hf_api_key and settings.hf_api_key != "your_huggingface_api_key_here":
            hf_client = InferenceClient(token=settings.hf_api_key, base_url="https://router.huggingface.co/v1")
            providers.append(HFVisionProvider(hf_client))
            
        if settings.openrouter_api_key and settings.openrouter_api_key.startswith("sk-or-v1-"):
            providers.append(OpenRouterVisionProvider(settings.openrouter_api_key))
            
        return providers


class LLMService:
    """
    LLM Service acting as a Strategy Context.
    Uses a Chain of Responsibility pattern for provider fallback.
    """
    def __init__(self):
        self.text_providers = LLMProviderFactory.create_text_providers()
        self.vision_providers = LLMProviderFactory.create_vision_providers()

    @staticmethod
    def _summarize_provider_error(error: Exception) -> str:
        message = str(error)
        lowered = message.lower()

        if "model_decommissioned" in lowered or "decommissioned" in lowered:
            return "configured model is deprecated/decommissioned"
        if "404" in message or "not_found" in lowered or "not found" in lowered:
            return "model not found or unavailable for your account"
        if "401" in message or "unauthorized" in lowered or "authentication" in lowered:
            return "auth failed (invalid/revoked API key)"
        if "invalid_argument" in lowered or "api_key_invalid" in lowered or "api key not valid" in lowered:
            return "invalid API key"
        if "403" in message or "permission" in lowered or "access" in lowered:
            return "access denied (billing/model permission)"
        if "429" in message or "quota" in lowered or "rate limit" in lowered:
            return "quota/rate limit exceeded"
        if "timeout" in lowered:
            return "request timeout"
        return "runtime request failed"

    def generate_response(self, system_prompt: str, user_prompt: str, **kwargs) -> str:
        """Strategy/Chain of Responsibility: Fallback through configured text providers."""
        for provider in self.text_providers:
            try:
                return provider.generate(system_prompt, user_prompt, **kwargs)
            except Exception as e:
                provider_name = provider.__class__.__name__.replace('Provider', '')
                print(f"DEBUG: {provider_name} generation failed, falling back... Error: {str(e)}")

        return "Intelligence engines offline: All providers failed. Please check your API keys."

    def generate_vision_response(self, system_prompt: str, user_prompt: str, image_base64: str) -> str:
        """Strategy/Chain of Responsibility: Fallback through configured vision providers."""
        if not self.vision_providers:
            return (
                "Vision engines offline: No provider is configured. "
                "Set at least one of GEMINI_API_KEY, OPENROUTER_API_KEY, or HF_API_KEY in .env."
            )

        provider_errors = {}
        configured_provider_names = []

        for provider in self.vision_providers:
            provider_name = provider.__class__.__name__.replace('VisionProvider', '')
            configured_provider_names.append(provider_name)
            try:
                return provider.generate(system_prompt, user_prompt, image_base64=image_base64)
            except Exception as e:
                provider_errors[provider_name] = self._summarize_provider_error(e)
                print(f"DEBUG: {provider_name} Vision failed, falling back... Error: {str(e)}")

        if provider_errors:
            details = "; ".join(f"{name}: {reason}" for name, reason in provider_errors.items())
            return (
                "Vision engines offline: Configured providers failed at runtime "
                f"({', '.join(configured_provider_names)}). Details: {details}."
            )

        return (
            "Vision engines offline: Configured providers failed at runtime "
            f"({', '.join(configured_provider_names)}). Please verify API keys, billing, and model access."
        )
