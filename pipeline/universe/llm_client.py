import json
import re
import time
from typing import Any, Dict, List, Optional
import requests
from json_repair import repair_json
from pipeline.config import CONFIG


class LLMClient:
    """
    Resilient Open WebUI API client for MintCastIQ.
    - Uses connection pooling (requests.Session).
    - Defers model parameters (temperature, max_tokens, num_ctx) to Open WebUI Workspace models.
    - Strips Qwen3 <think> blocks and markdown fences.
    - Recovers from minor JSON syntax glitches via raw_decode + json_repair.
    - Automatically retries transient ReadTimeouts, 5xx errors, or unparseable responses.
    """

    def __init__(
        self,
        base_url: str = CONFIG.base_url,
        api_key: str = CONFIG.api_key,
        default_model: str = CONFIG.preprocess_model,
        timeout: int = CONFIG.timeout,
        max_retries: int = 3,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = default_model
        self.timeout = timeout
        self.max_retries = max_retries

        self.session = requests.Session()
        self.session.headers.update({"Content-Type": "application/json"})
        if self.api_key:
            self.session.headers.update({"Authorization": f"Bearer {self.api_key}"})

    def set_model(self, model_name: str) -> None:
        self.model = model_name

    @staticmethod
    def _clean_response(text: str) -> str:
        # Remove Qwen3 <think>...</think> reasoning blocks if emitted
        cleaned = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()

        # Strip markdown code fences if present
        if cleaned.startswith("```"):
            lines = cleaned.splitlines()
            if lines and lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            cleaned = "\n".join(lines).strip()

        return cleaned

    @staticmethod
    def _parse_json_resilient(cleaned: str, model_name: str) -> Dict[str, Any]:
        start_idx = cleaned.find("{")
        if start_idx == -1:
            raise ValueError(
                f"No JSON object found in response from {model_name}: {cleaned[:200]!r}"
            )

        decoder = json.JSONDecoder()
        try:
            obj, _ = decoder.raw_decode(cleaned, idx=start_idx)
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            pass

        # Fallback: repair minor LLM syntax slips (trailing commas, stray quotes, unclosed brackets)
        repaired = repair_json(cleaned[start_idx:], return_objects=True)
        if isinstance(repaired, dict) and repaired:
            return repaired

        raise ValueError(
            f"Unrecoverable JSON from {model_name}: {cleaned[start_idx:start_idx + 300]!r}"
        )

    def _post_with_retries(self, payload: Dict[str, Any], active_model: str) -> str:
        url = f"{self.base_url}/chat/completions"
        last_error: Optional[Exception] = None

        for attempt in range(1, self.max_retries + 1):
            try:
                resp = self.session.post(
                    url,
                    json=payload,
                    timeout=(15, self.timeout),  # (connect_timeout, read_timeout)
                )
                if resp.status_code >= 500:
                    print(
                        f"[LLMClient] {resp.status_code} Server Error from {url} "
                        f"(model={active_model}): {resp.text[:500]}",
                        flush=True,
                    )
                    resp.raise_for_status()

                if resp.status_code >= 400:
                    raise requests.HTTPError(
                        f"{resp.status_code} Client Error from {url}: {resp.text}",
                        response=resp,
                    )

                data = resp.json()
                return data["choices"][0]["message"]["content"]

            except (requests.ReadTimeout, requests.ConnectionError, requests.HTTPError) as err:
                # Do not retry 4xx client errors (bad API key, wrong model ID, invalid payload)
                if isinstance(err, requests.HTTPError) and err.response is not None:
                    if 400 <= err.response.status_code < 500:
                        raise

                last_error = err
                if attempt < self.max_retries:
                    backoff = 2 ** attempt
                    print(
                        f"[LLMClient] Attempt {attempt}/{self.max_retries} failed for {active_model} "
                        f"({type(err).__name__}). Retrying in {backoff}s..."
                    )
                    time.sleep(backoff)

        raise RuntimeError(
            f"LLMClient exhausted {self.max_retries} attempts for model '{active_model}'"
        ) from last_error

    def run_prompt(
        self,
        input_text: str,
        prompt: Optional[str] = None,
        json_mode: bool = True,
        model: Optional[str] = None,
    ) -> Any:
        active_model = model or self.model
        messages: List[Dict[str, str]] = []

        if prompt:
            messages.append({"role": "system", "content": prompt})
        messages.append({"role": "user", "content": input_text})

        # Intentionally omit temperature/max_tokens so Open WebUI Workspace model settings govern
        payload: Dict[str, Any] = {
            "model": active_model,
            "messages": messages,
        }

        for attempt in range(1, self.max_retries + 1):
            print(f"[LLMClient] model={active_model} | chunk_tokens={len(input_text) // 4} | chars={len(input_text)}")
            raw_content = self._post_with_retries(payload, active_model)
            cleaned = self._clean_response(raw_content)

            if not json_mode:
                return cleaned

            try:
                return self._parse_json_resilient(cleaned, active_model)
            except ValueError as parse_err:
                if attempt == self.max_retries:
                    raise
                print(
                    f"[LLMClient] Parse retry {attempt}/{self.max_retries} for {active_model}: {parse_err}"
                )
                time.sleep(1)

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
        }
        # print(f"[LLMClient] model={active_model} | chunk_tokens={len(input_text) // 4} | chars={len(input_text)}")
        raw_content = self._post_with_retries(payload, active_model)
        cleaned = self._clean_response(raw_content)

        if not json_mode:
            return cleaned
        return self._parse_json_resilient(cleaned, active_model)
