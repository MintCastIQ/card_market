import json
import os
from typing import Any, Dict, List, Optional
import requests


class LLMClient:
    """
    Open WebUI API client for MintCastIQ.
    Calls Open WebUI's OpenAI-compatible /api/chat/completions endpoint so each
    domain-specific Workspace model applies its own saved system prompt,
    Knowledge collections, and inference parameters.
    """

    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        default_model: str = "mintcastiq-checklist-preprocess",
        timeout: int = 180,
    ) -> None:
        resolved_url = base_url or os.getenv(
            "OPENWEBUI_BASE_URL", "http://192.168.1"
        )
        self.base_url = resolved_url.rstrip("/")
        self.api_key = (
            api_key if api_key is not None else os.getenv("OPENWEBUI_API_KEY", "")
        )
        self.model = default_model
        self.timeout = timeout

    def set_model(self, model_name: str) -> None:
        self.model = model_name

    def _headers(self) -> Dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    @staticmethod
    def _strip_code_fences(text: str) -> str:
        cleaned = text.strip()
        if cleaned.startswith("```"):
            lines = cleaned.splitlines()
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            cleaned = "\n".join(lines).strip()
        return cleaned

    def run_prompt(
        self,
        input_text: str,
        prompt: Optional[str] = None,
        json_mode: bool = True,
        model: Optional[str] = None,
    ) -> Any:
        """
        Send a request to an Open WebUI Workspace model.
        When `prompt` is None, only the `user` message is sent so Open WebUI's
        saved Workspace system prompt governs the model without override.
        """
        active_model = model or self.model
        messages: List[Dict[str, str]] = []

        if prompt:
            messages.append({"role": "system", "content": prompt})
        messages.append({"role": "user", "content": input_text})

        payload: Dict[str, Any] = {
            "model": active_model,
            "messages": messages,
            "temperature": 0.0,
            "max_tokens": 4096,
        }

        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        resp = requests.post(
            f"{self.base_url}/chat/completions",
            headers=self._headers(),
            json=payload,
            timeout=self.timeout,
        )
        resp.raise_for_status()

        content = resp.json()["choices"][0]["message"]["content"]
        cleaned = self._strip_code_fences(content)

        if json_mode:
            return json.loads(cleaned)
        return cleaned

    def run_vision_prompt(
        self,
        image_b64: str,
        user_text: str = "Extract card details from this scan.",
        prompt: Optional[str] = None,
        json_mode: bool = True,
        model: Optional[str] = None,
    ) -> Any:
        active_model = model or self.model
        messages: List[Dict[str, Any]] = []

        if prompt:
            messages.append({"role": "system", "content": prompt})

        messages.append(
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": user_text},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/png;base64,{image_b64}"},
                    },
                ],
            }
        )

        payload: Dict[str, Any] = {
            "model": active_model,
            "messages": messages,
            "temperature": 0.0,
            "max_tokens": 4096,
        }

        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        resp = requests.post(
            f"{self.base_url}/chat/completions",
            headers=self._headers(),
            json=payload,
            timeout=self.timeout,
        )
        resp.raise_for_status()

        content = resp.json()["choices"][0]["message"]["content"]
        cleaned = self._strip_code_fences(content)

        if json_mode:
            return json.loads(cleaned)
        return cleaned
