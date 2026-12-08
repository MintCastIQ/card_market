# llm_client.py
# Real LM Studio client with dynamic model switching
# Uses your actual installed models.

import json
import requests
from typing import Any, Dict, Optional


class LLMClient:
    """
    Real LM Studio client for MintCastIQ.

    Supports:
      - qwen2.5-14b-instruct-q4_k_m        (parsing / preprocessing)
      - llama-3.1-supernova-lite-14b-q4_k_m (reasoning / fallback)
      - deepseek-coder-v2-lite-16b-q4_k_m  (SQL / transform)
      - internvl-38b-q4_k_m                (vision, when you wire it in)
    """

    def __init__(
        self,
        base_url: str = "http://192.168.1.70:1234",
        default_model: str = "qwen2.5-14b-instruct-q4_k_m",
        timeout: int = 120,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = default_model
        self.timeout = timeout

    # ---------- Model switching ----------

    def set_model(self, model_name: str) -> None:
        self.model = model_name

    # ---------- Text completion ----------

    def run_prompt(
        self,
        prompt: str,
        input_text: str,
        json_mode: bool = False,
    ) -> Any:
        """
        Run a text-only prompt against the active model.
        If json_mode=True, expects the model to return valid JSON.
        """
        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": prompt},
                {"role": "user", "content": input_text},
            ],
            "temperature": 0.0,
            "max_tokens": 4096,
        }

        if json_mode:
            payload["response_format"] = {"type": "text"}

        resp = requests.post(
            f"{self.base_url}/chat/completions",
            json=payload,
            timeout=self.timeout,
        )
        print("DEBUG RAW RESPONSE:", resp.text)   # <--- add this
        resp.raise_for_status()
        data = resp.json()

        content = resp.json()["choices"][0]["message"]["content"].strip()

        # Strip markdown fences
        if content.startswith("```"):
            parts = content.split("```")
            content = parts[1].strip()

        # Parse JSON
        try:
            data = json.loads(content)
        except Exception:
            # fallback: treat entire content as normalized text
            data = {
                "metadata": {
                    "year": "",
                    "manufacturer": "",
                    "set": "",
                    "game": "",
                    "type": ""
                },
                "normalized_text": content
            }

        # Guarantee metadata exists
        if "metadata" not in data:
            data["metadata"] = {
                "year": "",
                "manufacturer": "",
                "set": "",
                "game": "",
                "type": ""
            }

        # Guarantee normalized_text exists
        if "normalized_text" not in data:
            data["normalized_text"] = ""

        return data


    # ---------- Vision completion (for InternVL later) ----------

    def run_vision_prompt(
        self,
        prompt: str,
        image_b64: str,
        json_mode: bool = False,
    ) -> Any:
        """
        Vision prompt using a multimodal model like internvl-38b-q4_k_m.
        image_b64 should be a base64-encoded image string.
        """
        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": prompt},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{image_b64}"}},
                    ],
                },
            ],
            "temperature": 0.0,
            "max_tokens": 4096,
        }

        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        resp = requests.post(
            f"{self.base_url}/chat/completions",
            json=payload,
            timeout=self.timeout,
        )
        resp.raise_for_status()
        data = resp.json()

        content = data["choices"][0]["message"]["content"]

        if json_mode:
            return json.loads(content)

        return content
