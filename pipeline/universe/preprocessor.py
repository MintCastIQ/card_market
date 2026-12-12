import json
from typing import Any, Dict, List

from pipeline.config import CONFIG
from pipeline.universe.chunker import ChecklistChunker
from pipeline.universe.llm_client import LLMClient
from pipeline.universe.models import Metadata


class ChecklistPreprocessor:
    """
    Sends raw checklist chunks + immutable Metadata context to Open WebUI's
    `mintcastiq-checklist-preprocess` model and merges normalized text in Python.
    """

    def __init__(
        self,
        llm_client: LLMClient | None = None,
        model_name: str = CONFIG.preprocess_model,
    ) -> None:
        self.llm_client = llm_client or LLMClient()
        self.model_name = model_name
        self.chunker = ChecklistChunker()

    def preprocess_chunk(self, chunk: str, metadata: Metadata) -> Dict[str, Any]:
        payload = json.dumps(
            {
                "metadata": metadata.to_dict(),
                "raw_chunk": chunk,
            },
            ensure_ascii=False,
        )

        response = self.llm_client.run_prompt(
            input_text=payload,
            prompt=None,  # Uses Open WebUI Workspace model's saved system prompt
            json_mode=True,
            model=self.model_name,
        )

        if isinstance(response, dict):
            normalized = response.get("normalized_text", "")
        else:
            normalized = str(response)

        return {"normalized_text": normalized.strip()}

    def merge_preprocessed_chunks(
        self,
        chunks: List[Dict[str, Any]],
        metadata: Metadata,
    ) -> Dict[str, Any]:
        lines = [
            c["normalized_text"].strip()
            for c in chunks
            if c.get("normalized_text", "").strip()
        ]
        return {
            "metadata": metadata.to_dict(),
            "normalized_text": "\n".join(lines),
        }

    def preprocess_raw_text(self, raw: str, metadata: Metadata) -> Dict[str, Any]:
        raw_chunks = self.chunker.chunk_raw_text(raw)
        processed = [self.preprocess_chunk(c, metadata=metadata) for c in raw_chunks]
        return self.merge_preprocessed_chunks(processed, metadata=metadata)
