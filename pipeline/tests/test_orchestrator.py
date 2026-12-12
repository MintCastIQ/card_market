def test_orchestrator_runs_full_pipeline_with_set_level_parallels(
    orchestrator, sample_metadata
):
    with open("pipeline/tests/data/2025_panini_select_baseball.txt", encoding="utf-8") as f:
        raw = f.read()

    result = orchestrator.run(raw, metadata=sample_metadata)

    assert isinstance(result, dict)
    assert result["metadata"] == sample_metadata.to_dict()
    assert "subset" not in result["metadata"]

    # Set-level parallels grouped by subset
    assert isinstance(result["subsets"], list)
    subset_map = {s["subset_name"]: s["parallels"] for s in result["subsets"]}
    assert "Base" in subset_map
    assert subset_map["Base"][0]["parallel_name"] == "Silver Prizm"
    assert "Stars of MLB" in subset_map

    # Card-level records
    assert isinstance(result["cards"], list)
    assert len(result["cards"]) > 0
    for card in result["cards"]:
        assert isinstance(card["card_number"], str)
        assert isinstance(card["card_name"], str)
        assert "variants" not in card
