import html
import re
from typing import Any

from pipeline.config import CONFIG
from pipeline.universe.llm_client import LLMClient
from pipeline.universe.models import Metadata

_MULTI_SPACE_RE = re.compile(r"[ \t]+")


class ChecklistPreprocessor:
    """
    Deterministically normalizes raw checklist text (HTML entities, stray tabs,
    redundant whitespace, blank lines) in <1ms with zero LLM round-trips.
    """

    def __init__(
        self,
        llm_client: LLMClient | None = None,
        model_name: str = CONFIG.preprocess_model,
    ) -> None:
        self.llm_client = llm_client
        self.model_name = model_name

    def preprocess_chunk(self, raw_chunk: str, metadata: Metadata) -> dict[str, Any]:
        cleaned_lines: list[str] = []
        for line in raw_chunk.splitlines():
            unescaped = html.unescape(line)
            normalized = _MULTI_SPACE_RE.sub(" ", unescaped).strip()
            if normalized:
                cleaned_lines.append(normalized)
        return {"normalized_text": "\n".join(cleaned_lines)}

    def merge_preprocessed_chunks(
        self, chunks: list[dict[str, Any]], metadata: Metadata
    ) -> dict[str, Any]:
        parts = [
            c["normalized_text"].strip()
            for c in chunks
            if isinstance(c, dict) and c.get("normalized_text", "").strip()
        ]
        return {"normalized_text": "\n".join(parts)}


    def preprocess_raw_text(self, raw: str, metadata: Metadata) -> dict[str, Any]:
        raw_chunks = self.chunker.chunk_raw_text(raw)
        processed = [self.preprocess_chunk(c, metadata=metadata) for c in raw_chunks]
        return self.merge_preprocessed_chunks(processed, metadata=metadata)
