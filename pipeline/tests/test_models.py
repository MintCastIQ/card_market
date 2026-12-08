# test_models.py
# import pylance
from pipeline.universe.models import Metadata, CardRow, SubsetDefinition, PreprocessedChecklist


def test_models_basic():
    meta = Metadata(year=2025, manufacturer="Topps")
    row = CardRow(row_index=1, raw="1 Player A")
    subset = SubsetDefinition(subset_name="Base", parallel_list=[], card_rows=[row])
    checklist = PreprocessedChecklist(metadata=meta, subsets=[subset])

    assert checklist.metadata.year == 2025
    assert checklist.subsets[0].subset_name == "Base"
