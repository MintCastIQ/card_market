def test_end_to_end_ingestion(orchestrator):
    # Load a real checklist file
    with open("pipeline/tests/data/2025_panini_football.txt", encoding="utf-8") as f:
        raw = f.read()

    # Run the full ingestion pipeline
    result = orchestrator.run(raw)

    # Validate top-level structure
    assert isinstance(result, dict)
    assert "metadata" in result
    assert "cards" in result

    # Validate metadata
    metadata = result["metadata"]
    assert isinstance(metadata, dict)
    assert "year" in metadata
    assert metadata["year"] is not None

    # Validate cards
    cards = result["cards"]
    assert isinstance(cards, list)
    assert len(cards) > 0

    # Validate card objects
    for card in cards:
        assert hasattr(card, "number")
        assert hasattr(card, "player")
        assert card.number is not None
        assert isinstance(card.player, str)
        assert len(card.player) > 0

    # Validate JSON‑serializability (critical for out.json)
    import json
    serialized = json.dumps(result)
    assert isinstance(serialized, str)
    assert len(serialized) > 0
