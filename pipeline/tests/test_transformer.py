import json


def test_transformer_derives_subset_parallels_and_cards(
    transformer, fake_llm, sample_metadata
):
    sample_normalized_chunk = (
        "Base\n"
        "Parallels\n"
        "Silver Prizm\n"
        "1 Christian Moore - Los Angeles Angels RC\n"
        "Stars of MLB\n"
        "SMLB-1 Shohei Ohtani - Los Angeles Dodgers\n"
    )

    subset_parallels, cards = transformer.transform_chunk(
        sample_normalized_chunk, metadata=sample_metadata
    )

    # Verify immutable metadata was passed as read-only context
    call_payload = json.loads(fake_llm.calls[-1]["input_text"])
    assert call_payload["metadata"] == sample_metadata.to_dict()
    assert "normalized_chunk" in call_payload

    # Verify set-level parallels extracted per subset
    assert "Base" in subset_parallels
    assert subset_parallels["Base"][0].parallel_name == "Silver Prizm"

    # Verify parsed cards carry chunk-derived subsets without per-card variants
    assert len(cards) == 2
    assert cards[0].card_number == "1"
    assert cards[0].subset == "Base"
    assert cards[0].rookie_card is True
    assert not hasattr(cards[0], "variants")

    assert cards[1].card_number == "SMLB-1"
    assert cards[1].subset == "Stars of MLB"
