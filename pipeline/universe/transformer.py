import json
from typing import List, Optional
from pipeline.universe.llm_client import LLMClient
from pipeline.universe.models import Card, Metadata


class ChunkTransformer:
    """
    Sends a normalized checklist chunk + immutable Metadata context to Open WebUI's
    `mintcastiq-checklist-parse` model to extract structured Card objects with
    chunk-derived `subset` values.
    """

    def __init__(
        self,
        llm_client: LLMClient,
        model_name: str = "mintcastiq-checklist-parse",
    ) -> None:
        self.llm_client = llm_client
        self.model_name = model_name

    def transform_chunk(
        self,
        normalized_chunk: str,
        metadata: Metadata,
        active_subset: Optional[str] = None,
    ) -> List[Card]:
        payload = json.dumps(
            {
                "metadata": metadata.to_dict(),
                "active_subset_hint": active_subset,
                "normalized_chunk": normalized_chunk,
            },
            ensure_ascii=False,
        )

        response = self.llm_client.run_prompt(
            input_text=payload,
            prompt=None,  # Uses Open WebUI Workspace model's saved system prompt
            json_mode=True,
            model=self.model_name,
        )

        raw_cards = response.get("cards", []) if isinstance(response, dict) else []
        return [Card.from_dict(item) for item in raw_cards]
