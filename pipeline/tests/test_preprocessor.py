# test_preprocessor.py
import glob
import pytest


def test_preprocessor(preprocessor, chunker):
    # Load a real checklist file
    with open("pipeline/tests/data/2025_panini_select_baseball.txt", encoding="utf-8") as f:
        raw = f.read()

    # Chunk the raw text (chunker returns plain strings)
    chunks = chunker.chunk_raw_text(raw)
    assert len(chunks) > 0

    # Preprocess each chunk individually
    processed_chunks = [preprocessor.preprocess_chunk(c) for c in chunks]

    # Validate structure of each preprocessed chunk
    for pc in processed_chunks:
        # Preprocessor must always return a dict
        assert isinstance(pc, dict)

        # Preprocessor must always include metadata (may be empty)
        assert "metadata" in pc
        assert isinstance(pc["metadata"], dict)

        # Preprocessor must always include normalized_text
        assert "normalized_text" in pc
        assert isinstance(pc["normalized_text"], str)
        assert len(pc["normalized_text"]) > 0 or pc["normalized_text"] == ""
