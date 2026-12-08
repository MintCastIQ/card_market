# /srv/card-market/pipeline/2_universe/transformer.py
from typing import Any, Dict
from pipeline.universe.models import Chunk, TransformResult, Card
from pipeline.universe.llm_client import LLMClient
from pipeline.ai_processing.prompts import TRANSFORM_AND_SQL_PROMPT


class ChunkTransformer:
    """
    Handles AI-based transformation of a single Chunk into:
      - compact card JSON
      - SQL INSERT statements
    Uses DeepSeek-Coder-V2-Lite-16B by default.
    """

    def __init__(self, llm_client: LLMClient) -> None:
        self.llm_client = llm_client

    def transform_chunk(self, chunk: Chunk) -> TransformResult:
        """
        Send chunk JSON to LLM with TRANSFORM_AND_SQL_PROMPT,
        parse the response into TransformResult.
        Expected LLM output:
        {
          "json": {
            "metadata": {...},
            "subset_name": "...",
            "parallel_list": [...],
            "cards": [
              {
                "num": 1,
                "player": "...",
                "team": "...",
                "serial": "...",
                "parallel": "...",
                "notes": "..."
              },
              ...
            ]
          },
          "sql": "INSERT INTO ...; INSERT INTO ...;"
        }
        """
        # Ensure DeepSeek-Coder is active
        self.llm_client.set_model("deepseek-coder-v2-lite-16b-q4_k_m")

        input_json = self._build_chunk_input_json(chunk)

        data = self.llm_client.run_prompt(
            prompt=TRANSFORM_AND_SQL_PROMPT,
            input_text=input_json,
            json_mode=True,
        )

        return self._parse_transform_output(data)

    def _build_chunk_input_json(self, chunk: Chunk) -> str:
        """
        Convert Chunk dataclass into the JSON structure expected by the prompt.
        Returns a JSON string to feed into the LLM.
        """
        payload: Dict[str, Any] = {
            "metadata": {
                "year": chunk.metadata.year,
                "manufacturer": chunk.metadata.manufacturer,
                "set_name": chunk.metadata.set_name,
                "game": chunk.metadata.game,
                "card_type": chunk.metadata.card_type,
            },
            "subset_name": chunk.subset_name,
            "parallel_list": chunk.parallel_list,
            "card_rows": [
                {
                    "row_index": row.row_index,
                    "raw": row.raw,
                    "subset_name": row.subset_name,
                    "parallel_list": row.parallel_list,
                }
                for row in chunk.card_rows
            ],
        }

        import json
        return json.dumps(payload, ensure_ascii=False)

    def _parse_transform_output(self, data: Dict[str, Any]) -> TransformResult:
        """
        Convert LLM JSON output into TransformResult.
        """
        json_payload = data.get("json", {}) or {}
        sql_payload = data.get("sql", "") or ""

        return TransformResult(
            json_payload=json_payload,
            sql_payload=sql_payload,
        )
