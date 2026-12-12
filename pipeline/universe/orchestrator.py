from typing import Any
from pipeline.config import CONFIG
from pipeline.universe.chunker import ChecklistChunker
from pipeline.universe.llm_chunker import LLMSubsetChunker
from pipeline.universe.llm_client import LLMClient
from pipeline.universe.models import Card, Metadata, Parallel, SubsetInfo, UnifiedChecklist
from pipeline.universe.preprocessor import ChecklistPreprocessor
from pipeline.universe.transformer import ChunkTransformer


class IngestionOrchestrator:
    def __init__(
        self,
        preprocessor: ChecklistPreprocessor | None = None,
        chunker: ChecklistChunker | None = None,
        transformer: ChunkTransformer | None = None,
        subset_chunker: LLMSubsetChunker | None = None,
    ) -> None:
        base_llm = (
            preprocessor.llm_client
            if preprocessor
            else (transformer.llm_client if transformer else LLMClient())
        )
        self.chunker = chunker or ChecklistChunker(max_tokens=CONFIG.chunk_max_tokens)
        self.preprocessor = preprocessor or ChecklistPreprocessor(
            llm_client=base_llm, model_name=CONFIG.preprocess_model
        )
        self.transformer = transformer or ChunkTransformer(
            llm_client=base_llm, model_name=CONFIG.parse_model
        )
        # Only default-enable LLMSubsetChunker when running live (or explicitly passed)
        if subset_chunker is not None:
            self.subset_chunker = subset_chunker
        elif preprocessor is None and transformer is None and CONFIG.chunker_model:
            self.subset_chunker = LLMSubsetChunker(
                llm_client=base_llm,
                token_chunker=self.chunker,
                model_name=CONFIG.chunker_model,
            )
        else:
            self.subset_chunker = None

    def run(self, raw: str, metadata: Metadata) -> dict[str, Any]:
        # 1. Group raw checklist into subset-isolated blocks via AI chunker (or single fallback block)
        if self.subset_chunker is not None:
            subset_blocks = self.subset_chunker.split_into_subset_blocks(
                raw, metadata=metadata
            )
        else:
            subset_blocks = [(None, raw)]

        all_cards: list[Card] = []
        parallels_by_subset: dict[str | None, dict[str, Parallel]] = {}

        for locked_subset, block_text in subset_blocks:
            raw_chunks = self.chunker.chunk_raw_text(block_text)
            preprocessed_chunks = [
                self.preprocessor.preprocess_chunk(c, metadata=metadata)
                for c in raw_chunks
            ]
            merged = self.preprocessor.merge_preprocessed_chunks(
                preprocessed_chunks, metadata=metadata
            )

            normalized_chunks = self.chunker.chunk_raw_text(merged["normalized_text"])
            last_subset: str | None = locked_subset

            for nc in normalized_chunks:
                chunk_parallels, chunk_cards = self.transformer.transform_chunk(
                    nc,
                    metadata=metadata,
                    active_subset=last_subset,
                )

                for subset_name, p_list in chunk_parallels.items():
                    resolved_subset = locked_subset or subset_name
                    bucket = parallels_by_subset.setdefault(resolved_subset, {})
                    for p in p_list:
                        bucket.setdefault(p.parallel_name, p)

                for card in chunk_cards:
                    if locked_subset:
                        card.subset = locked_subset
                    parallels_by_subset.setdefault(card.subset, {})

                if not locked_subset:
                    if chunk_cards and chunk_cards[-1].subset:
                        last_subset = chunk_cards[-1].subset
                    elif chunk_parallels:
                        last_subset = next(reversed(chunk_parallels))

                all_cards.extend(chunk_cards)

        subsets = [
            SubsetInfo(subset_name=s_name, parallels=list(p_map.values()))
            for s_name, p_map in parallels_by_subset.items()
        ]

        unified = UnifiedChecklist(metadata=metadata, subsets=subsets, cards=all_cards)
        return unified.to_dict()
