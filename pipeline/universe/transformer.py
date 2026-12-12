import json
from pipeline.config import CONFIG
from pipeline.universe.llm_client import LLMClient
from pipeline.universe.models import Card, Metadata, Parallel


class ChunkTransformer:
    def __init__(
        self,
        llm_client: LLMClient,
        model_name: str = CONFIG.parse_model,
    ) -> None:
        self.llm_client = llm_client
        self.model_name = model_name

    def transform_chunk(
        self,
        normalized_chunk: str,
        metadata: Metadata,
        active_subset: str | None = None,
    ) -> tuple[dict[str | None, list[Parallel]], list[Card]]:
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
            prompt=None,
            json_mode=True,
            model=self.model_name,
        )

        subset_parallels: dict[str | None, list[Parallel]] = {}
        raw_subsets = response.get("subsets", []) if isinstance(response, dict) else []
        if isinstance(raw_subsets, dict):
            raw_subsets = [raw_subsets]
        for item in raw_subsets:
            if not isinstance(item, dict):
                continue
            s_name = item.get("subset_name")
            raw_parallels = item.get("parallels") or []
            if isinstance(raw_parallels, dict):
                raw_parallels = [raw_parallels]
            parallels = [
                Parallel.from_dict(p)
                for p in raw_parallels
                if isinstance(p, dict) and "parallel_name" in p
            ]
            subset_parallels.setdefault(s_name, []).extend(parallels)

        raw_cards = response.get("cards", []) if isinstance(response, dict) else []
        if isinstance(raw_cards, dict):
            raw_cards = [raw_cards]
        cards = [
            Card.from_dict(item)
            for item in raw_cards
            if isinstance(item, dict) and "card_number" in item and "card_name" in item
        ]
        return subset_parallels, cards

