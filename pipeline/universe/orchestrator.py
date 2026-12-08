# /srv/card-market/pipeline/2_universe/orchestrator.py
from typing import List
from pipeline.universe.models import PreprocessedChecklist, Chunk, TransformResult
from pipeline.universe.preprocessor import ChecklistPreprocessor
from pipeline.universe.chunker import ChecklistChunker
from pipeline.universe.transformer import ChunkTransformer


class IngestionOrchestrator:
    """
    High-level orchestration of the checklist ingestion pipeline:
      1. Preprocess raw checklist
      2. Chunk into subset chunks
      3. Transform each chunk into JSON + SQL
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

    def ingest_raw_checklist(self, raw_text: str) -> List[TransformResult]:
        """
        Full pipeline:
          - preprocess raw text
          - chunk preprocessed checklist
          - transform each chunk
        Returns list of TransformResult objects.
        """
        preprocessed = self._preprocess(raw_text)
        chunks = self._chunk(preprocessed)
        results = self._transform_chunks(chunks)
        return results

    def _preprocess(self, raw_text: str) -> PreprocessedChecklist:
        """
        Wrapper around preprocessor.preprocess_raw_text for testing.
        """
        return self.preprocessor.preprocess_raw_text(raw_text)

    def _chunk(self, checklist: PreprocessedChecklist) -> List[Chunk]:
        """
        Wrapper around chunker.chunk_preprocessed for testing.
        """
        return self.chunker.chunk_raw_text(checklist)

    def _transform_chunks(self, chunks: List[Chunk]) -> List[TransformResult]:
        """
        Wrapper around transformer.transform_chunk for testing.
        """
        results: List[TransformResult] = []
        for chunk in chunks:
            result = self.transformer.transform_chunk(chunk)
            results.append(result)
        return results

    def run(self, raw: str) -> dict:
        chunks = self.chunker.chunk_raw_text(raw)
        pcs = [self.preprocessor.preprocess_chunk(c) for c in chunks]
        merged = self.preprocessor.merge_preprocessed_chunks(pcs)
        cards = self.transformer.transform(merged)
        return {"metadata": merged["metadata"], "cards": cards}

