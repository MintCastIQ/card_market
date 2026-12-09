import json


def test_preprocessor_passes_immutable_metadata_as_reference(
    preprocessor, chunker, fake_llm, sample_metadata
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

    # Verify immutable metadata was sent as read-only context to Open WebUI
    first_call_payload = json.loads(fake_llm.calls[0]["input_text"])
    assert first_call_payload["metadata"] == sample_metadata.to_dict()
    assert "raw_chunk" in first_call_payload

    merged = preprocessor.merge_preprocessed_chunks(
        processed_chunks, metadata=sample_metadata
    )
    assert merged["metadata"] == sample_metadata.to_dict()
    assert isinstance(merged["normalized_text"], str)
    assert len(merged["normalized_text"]) > 0
