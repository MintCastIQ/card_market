# test_orchestrator.py
import glob
import pytest


def test_orchestrator(orchestrator):
    # Load a real checklist file
    with open("pipeline/tests/data/2025_panini_select_baseball.txt", encoding="utf-8") as f:
        raw = f.read()

    # Run the full pipeline
    result = orchestrator.run(raw)

    # Orchestrator must return a dict with metadata + cards
    assert isinstance(result, dict)

    # Metadata must exist (taken from chunk 0)
    assert "metadata" in result
    assert isinstance(result["metadata"], dict)

    # Cards must exist (produced by transformer)
    assert "cards" in result
    assert isinstance(result["cards"], list)
    assert len(result["cards"]) > 0

    # Validate card objects
    for card in result["cards"]:
        assert hasattr(card, "number")
        assert hasattr(card, "player")
        assert card.number is not None
        assert isinstance(card.player, str)
        assert len(card.player) > 0
