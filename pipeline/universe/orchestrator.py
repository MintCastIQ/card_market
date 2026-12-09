from typing import Any, Dict, List, Optional
from pipeline.universe.chunker import ChecklistChunker
from pipeline.universe.models import Card, Metadata, UnifiedChecklist
from pipeline.universe.preprocessor import ChecklistPreprocessor
from pipeline.universe.transformer import ChunkTransformer


class IngestionOrchestrator:
    """
    Single unified checklist ingestion pipeline:
      1. Python chunks raw text safely by line/token limit.
      2. Open WebUI `mintcastiq-checklist-preprocess` normalizes each chunk with
         immutable release Metadata as read-only context.
      3. Python merges normalized chunks and re-chunks cleanly by line/token limit.
      4. Open WebUI `mintcastiq-checklist-parse` extracts structured Cards (deriving
         each card's `subset` from section headers in the chunk).
      5. Python assembles the single UnifiedChecklist dict matching checklist_schema.json.
    """

    def __init__(
        self,
        preprocessor: ChecklistPreprocessor,
        chunker: ChecklistChunker,
        transformer: ChunkTransformer,
    ) -> None:
        self.preprocessor = preprocessor
        self.chunker = chunker
        self.transformer = transformer

    def run(self, raw: str, metadata: Metadata) -> Dict[str, Any]:
        # 1. Chunk raw text
        raw_chunks = self.chunker.chunk_raw_text(raw)

        # 2. Preprocess each chunk via Open WebUI
        preprocessed_chunks = [
            self.preprocessor.preprocess_chunk(c, metadata=metadata)
            for c in raw_chunks
        ]

        # 3. Deterministically merge normalized text in Python
        merged = self.preprocessor.merge_preprocessed_chunks(
            preprocessed_chunks, metadata=metadata
        )

        # 4. Re-chunk normalized text safely and parse cards + subsets per chunk
        normalized_chunks = self.chunker.chunk_raw_text(merged["normalized_text"])
        all_cards: List[Card] = []
        last_subset: Optional[str] = None

        for nc in normalized_chunks:
            chunk_cards = self.transformer.transform_chunk(
                nc,
                metadata=metadata,
                active_subset=last_subset,
            )
            if chunk_cards and chunk_cards[-1].subset:
                last_subset = chunk_cards[-1].subset
            all_cards.extend(chunk_cards)

        # 5. Assemble unified JSON artifact matching checklist_schema.json
        unified = UnifiedChecklist(metadata=metadata, cards=all_cards)
        return unified.to_dict()
