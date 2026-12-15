import json
from typing import Any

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

    @staticmethod
    def _parse_card_entry(
        item: Any, fallback_subset: str | None
    ) -> Card | None:
        if not isinstance(item, dict):
            return None

        # Short-key JSON object: {"n": ..., "c": ..., "t": ..., "p": ..., "r": ..., "x": ..., "l": ...}
        if "n" in item and "c" in item:
            card_num = str(item["n"]).strip() if item["n"] is not None else ""
            card_name = str(item["c"]).strip() if item["c"] is not None else ""
            if not card_num or not card_name:
                return None
            return Card(
                card_number=card_num,
                card_name=card_name,
                subset=item.get("s") or fallback_subset,
                team=str(item["t"]).strip() if item.get("t") else None,
                position=str(item["p"]).strip() if item.get("p") else None,
                rookie_card=bool(item.get("r", False)),
                rarity=str(item["x"]).strip() if item.get("x") else None,
                language=str(item["l"]).strip() if item.get("l") else "English",
            )

        # Full-key dict fallback (for existing unit tests)
        if "card_number" in item and "card_name" in item:
            if not item.get("subset") and fallback_subset:
                item = {**item, "subset": fallback_subset}
            return Card.from_dict(item)

        return None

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
            s_name = item.get("subset_name") or active_subset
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

        cards: list[Card] = []
        for item in raw_cards:
            card = self._parse_card_entry(item, fallback_subset=active_subset)
            if card is not None:
                cards.append(card)

        return subset_parallels, cards

