# /srv/card-market/pipeline/universe/preprocessor.py
from typing import Any, Dict, List
from pipeline.universe.chunker import ChecklistChunker
from pipeline.universe.models import (
    Metadata,
    CardRow,
    SubsetDefinition,
    PreprocessedChecklist,
)
from pipeline.universe.llm_client import LLMClient
from pipeline.ai_processing.prompts import PREPROCESSING_PROMPT


class ChecklistPreprocessor:
    """
    Handles AI-based preprocessing of raw checklist text into structured JSON.
    Uses Qwen2.5-14B-Instruct by default.
    """

    def __init__(self, llm_client: LLMClient) -> None:
        self.llm_client = llm_client
        self.chunker = ChecklistChunker()
        self.preprocessor_prompt = PREPROCESSING_PROMPT

    def preprocess_chunk(self, chunk: str) -> dict:
        """
        Preprocess a single raw text chunk.
        Produces a JSON object with:
        - metadata (only populated for header chunks)
        - normalized_text (cleaned chunk text)
        """

        # Normalize whitespace, strip weird characters, etc.
        normalized = self._normalize_text(chunk)

        # Detect metadata ONLY if this chunk contains the header
        metadata = {}
        if self._looks_like_header(chunk):
            metadata = self._extract_metadata_from_header(chunk)

        return {
            "metadata": metadata,
            "normalized_text": normalized
        }



    def preprocess_raw_text(self, raw: str) -> dict:
        # 1. Chunk raw text BEFORE sending to LLM
        raw_chunks = self.chunker.chunk_raw_text(raw)

        preprocessed_chunks = []

        for chunk in raw_chunks:
            result = self.llm_client.run_prompt(
                prompt=self.preprocessor_prompt,
                input_text=chunk,
                json_mode=True,
            )
            preprocessed_chunks.append(result)

        # 2. Merge all preprocessed chunks into one structure
        return self.merge_preprocessed_chunks(preprocessed_chunks)

    def _normalize_text(self, text: str) -> str:
        # Example normalization — match your existing logic
        return (
            text.replace("\r", "")
                .strip()
        )


    def merge_preprocessed_chunks(self, chunks):
        merged = {
            "metadata": chunks[0]["metadata"],   # take metadata ONLY from first chunk
            "normalized_text": ""
        }

        for chunk in chunks:
            merged["normalized_text"] += chunk["normalized_text"] + "\n"

        return merged



    def _parse_preprocessed_json(self, data: Dict[str, Any]) -> PreprocessedChecklist:
        """
        Internal helper to convert raw JSON dict into PreprocessedChecklist.
        Expected JSON structure:
        {
          "metadata": {
            "year": 2025,
            "manufacturer": "...",
            "set_name": "...",
            "game": "...",
            "card_type": "..."
          },
          "subsets": [
            {
              "subset_name": "...",
              "parallel_list": ["Silver", "Gold"],
              "card_rows": [
                {
                  "row_index": 1,
                  "raw": "1 Player A, Team A",
                  "subset_name": "...",
                  "parallel_list": [...]
                },
                ...
              ]
            },
            ...
          ]
        }
        """
        meta_raw = data.get("metadata", {}) or {}
        metadata = Metadata(
            year=meta_raw.get("year"),
            manufacturer=meta_raw.get("manufacturer"),
            set_name=meta_raw.get("set_name"),
            game=meta_raw.get("game"),
            card_type=meta_raw.get("card_type"),
        )

        subsets_raw: List[Dict[str, Any]] = data.get("subsets", []) or []
        subsets: List[SubsetDefinition] = []

        for subset in subsets_raw:
            subset_name = subset.get("subset_name", "")
            parallel_list = subset.get("parallel_list", []) or []
            card_rows_raw = subset.get("card_rows", []) or []

            card_rows: List[CardRow] = []
            for row in card_rows_raw:
                card_rows.append(
                    CardRow(
                        row_index=row.get("row_index", 0),
                        raw=row.get("raw", ""),
                        subset_name=row.get("subset_name"),
                        parallel_list=row.get("parallel_list"),
                    )
                )

            subsets.append(
                SubsetDefinition(
                    subset_name=subset_name,
                    parallel_list=parallel_list,
                    card_rows=card_rows,
                )
            )

        return PreprocessedChecklist(metadata=metadata, subsets=subsets)

    def _looks_like_header(self, chunk: str) -> bool:
        return "Panini" in chunk or "Topps" in chunk or "Checklist" in chunk

    def _extract_metadata_from_header(self, chunk: str) -> dict:
        # Example — match your existing metadata logic
        return {
            "year": self._extract_year(chunk),
            "manufacturer": self._extract_manufacturer(chunk),
            "set_name": self._extract_set_name(chunk)
    }

    def _extract_year(self, chunk: str) -> int:
        return 2025

    def _extract_manufacturer(self, chunk: str) -> str:
        # Example implementation — replace with actual logic
        return "Panini"

    def _extract_set_name(self, chunk: str) -> str:
        # Example implementation — replace with actual logic
        return "2025 Panini Select"