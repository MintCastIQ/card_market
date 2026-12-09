from dataclasses import FrozenInstanceError
import pytest
from pipeline.universe.models import Metadata, Card, Variant, UnifiedChecklist


def test_metadata_is_immutable_and_excludes_subset(sample_metadata):
    assert sample_metadata.year == 2025
    assert sample_metadata.manufacturer == "Panini"
    assert sample_metadata.manufacturer_set == "Select"
    assert sample_metadata.card_type == "Sports"
    assert not hasattr(sample_metadata, "subset")
    assert not hasattr(sample_metadata, "set_name")

    with pytest.raises(FrozenInstanceError):
        sample_metadata.year = 2026


def test_card_carries_derived_subset_and_variants():
    variant = Variant(
        variant_name="Gold Prizm /10",
        serial_numbered=True,
        serial_max=10,
        print_run=10,
        exclusive_to="Hobby",
    )
    card = Card(
        card_number="SMLB-1",
        card_name="Shohei Ohtani",
        subset="Stars of MLB",
        team="Los Angeles Dodgers",
        position="DH",
        rookie_card=False,
        variants=[variant],
    )

    data = card.to_dict()
    assert data["card_number"] == "SMLB-1"
    assert data["card_name"] == "Shohei Ohtani"
    assert data["subset"] == "Stars of MLB"
    assert data["variants"][0]["serial_max"] == 10


def test_unified_checklist_serialization(sample_metadata):
    card = Card(card_number="1", card_name="Christian Moore", subset="Base")
    unified = UnifiedChecklist(metadata=sample_metadata, cards=[card])

    payload = unified.to_dict()
    assert payload["metadata"]["manufacturer_set"] == "Select"
    assert payload["cards"][0]["subset"] == "Base"
