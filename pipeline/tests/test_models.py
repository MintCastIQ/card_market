from dataclasses import FrozenInstanceError
import pytest
from pipeline.universe.models import (
    Metadata,
    Parallel,
    SubsetInfo,
    Card,
    UnifiedChecklist,
)


def test_metadata_is_immutable_and_excludes_subset(sample_metadata):
    assert sample_metadata.year == 2025
    assert sample_metadata.manufacturer == "Panini"
    assert sample_metadata.manufacturer_set == "Select"
    assert sample_metadata.card_type == "Sports"
    assert not hasattr(sample_metadata, "subset")
    assert not hasattr(sample_metadata, "set_name")

    with pytest.raises(FrozenInstanceError):
        sample_metadata.year = 2026


def test_subset_info_holds_set_level_parallels():
    parallel = Parallel(
        parallel_name="Gold Prizms /10",
        serial_numbered=True,
        serial_max=10,
        print_run=10,
        exclusive_to="Hobby",
    )
    subset = SubsetInfo(
        subset_name="Base Set – Premier Level",
        parallels=[parallel],
    )

    data = subset.to_dict()
    assert data["subset_name"] == "Base Set – Premier Level"
    assert len(data["parallels"]) == 1
    assert data["parallels"][0]["parallel_name"] == "Gold Prizms /10"
    assert data["parallels"][0]["serial_max"] == 10


def test_card_carries_derived_subset_without_variants():
    card = Card(
        card_number="SMLB-1",
        card_name="Shohei Ohtani",
        subset="Stars of MLB",
        team="Los Angeles Dodgers",
        position="DH",
        rookie_card=False,
    )

    data = card.to_dict()
    assert data["card_number"] == "SMLB-1"
    assert data["card_name"] == "Shohei Ohtani"
    assert data["subset"] == "Stars of MLB"
    assert "variants" not in data


def test_unified_checklist_serialization(sample_metadata):
    subset = SubsetInfo(
        subset_name="Base",
        parallels=[Parallel(parallel_name="Silver Prizm")],
    )
    card = Card(card_number="1", card_name="Christian Moore", subset="Base")
    unified = UnifiedChecklist(
        metadata=sample_metadata,
        subsets=[subset],
        cards=[card],
    )

    payload = unified.to_dict()
    assert payload["metadata"]["manufacturer_set"] == "Select"
    assert payload["subsets"][0]["subset_name"] == "Base"
    assert payload["subsets"][0]["parallels"][0]["parallel_name"] == "Silver Prizm"
    assert payload["cards"][0]["subset"] == "Base"
