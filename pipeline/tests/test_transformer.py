# test_transformer.py
import glob
import pytest


def test_transformer(preprocessor, chunker, transformer):
    # Load a real checklist file
    with open("pipeline/tests/data/2025_panini_select_baseball.txt", encoding="utf-8") as f:
        raw = f.read()

    # Step 1: Chunk raw text
    chunks = chunker.chunk_raw_text(raw)
    assert len(chunks) > 0

    # Step 2: Preprocess each chunk (normalization only)
    normalized_chunks = [
        preprocessor.preprocess_chunk(c)["normalized_text"]
        for c in chunks
    ]

    # Step 3: Transform each normalized chunk
    all_cards = []
    for nc in normalized_chunks:
        cards = transformer.transform_chunk(nc)
        all_cards.extend(cards)

    # Step 4: Validate card objects
    assert isinstance(all_cards, list)
    assert len(all_cards) > 0

    for card in all_cards:
        assert hasattr(card, "number")
        assert hasattr(card, "player")
        assert card.number is not None
        assert isinstance(card.player, str)
        assert len(card.player) > 0
