from pipeline.universe.preprocessor import ChecklistPreprocessor


def test_preprocessor_normalizes_whitespace_and_entities(
    preprocessor: ChecklistPreprocessor, chunker, sample_metadata
):
    with open("pipeline/tests/data/2025_panini_select_baseball.txt", encoding="utf-8") as f:
        raw = f.read()

    chunks = chunker.chunk_raw_text(raw)
    assert len(chunks) > 0

    processed_chunks = [
        preprocessor.preprocess_chunk(c, metadata=sample_metadata)
        for c in chunks
    ]

    for pc in processed_chunks:
        assert isinstance(pc, dict)
        assert "normalized_text" in pc
        assert isinstance(pc["normalized_text"], str)
        assert len(pc["normalized_text"]) > 0

    sample_dirty = "  1\tShohei   Ohtani &amp; Mookie Betts  \n\n   Parallels:\tGold /10  "
    cleaned = preprocessor.preprocess_chunk(sample_dirty, metadata=sample_metadata)
    assert cleaned["normalized_text"] == "1 Shohei Ohtani & Mookie Betts\nParallels: Gold /10"
