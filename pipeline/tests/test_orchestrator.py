def test_orchestrator_runs_full_pipeline_and_preserves_metadata(
    orchestrator, sample_metadata
):
    with open("pipeline/tests/data/2025_panini_select_baseball.txt", encoding="utf-8") as f:
        raw = f.read()

    result = orchestrator.run(raw, metadata=sample_metadata)

    assert isinstance(result, dict)
    assert result["metadata"] == sample_metadata.to_dict()
    assert "subset" not in result["metadata"]

    assert isinstance(result["cards"], list)
    assert len(result["cards"]) > 0

    subsets_found = {card["subset"] for card in result["cards"]}
    assert "Base" in subsets_found
    assert "Stars of MLB" in subsets_found
